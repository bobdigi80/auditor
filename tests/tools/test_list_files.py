from pathlib import Path

import pytest

from auditor.tools import RepoRoot, ToolError, list_files
from auditor.tools.files import MAX_PATHS

from ..conftest import make_symlink

ALL_TEXT_FILES = (
    "README.md",
    "bad_utf8.txt",
    "empty.txt",
    "lib/Service.cs",
    "long.py",
    "src/Program.cs",
    "src/app/main.py",
    "src/app/util.py",
)


def test_lists_sorted_posix_paths_skipping_ignored_dirs_and_binaries(repo: RepoRoot) -> None:
    result = list_files(repo)
    assert result.paths == ALL_TEXT_FILES
    assert result.total == len(ALL_TEXT_FILES)
    assert not result.truncated


def test_lists_under_a_subdirectory(repo: RepoRoot) -> None:
    expected = ("src/Program.cs", "src/app/main.py", "src/app/util.py")
    assert list_files(repo, "src").paths == expected


def test_a_name_only_pattern_matches_at_any_depth(repo: RepoRoot) -> None:
    expected = ("long.py", "src/app/main.py", "src/app/util.py")
    assert list_files(repo, pattern="*.py").paths == expected


def test_a_path_pattern_matches_the_whole_path(repo: RepoRoot) -> None:
    assert list_files(repo, pattern="src/**/*.cs").paths == ("src/Program.cs",)


def test_a_file_path_lists_just_that_file(repo: RepoRoot) -> None:
    assert list_files(repo, "src/app/main.py").paths == ("src/app/main.py",)


def test_missing_path_is_an_error(repo: RepoRoot) -> None:
    with pytest.raises(ToolError, match="'nope' does not exist"):
        list_files(repo, "nope")


def test_escape_is_an_error(repo: RepoRoot) -> None:
    with pytest.raises(ToolError, match="outside the repository"):
        list_files(repo, "..")


def test_truncates_past_the_limit_and_reports_the_total(repo: RepoRoot) -> None:
    many = repo.path / "many"
    many.mkdir()
    for n in range(MAX_PATHS + 5):
        (many / f"f{n:04}.txt").write_text("x")
    result = list_files(repo, "many")
    assert len(result.paths) == MAX_PATHS
    assert result.total == MAX_PATHS + 5
    assert result.truncated
    assert result.paths[0] == "many/f0000.txt"


def test_skips_symlinks_that_point_outside(repo: RepoRoot, tmp_path: Path) -> None:
    make_symlink(repo.path / "escape.txt", tmp_path / "outside.txt")
    make_symlink(repo.path / "escape_dir", tmp_path, is_dir=True)
    assert list_files(repo).paths == ALL_TEXT_FILES
