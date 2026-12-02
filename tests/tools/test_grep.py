from pathlib import Path

import pytest

from auditor.tools import GrepMatch, RepoRoot, ToolError, grep
from auditor.tools.files import MAX_FILE_BYTES, MAX_MATCHES

from ..conftest import make_symlink


def test_finds_literal_text_with_line_numbers(repo: RepoRoot) -> None:
    result = grep(repo, "TODO")
    assert result.matches == (
        GrepMatch("src/Program.cs", 2, "    // TODO: tidy"),
        GrepMatch("src/app/util.py", 2, "    return a + b  # TODO check types"),
    )
    assert not result.truncated


def test_skips_ignored_directories_and_binaries(repo: RepoRoot) -> None:
    result = grep(repo, "TODO")
    assert not any(m.path.startswith((".git/", "node_modules/", "bin/")) for m in result.matches)
    assert result.files_searched == 8
    assert grep(repo, "PNG").matches == ()


def test_regex_metacharacters_are_literal(repo: RepoRoot) -> None:
    (repo.path / "meta.py").write_text("x = a.b(\ny = axb(\n")
    assert [m.line for m in grep(repo, "a.b(").matches] == [1]


def test_ignore_case(repo: RepoRoot) -> None:
    assert grep(repo, "todo").matches == ()
    assert len(grep(repo, "todo", ignore_case=True).matches) == 2


def test_path_and_pattern_narrow_the_search(repo: RepoRoot) -> None:
    assert [m.path for m in grep(repo, "TODO", pattern="*.cs").matches] == ["src/Program.cs"]
    assert [m.path for m in grep(repo, "TODO", path="src/app").matches] == ["src/app/util.py"]


def test_caps_at_the_match_limit(repo: RepoRoot) -> None:
    (repo.path / "many.txt").write_text("hit\n" * (MAX_MATCHES + 10))
    result = grep(repo, "hit")
    assert len(result.matches) == MAX_MATCHES
    assert result.truncated


def test_skips_and_counts_files_over_the_size_limit(repo: RepoRoot) -> None:
    (repo.path / "huge.txt").write_bytes(b"TODO\n" * (MAX_FILE_BYTES // 5 + 1))
    result = grep(repo, "TODO")
    assert result.files_skipped == 1
    assert len(result.matches) == 2


def test_empty_text_is_an_error(repo: RepoRoot) -> None:
    with pytest.raises(ToolError, match="empty"):
        grep(repo, "")


def test_skips_symlinks_that_point_outside(repo: RepoRoot, tmp_path: Path) -> None:
    make_symlink(repo.path / "escape.txt", tmp_path / "outside.txt")
    assert grep(repo, "secret").matches == ()
