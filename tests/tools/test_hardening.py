"""Spec 016: the tools stay confined when the repo was written by someone else.

Three gaps from the 002 report and one found while building:
- a hard link inside the repo to a file outside it;
- a folder swapped for a link to outside between the check and the read;
- a walk over a huge repo;
- a named pipe, which an ordinary open would block on forever.
"""

import ast
import os
import subprocess
import sys
from pathlib import Path

import pytest

from auditor.agent.tools import format_file_list, format_grep
from auditor.checker import verify
from auditor.findings import Finding
from auditor.tools import (
    RepoRoot,
    ToolError,
    files,
    grep,
    list_files,
    load_text_lines,
    read_file,
    sandbox,
)

from ..conftest import finding_data, make_symlink

SRC = Path(__file__).resolve().parents[2] / "src" / "auditor"


def _no_absolute_path(message: str, *paths: Path) -> None:
    for path in paths:
        assert str(path) not in message
        assert path.as_posix() not in message


# Hard links ------------------------------------------------------------------------------------


def test_a_hard_link_to_a_file_outside_is_refused_everywhere(
    repo: RepoRoot, tmp_path: Path
) -> None:
    os.link(tmp_path / "outside.txt", repo.path / "notes.txt")

    with pytest.raises(ToolError, match="more than one hard link") as caught:
        read_file(repo, "notes.txt")
    _no_absolute_path(str(caught.value), tmp_path)
    with pytest.raises(ToolError, match="more than one hard link"):
        load_text_lines(repo, "notes.txt")
    assert "notes.txt" not in list_files(repo).paths
    result = grep(repo, "secret")
    assert result.matches == ()
    assert result.files_skipped == 1


def test_the_checker_drops_a_finding_quoting_a_hard_linked_file(
    repo: RepoRoot, tmp_path: Path
) -> None:
    os.link(tmp_path / "outside.txt", repo.path / "notes.txt")
    finding = Finding.model_validate(
        finding_data(file="notes.txt", line=1, evidence="secret outside the repo")
    )

    result = verify(repo, [finding])

    assert result.kept == ()
    assert len(result.dropped) == 1


def test_a_hard_link_between_two_files_inside_is_refused_too(repo: RepoRoot) -> None:
    os.link(repo.path / "README.md", repo.path / "copy.md")

    for name in ("README.md", "copy.md"):
        with pytest.raises(ToolError, match="more than one hard link"):
            read_file(repo, name)
    assert not {"README.md", "copy.md"} & set(list_files(repo).paths)


# The checked read ------------------------------------------------------------------------------


def test_read_checked_returns_the_bytes_and_size(repo: RepoRoot) -> None:
    checked = repo.read_checked("src\\app\\main.py")

    assert checked.path == "src/app/main.py"
    assert checked.data == (repo.path / "src/app/main.py").read_bytes()
    assert checked.size == len(checked.data)
    assert repo.read_checked("src/app/main.py", head=6).data == b"import"


def test_read_checked_refuses_a_file_over_max_size_before_reading(repo: RepoRoot) -> None:
    with pytest.raises(
        sandbox.FileTooLarge, match=r"'README.md' is too large to read \(over 3 bytes\)"
    ):
        repo.read_checked("README.md", max_size=3)


def test_a_filesystem_without_file_ids_is_refused(
    repo: RepoRoot, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_fstat = os.fstat

    def no_ids(fd: int) -> os.stat_result:
        st = real_fstat(fd)
        return os.stat_result((st.st_mode, 0, *tuple(st)[2:]))

    monkeypatch.setattr(sandbox.os, "fstat", no_ids)
    with pytest.raises(ToolError, match="can't be checked"):
        repo.read_checked("README.md")


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="named pipes via mkfifo are POSIX-only")
def test_a_named_pipe_is_refused_without_blocking(repo: RepoRoot) -> None:
    getattr(os, "mkfifo")(repo.path / "pipe")  # noqa: B009 (os.mkfifo is absent on Windows, so pyright rejects it there)

    with pytest.raises(ToolError, match="isn't a regular file"):
        read_file(repo, "pipe")


# The swap race, made deterministic through the hook between steps --------------------------------


