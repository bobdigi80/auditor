import subprocess
import sys
from pathlib import Path

import pytest

from auditor.tools import RepoRoot, ToolError, grep, list_files

from ..conftest import make_symlink


def test_missing_root_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ToolError, match="does not exist"):
        RepoRoot(tmp_path / "nope")


def test_root_that_is_a_file_is_refused(tmp_path: Path) -> None:
    file = tmp_path / "file.txt"
    file.write_text("x")
    with pytest.raises(ToolError, match="not a directory"):
        RepoRoot(file)


@pytest.mark.parametrize(
    "requested",
    [
        "../outside.txt",
        "src/../../outside.txt",
        "src\\..\\..\\outside.txt",
        "/etc/passwd",
        "C:\\Windows",
        "C:Windows",
        "\\\\server\\share",
        "//server/share",
        "src/a\x00b.py",
        "CON",
        "nul.txt",
        "src/COM1",
        "aux ",
        ".git/config",
        ".GIT/config",
        "src/../.git/config",
        "node_modules/pkg/index.js",
        "bin",
    ],
)
def test_resolve_rejects_escapes_and_ignored_paths(repo: RepoRoot, requested: str) -> None:
    with pytest.raises(ToolError) as caught:
        repo.resolve(requested)
    message = str(caught.value)
    assert str(repo.path) not in message
    assert repo.path.as_posix() not in message


def test_resolve_rejects_the_roots_own_absolute_path(repo: RepoRoot) -> None:
    with pytest.raises(ToolError, match="Absolute paths") as caught:
        repo.resolve(str(repo.path / "README.md"))
    assert str(repo.path) not in str(caught.value)


@pytest.mark.parametrize("requested", ["", ".", "./", "src/..", "src/app/../.."])
def test_resolve_root_aliases(repo: RepoRoot, requested: str) -> None:
    assert repo.resolve(requested) == repo.path


@pytest.mark.parametrize(
    "requested", ["src/app/main.py", "src\\app\\main.py", "./src//app/main.py"]
)
def test_resolve_accepts_either_separator(repo: RepoRoot, requested: str) -> None:
    assert repo.resolve(requested) == repo.path / "src" / "app" / "main.py"


def test_a_file_named_like_an_ignored_directory_is_allowed(repo: RepoRoot) -> None:
    (repo.path / "src" / "build").write_text("#!/bin/sh\n")
    assert repo.resolve("src/build").is_file()


def test_display_gives_repo_relative_posix_paths(repo: RepoRoot) -> None:
    assert repo.display(repo.path / "src" / "app" / "main.py") == "src/app/main.py"
    assert repo.display(repo.path) == "."


def test_symlink_pointing_outside_is_rejected(repo: RepoRoot, tmp_path: Path) -> None:
    make_symlink(repo.path / "escape.txt", tmp_path / "outside.txt")
    with pytest.raises(ToolError, match="outside the repository") as caught:
        repo.resolve("escape.txt")
    assert str(tmp_path) not in str(caught.value)


def test_symlinked_directory_pointing_outside_is_rejected(repo: RepoRoot, tmp_path: Path) -> None:
    make_symlink(repo.path / "escape_dir", tmp_path, is_dir=True)
    with pytest.raises(ToolError, match="outside the repository"):
        repo.resolve("escape_dir/outside.txt")


def test_symlink_into_an_ignored_directory_is_rejected(repo: RepoRoot) -> None:
    make_symlink(repo.path / "gitconfig", repo.path / ".git" / "config")
    with pytest.raises(ToolError, match="ignored"):
        repo.resolve("gitconfig")


@pytest.mark.skipif(sys.platform != "win32", reason="junctions are Windows-only")
def test_junction_pointing_outside_is_rejected_and_not_walked(
    repo: RepoRoot, tmp_path: Path
) -> None:
    link = repo.path / "junction"
    subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link), str(tmp_path)],
        check=True,
        capture_output=True,
    )
    with pytest.raises(ToolError, match="outside the repository"):
        repo.resolve("junction/outside.txt")
    assert not any(p.startswith("junction/") for p in list_files(repo).paths)
    assert grep(repo, "secret").matches == ()
