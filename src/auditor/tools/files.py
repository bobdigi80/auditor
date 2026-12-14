"""The agent's three read-only tools: list_files, read_file and grep."""

import os
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from auditor.tools.sandbox import (
    BINARY_SNIFF_BYTES,
    RepoRoot,
    ToolError,
    is_ignored_dir,
)

MAX_PATHS = 1_000
MAX_LINES = 400
MAX_FILE_BYTES = 1_048_576
MAX_MATCHES = 200
MAX_LINE_CHARS = 1_000
MAX_WALK_FILES = 20_000
"""Files a walk may visit per call, matched or not, so a huge repo can't stall a tool (016)."""
ELLIPSIS = "…"


@dataclass(frozen=True)
class TextFile:
    path: str
    lines: tuple[str, ...]


@dataclass(frozen=True)
class FileList:
    paths: tuple[str, ...]
    total: int
    truncated: bool
    walk_stopped: bool = False
    """The walk hit MAX_WALK_FILES, so `total` counts only what it visited (spec 016)."""


@dataclass(frozen=True)
class FileExcerpt:
    path: str
    start: int
    end: int
    total_lines: int
    lines: tuple[str, ...]
    truncated: bool


@dataclass(frozen=True)
class GrepMatch:
    path: str
    line: int
    text: str


@dataclass(frozen=True)
class GrepResult:
    matches: tuple[GrepMatch, ...]
    files_searched: int
    files_skipped: int
    truncated: bool
    walk_stopped: bool = False
    """The walk hit MAX_WALK_FILES before searching everything (spec 016)."""


def list_files(root: RepoRoot, path: str = ".", pattern: str | None = None) -> FileList:
    """Text files under `path`, sorted, optionally filtered by a glob `pattern`."""
    try:
        walk = _walk(root, path, pattern)
        found = sorted(root.display(file) for file in walk.files if _is_readable_text(root, file))
    except OSError:
        raise ToolError(f"Couldn't list '{path}'.") from None
    return FileList(
        paths=tuple(found[:MAX_PATHS]),
        total=len(found),
        truncated=len(found) > MAX_PATHS,
        walk_stopped=walk.stopped,
    )


def load_text_lines(root: RepoRoot, path: str) -> TextFile:
    """Every line of one text file, uncut. The single place files are turned into numbered
    lines, so read_file and the checker always agree on line numbers."""
    target = root.resolve(path)
    if not target.exists():
        raise ToolError(f"'{path}' does not exist.")
    if target.is_dir():
        raise ToolError(f"'{path}' is a directory. Use list_files to see what's in it.")
    checked = root.read_checked(path, max_size=MAX_FILE_BYTES)
    if b"\x00" in checked.data[:BINARY_SNIFF_BYTES]:
        raise ToolError(f"'{path}' is a binary file.")
    lines = split_lines(decode_text(checked.data))
    return TextFile(path=checked.path, lines=tuple(lines))


def read_file(root: RepoRoot, path: str, start: int = 1, end: int | None = None) -> FileExcerpt:
    """Lines `start` to `end` of one text file, 1-based and inclusive."""
    if start < 1:
        raise ToolError("start must be 1 or more.")
    if end is not None and end < start:
        raise ToolError(f"end ({end}) is before start ({start}).")
    text = load_text_lines(root, path)
    lines = text.lines
    total = len(lines)
    if total == 0:
        return FileExcerpt(text.path, 1, 0, 0, (), truncated=False)
    if start > total:
        raise ToolError(f"start ({start}) is past the end of '{path}' ({total} lines).")

    wanted_end = total if end is None else min(end, total)
    last = min(wanted_end, start + MAX_LINES - 1)
    return FileExcerpt(
        path=text.path,
        start=start,
        end=last,
        total_lines=total,
        lines=tuple(_cut(line) for line in lines[start - 1 : last]),
        truncated=last < wanted_end,
    )