def _link_dir(link: Path, target: Path) -> None:
    """A directory link: a junction on Windows (no privilege needed), a symlink elsewhere."""
    if sys.platform == "win32":
        subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True
        )
    else:
        make_symlink(link, target, is_dir=True)


def _swap_at(step: str, repo: RepoRoot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """At `step`, move src/app aside and put a link to an outside folder in its place."""
    evil = tmp_path / "evil"
    evil.mkdir()
    (evil / "main.py").write_text("secret from outside\n", encoding="utf-8")
    app = repo.path / "src" / "app"

    def hook(at: str) -> None:
        if at != step:
            return
        try:
            app.rename(app.with_name("app_original"))
        except PermissionError:
            pytest.skip(
                "Windows won't move a folder holding an open file, so this swap can't happen"
            )
        _link_dir(app, evil)

    monkeypatch.setattr(sandbox, "_between", hook)


@pytest.mark.parametrize("step", ["opening", "opened"])
def test_a_swap_before_the_check_completes_is_refused(
    step: str, repo: RepoRoot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _swap_at(step, repo, tmp_path, monkeypatch)

    with pytest.raises(ToolError, match="changed while it was being read") as caught:
        read_file(repo, "src/app/main.py")
    _no_absolute_path(str(caught.value), tmp_path)


def test_a_swap_out_and_back_is_caught_by_the_file_identity(
    repo: RepoRoot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The open follows the link to outside, then the path is put back before the second check,
    so the path looks clean. Only comparing the open file's identity catches this."""
    evil = tmp_path / "evil"
    evil.mkdir()
    (evil / "main.py").write_text("secret from outside\n", encoding="utf-8")
    app = repo.path / "src" / "app"
    original = app.with_name("app_original")

    def hook(at: str) -> None:
        if at == "opening":
            app.rename(original)
            _link_dir(app, evil)
        elif at == "opened":
            try:
                app.rename(app.with_name("app_link"))
            except PermissionError:
                pytest.skip("Windows won't move this link while a file under it is open")
            original.rename(app)

    monkeypatch.setattr(sandbox, "_between", hook)

    with pytest.raises(ToolError, match="changed while it was being read"):
        read_file(repo, "src/app/main.py")


def test_a_swap_after_the_check_still_reads_the_checked_file(
    repo: RepoRoot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _swap_at("checked", repo, tmp_path, monkeypatch)

    excerpt = read_file(repo, "src/app/main.py")

    assert excerpt.lines[0] == "import os"
    assert not any("secret" in line for line in excerpt.lines)


# The walk cap ----------------------------------------------------------------------------------


def test_a_walk_stops_at_the_cap_and_says_so(
    repo: RepoRoot, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(files, "MAX_WALK_FILES", 3)

    found = list_files(repo)
    searched = grep(repo, "TODO")

    assert found.walk_stopped and searched.walk_stopped
    assert len(found.paths) <= 3
    assert searched.files_searched + searched.files_skipped <= 3
    assert "stopped after visiting 3 files; narrow the path or pattern" in format_file_list(found)
    assert "stopped after visiting 3 files; narrow the path or pattern" in format_grep(searched)


def test_an_uncapped_walk_reports_as_before(repo: RepoRoot) -> None:
    found = list_files(repo)
    searched = grep(repo, "TODO")

    assert not found.walk_stopped and not searched.walk_stopped
    assert "stopped" not in format_file_list(found) + format_grep(searched)


# Every read goes through read_checked ------------------------------------------------------------


@pytest.mark.parametrize("module", ["tools/files.py", "checker.py", "agent/tools.py"])
def test_no_module_reads_a_file_directly(module: str) -> None:
    tree = ast.parse((SRC / module).read_text(encoding="utf-8"))
    direct = [
        f"line {node.lineno}"
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and (
            (isinstance(node.func, ast.Name) and node.func.id == "open")
            or (
                isinstance(node.func, ast.Attribute)
                and node.func.attr in {"open", "read_bytes", "read_text"}
            )
        )
    ]
    assert direct == [], f"{module} reads files without RepoRoot.read_checked: {direct}"


def test_the_hook_is_a_no_op_by_default() -> None:
    assert sandbox._between("opening") is None  # pyright: ignore[reportPrivateUsage]
