"""Read-only tools for exploring a repository, confined to one root (ADR-004)."""

from auditor.tools.files import (
    FileExcerpt,
    FileList,
    GrepMatch,
    GrepResult,
    grep,
    list_files,
    read_file,
)
from auditor.tools.sandbox import RepoRoot, ToolError

__all__ = [
    "FileExcerpt",
    "FileList",
    "GrepMatch",
    "GrepResult",
    "RepoRoot",
    "ToolError",
    "grep",
    "list_files",
    "read_file",
]