def grep(
    root: RepoRoot,
    text: str,
    path: str = ".",
    pattern: str | None = None,
    ignore_case: bool = False,
) -> GrepResult:
    """Lines containing `text` (literal, not a regex) in text files under `path`."""
    if not text:
        raise ToolError("Search text is empty.")
    needle = text.casefold() if ignore_case else text
    matches: list[GrepMatch] = []
    searched = skipped = 0
    try:
        walk = _walk(root, path, pattern)
        for file in sorted(walk.files, key=root.display):
            try:
                data = root.read_checked(root.display(file), max_size=MAX_FILE_BYTES).data
            except ToolError:  # too large, hard-linked, changed or unreadable (spec 016)
                skipped += 1
                continue
            if b"\x00" in data[:BINARY_SNIFF_BYTES]:
                continue
            searched += 1
            for number, line in enumerate(split_lines(decode_text(data)), 1):
                haystack = line.casefold() if ignore_case else line
                if needle in haystack:
                    if len(matches) == MAX_MATCHES:
                        return GrepResult(
                            tuple(matches), searched, skipped, True, walk_stopped=walk.stopped
                        )
                    matches.append(GrepMatch(root.display(file), number, _cut(line)))
    except OSError:
        raise ToolError(f"Couldn't search '{path}'.") from None
    return GrepResult(tuple(matches), searched, skipped, False, walk_stopped=walk.stopped)


def walk_stopped_note() -> str:
    """What the model is told when a walk hits its cap (spec 016)."""
    return f"stopped after visiting {MAX_WALK_FILES:,} files; narrow the path or pattern"


def decode_text(data: bytes) -> str:
    """File bytes as text, the one place they're decoded (spec 017).

    `utf-8-sig` drops a byte order mark at the very start, common in .NET code, so line 1
    reads the same with or without one. Anything else is plain UTF-8, bad bytes replaced."""
    return data.decode("utf-8-sig", errors="replace")


def split_lines(text: str) -> list[str]:
    """Split on newlines only (not form feeds or Unicode separators, which `str.splitlines`
    also splits on), so line numbers match editors and the checker."""
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    return [line.removesuffix("\r") for line in lines]


def _cut(line: str) -> str:
    return line if len(line) <= MAX_LINE_CHARS else line[:MAX_LINE_CHARS] + ELLIPSIS


def _matches(relative: str, pattern: str | None) -> bool:
    if pattern is None:
        return True
    candidate = PurePosixPath(relative)
    if "/" not in pattern:
        candidate = PurePosixPath(candidate.name)
    return candidate.full_match(pattern)


def _is_readable_text(root: RepoRoot, file: Path) -> bool:
    """Listed only if its head can be read through the checks, and has no NUL byte."""
    try:
        head = root.read_checked(root.display(file), head=BINARY_SNIFF_BYTES).data
    except ToolError:
        return False
    return b"\x00" not in head


@dataclass(frozen=True)
class _Walk:
    files: tuple[Path, ...]
    stopped: bool
    """True if it gave up after visiting MAX_WALK_FILES files."""


def _walk(root: RepoRoot, path: str, pattern: str | None) -> _Walk:
    """Files under `path` that are inside the root, not ignored, and match `pattern`, from
    at most MAX_WALK_FILES files visited."""
    found: list[Path] = []
    visited = 0
    for file in _candidates(root, path, pattern):
        if file is None:
            visited += 1
            if visited > MAX_WALK_FILES:
                return _Walk(tuple(found), stopped=True)
        else:
            found.append(file)
    return _Walk(tuple(found), stopped=False)


def _candidates(root: RepoRoot, path: str, pattern: str | None) -> Iterator[Path | None]:
    """Yields None for each file visited, then the file itself if it's kept.

    Symlinked and junctioned directories aren't entered. Symlinked files are only kept if
    they resolve to somewhere `root.resolve` accepts.
    """
    start = root.resolve(path)
    if not start.exists():
        raise ToolError(f"'{path}' does not exist.")
    if start.is_file():
        yield None
        if _matches(root.display(start), pattern):
            yield start
        return

    for directory, subdirs, names in os.walk(start):
        here = Path(directory)
        subdirs[:] = [
            name
            for name in subdirs
            if not is_ignored_dir(name)
            and not (here / name).is_symlink()
            and not (here / name).is_junction()
        ]
        for name in names:
            yield None
            file = here / name
            relative = root.display(file)
            if file.is_symlink():
                try:
                    if not root.resolve(relative).is_file():
                        continue
                except ToolError:
                    continue
            elif not file.is_file():
                continue
            if _matches(relative, pattern):
                yield file
