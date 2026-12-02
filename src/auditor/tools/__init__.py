"""Read-only tools for exploring a repository, confined to one root (ADR-004)."""

from auditor.tools.files import (
    FileExcerpt,
    FileList,
    GrepMatch,
    GrepResult,
    TextFile,
    grep,
    list_files,
    load_text_lines,
    read_file,
)
from auditor.tools.sandbox import RepoRoot, ToolError

__all__ = [
    "FileExcerpt",
    "FileList",
    "GrepMatch",
    "GrepResult",
    "RepoRoot",
    "TextFile",
    "ToolError",
    "grep",
    "list_files",
    "load_text_lines",
    "read_file",
]
