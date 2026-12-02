"""Confine every path the agent asks for to one repository root (ADR-004)."""

import os
import re
from pathlib import Path, PureWindowsPath

IGNORED_DIRS: frozenset[str] = frozenset(
    {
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


def is_binary(path: Path) -> bool:
    """A file is binary if its first 8 KB contain a NUL byte."""
    with path.open("rb") as file:
        return b"\x00" in file.read(BINARY_SNIFF_BYTES)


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

    def display(self, path: Path) -> str:
        """A real path inside the root, as a repo-relative POSIX path ('src/app/main.py')."""
        return path.relative_to(self._path).as_posix() or "."
