"""Confine every path the agent asks for to one repository root (ADR-004)."""

import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath

IGNORED_DIRS: frozenset[str] = frozenset(
    {
        ".auditor",  # Auditor's own run output (spec 021): never shown to the agent.
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "__pycache__",
        "node_modules",
        "bin",
        "obj",
        "dist",
        "build",
        ".idea",
        ".vs",
        ".vscode",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        ".tox",
        "coverage",
        "htmlcov",
    }
)
"""Directory names skipped at any depth. Matched case-insensitively, as on Windows."""

BINARY_SNIFF_BYTES = 8_192

# Windows treats these names as devices in any folder and with any extension ("nul.txt").
_DEVICE_NAME = re.compile(r"(con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])(\..*)?", re.IGNORECASE)


class ToolError(Exception):
    """A failure the model can read and act on. The message never holds an absolute path."""


def is_ignored_dir(name: str) -> bool:
    return name.casefold() in IGNORED_DIRS


class FileTooLarge(ToolError):
    """A file over the caller's size limit. Callers that skip such files (grep) catch this."""


@dataclass(frozen=True)
class CheckedFile:
    """Bytes read from a file proven to be inside the root (spec 016)."""

    path: str
    """Repo-relative POSIX path."""
    size: int
    """The whole file's size, even when `data` holds only its head."""
    data: bytes


def _between(step: str) -> None:
    """A no-op seam between the steps of `RepoRoot.read_checked`, so tests can swap a path at
    exactly the dangerous moment: "opening", "opened" or "checked"."""


_OPEN_FLAGS = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0)
"""Binary on Windows; non-blocking on POSIX, so opening a named pipe can't hang."""


class RepoRoot:
    """The one directory the tools may see. `resolve` is the only way into it."""

    def __init__(self, path: str | os.PathLike[str]) -> None:
        try:
            resolved = Path(path).resolve(strict=True)
        except OSError:
            raise ToolError("The repository root does not exist.") from None
        if not resolved.is_dir():
            raise ToolError("The repository root is not a directory.")
        self._path = resolved

    @property
    def path(self) -> Path:
        return self._path

    def resolve(self, relative: str) -> Path:
        """Turn a repo-relative path from the model into a real path inside the root.

        Raises ToolError for anything absolute, anything that leaves the root (through
        `..`, a symlink or a junction), Windows device names and ignored directories.
        """
        if "\x00" in relative:
            raise ToolError("Paths can't contain NUL characters.")
        windows = PureWindowsPath(relative)
        if relative.startswith(("/", "\\")) or windows.drive or windows.root:
            raise ToolError("Absolute paths aren't allowed. Use a path relative to the repo root.")

        parts = [part for part in relative.replace("\\", "/").split("/") if part not in ("", ".")]
        for part in parts:
            if _DEVICE_NAME.fullmatch(part.rstrip(" .")):
                raise ToolError(f"'{relative}' uses a reserved device name.")

        try:
            target = self._path.joinpath(*parts).resolve()
        except OSError:
            raise ToolError(f"'{relative}' can't be resolved.") from None
        if not target.is_relative_to(self._path):
            raise ToolError(f"'{relative}' is outside the repository.")

        inside = target.relative_to(self._path).parts
        directories = inside if target.is_dir() else inside[:-1]
        for name in directories:
            if is_ignored_dir(name):
                raise ToolError(f"'{relative}' is inside an ignored directory ({name}).")
        return target

    def read_checked(
        self, relative: str, *, max_size: int | None = None, head: int | None = None
    ) -> CheckedFile:
        """Read a file, proving the bytes come from the file `relative` names inside the root.

        Every byte the tools read goes through here (spec 016, ADR-018). The path is checked,
        then opened, and then checked again: the open handle must be the same file (device and
        file id) that the path resolves to now. The bytes are read from the handle, never from
        the path, so a swap at any moment either is refused or makes no difference.

        Refuses anything that isn't a regular file, and any file with more than one hard link,
        since its other name could be outside the root. `max_size` refuses a larger file before
        reading it (`FileTooLarge`); `head` reads only the first `head` bytes.
        """
        target = self.resolve(relative)
        _between("opening")
        try:
            fd = os.open(target, _OPEN_FLAGS)
        except OSError:
            raise ToolError(f"Couldn't read '{relative}'.") from None
        with os.fdopen(fd, "rb") as handle:
            opened = os.fstat(fd)
            if not stat.S_ISREG(opened.st_mode):
                raise ToolError(f"'{relative}' isn't a regular file.")
            if opened.st_nlink > 1:
                raise ToolError(
                    f"'{relative}' has more than one hard link, so it could be a file from "
                    "outside the repository. It can't be read."
                )
            if opened.st_ino == 0:
                raise ToolError(f"'{relative}' can't be checked on this file system.")
            _between("opened")
            changed = ToolError(f"'{relative}' changed while it was being read.")
            try:
                again = self.resolve(relative)
                now = again.stat()
            except (ToolError, OSError):
                raise changed from None
            if (now.st_dev, now.st_ino) != (opened.st_dev, opened.st_ino):
                raise changed
            if max_size is not None and opened.st_size > max_size:
                raise FileTooLarge(f"'{relative}' is too large to read (over {max_size:,} bytes).")
            _between("checked")
            try:
                data = handle.read() if head is None else handle.read(head)
            except OSError:
                raise ToolError(f"Couldn't read '{relative}'.") from None
        return CheckedFile(path=self.display(again), size=opened.st_size, data=data)

    def display(self, path: Path) -> str:
        """A real path inside the root, as a repo-relative POSIX path ('src/app/main.py')."""
        return path.relative_to(self._path).as_posix() or "."
