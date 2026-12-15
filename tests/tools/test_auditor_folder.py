"""Auditor's own output folder, `.auditor/`, is invisible to the agent's tools (spec 021).

A scan writes its report, result and conversation under `<repo>/.auditor/runs/`. If the tools
could see that folder, the next scan would read the model's earlier findings.
"""

from pathlib import Path

import pytest

from auditor.checker import check
from auditor.findings import DropReason
from auditor.tools import RepoRoot, ToolError, grep, list_files, read_file

from ..conftest import finding_data

OUTPUT_FILES = (
    ".auditor/.gitignore",
    ".auditor/runs/20261215-0900-repo/report.md",
    "src/.Auditor/runs/x/result.json",
    ".AUDITOR/notes.txt",
)


@pytest.fixture
def root(tmp_path: Path) -> RepoRoot:
    for relative in (*OUTPUT_FILES, "src/app.py"):
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("SECRET_FINDING = 'from an earlier scan'\n", encoding="utf-8")
    return RepoRoot(tmp_path)


def test_list_files_never_shows_the_output_folder(root: RepoRoot) -> None:
    assert list_files(root).paths == ("src/app.py",)


def test_grep_never_searches_the_output_folder(root: RepoRoot) -> None:
    result = grep(root, "SECRET_FINDING")
    assert [m.path for m in result.matches] == ["src/app.py"]


@pytest.mark.parametrize("relative", OUTPUT_FILES)
def test_read_file_refuses_the_output_folder(root: RepoRoot, relative: str) -> None:
    with pytest.raises(ToolError, match="ignored directory"):
        read_file(root, relative)


def test_the_checker_cant_match_evidence_in_the_output_folder(root: RepoRoot) -> None:
    finding = finding_data(
        file=".auditor/runs/20261215-0900-repo/report.md",
        line=1,
        evidence="SECRET_FINDING = 'from an earlier scan'",
    )
    result = check(root, [finding])
    assert result.kept == ()
    [dropped] = result.dropped
    assert dropped.reason is DropReason.FILE_REJECTED
