"""Finding and reading a repo's past runs (spec 025).

`result.json` sits inside the scanned repo, so a hostile repo can plant one: every file is
validated, size-capped and printed through `safe_text`. Control characters are built with chr()
so this file holds none itself."""

import json
from pathlib import Path

import pytest

import auditor.runs
from auditor.findings import ScanResult
from auditor.reporting import write_run
from auditor.runs import RunError, find_run, list_runs, run_lines, runs_folder

from .test_html_report import FINDINGS, LOANS_ROOT, scan_result
from .test_terminal_output import _link_dir  # pyright: ignore[reportPrivateUsage]

ESC, BEL, CSI, RLO = chr(0x1B), chr(0x07), chr(0x9B), chr(0x202E)
HOSTILE = [ESC, BEL, CSI, RLO]


def a_result(started: str = "2026-12-15T21:28:00+00:00", **update: object) -> ScanResult:
    return scan_result(LOANS_ROOT, FINDINGS).model_copy(update={"started_at": started, **update})


def add_run(runs: Path, name: str, result: ScanResult | None = None) -> Path:
    folder = runs / name
    write_run(folder, result or a_result(), [], LOANS_ROOT)
    return folder


@pytest.fixture
def runs(tmp_path: Path) -> Path:
    folder = tmp_path / "repo" / ".auditor" / "runs"
    folder.mkdir(parents=True)
    return folder


# Listing ----------------------------------------------------------------------------------------


def test_runs_are_listed_newest_first(runs: Path) -> None:
    add_run(runs, "20261215-2128-repo", a_result("2026-12-15T21:28:00+00:00"))
    add_run(runs, "20261216-0900-repo", a_result("2026-12-16T09:00:00+00:00"))
    add_run(runs, "20261214-1000-repo", a_result("2026-12-14T10:00:00+00:00"))

    found, skipped = list_runs(runs)

    assert [r.id for r in found] == [
        "20261216-0900-repo",
        "20261215-2128-repo",
        "20261214-1000-repo",
    ]
    assert skipped == 0
    assert found[0].folder == runs / "20261216-0900-repo"


def test_folders_without_a_valid_result_are_skipped_and_counted(
    runs: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    kept = add_run(runs, "20261215-2128-repo")
    (runs / "20261215-2200-eval").mkdir()
    (runs / "20261215-2200-eval" / "eval.json").write_text("{}", encoding="utf-8")
    (runs / "not-json").mkdir()
    (runs / "not-json" / "result.json").write_text("{not json", encoding="utf-8")
    (runs / "wrong-shape").mkdir()
    (runs / "wrong-shape" / "result.json").write_text('{"status": "nope"}', encoding="utf-8")
    big = add_run(runs, "too-big")  # valid, but padded past the cap
    with (big / "result.json").open("a", encoding="utf-8") as file:
        file.write(" " * 10)
    (runs / "stray-file.txt").write_text("not a run", encoding="utf-8")
    monkeypatch.setattr(auditor.runs, "MAX_RESULT_BYTES", (kept / "result.json").stat().st_size)

    found, skipped = list_runs(runs)

    assert [r.id for r in found] == ["20261215-2128-repo"]
    assert skipped == 4  # eval, not-json, wrong-shape, too-big; a stray file isn't a run folder


def test_a_missing_or_empty_runs_folder_has_no_runs(tmp_path: Path) -> None:
    assert list_runs(tmp_path / "nowhere") == ([], 0)
    (tmp_path / "empty").mkdir()
    assert list_runs(tmp_path / "empty") == ([], 0)


# Finding one ------------------------------------------------------------------------------------


def test_latest_is_the_newest_run(runs: Path) -> None:
    add_run(runs, "older", a_result("2026-12-15T21:28:00+00:00"))
    add_run(runs, "newer", a_result("2026-12-16T09:00:00+00:00"))
    assert find_run(runs, "latest").id == "newer"


def test_a_run_by_id_and_by_path(runs: Path) -> None:
    folder = add_run(runs, "20261215-2128-repo")
    assert find_run(runs, "20261215-2128-repo").folder == folder
    by_path = find_run(runs, str(folder))
    assert (by_path.id, by_path.folder) == ("20261215-2128-repo", folder)


@pytest.mark.parametrize("run", ["nope", "a/b", "a\\b", "../repo", "..x"])
def test_an_unknown_or_unsafe_id_names_the_folder(runs: Path, run: str) -> None:
    add_run(runs, "20261215-2128-repo")
    with pytest.raises(RunError) as raised:
        find_run(runs, run)
    assert runs.as_posix() in str(raised.value)


def test_an_id_never_climbs_out_of_the_runs_folder(runs: Path) -> None:
    """`../other/run` names a real run beside the runs folder; as an id it must not reach it.
    (As a path it's read relative to the working folder, where it doesn't exist.)"""
    add_run(runs.parent / "other", "run")
    with pytest.raises(RunError, match="isn't a run id"):
        find_run(runs, "../other/run")


def test_latest_with_no_runs_names_the_folder(runs: Path) -> None:
    with pytest.raises(RunError, match="No runs in "):
        find_run(runs, "latest")


def test_a_path_without_a_valid_result_is_refused(tmp_path: Path) -> None:
    (tmp_path / "folder").mkdir()
    with pytest.raises(RunError, match=r"valid result\.json"):
        find_run(tmp_path / "runs", str(tmp_path / "folder"))


# Links ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("linked", [".auditor", ".auditor/runs"])
def test_a_linked_output_folder_is_refused(tmp_path: Path, linked: str) -> None:
    elsewhere = tmp_path / "elsewhere"
    add_run(elsewhere / "runs" if linked == ".auditor" else elsewhere, "planted")
    repo = tmp_path / "repo"
    (repo / ".auditor").mkdir(parents=True)
    if linked == ".auditor":
        (repo / ".auditor").rmdir()
    _link_dir(repo / linked, elsewhere)

    with pytest.raises(OSError, match="isn't a folder"):
        runs_folder(repo, None)


def test_out_is_used_as_given(tmp_path: Path) -> None:
    assert runs_folder(tmp_path / "repo", tmp_path / "runs") == tmp_path / "runs"


def test_a_linked_run_folder_is_skipped(runs: Path, tmp_path: Path) -> None:
    add_run(runs, "real")
    target = add_run(tmp_path / "elsewhere", "target")
    _link_dir(runs / "linked", target)

    found, skipped = list_runs(runs)

    assert [r.id for r in found] == ["real"]
    assert skipped == 1
    with pytest.raises(RunError):
        find_run(runs, "linked")


# The table --------------------------------------------------------------------------------------


def test_the_table_has_a_header_and_a_row_per_run(runs: Path) -> None:
    add_run(runs, "20261215-2128-repo")
    found, _ = list_runs(runs)
    lines = run_lines(found)

    assert lines[0].split() == [
        "RUN",
        "STARTED",
        "(UTC)",
        "STATUS",
        "MODEL",
        "KEPT",
        "DROPPED",
        "EST.",
        "COST",
    ]
    assert lines[1].split() == [
        "20261215-2128-repo",
        "2026-12-15",
        "21:28",
        "completed",
        "claude-haiku-5-5",
        "3",
        "0",
        "$0.0050",
    ]


def test_hostile_text_in_a_planted_result_never_reaches_the_table(runs: Path) -> None:
    data = json.loads(a_result().model_dump_json())
    data["model"] = f"haiku{ESC}]0;pwned{BEL}{RLO}"
    data["started_at"] = f"2026{CSI}31m"
    folder = runs / "planted"
    folder.mkdir()
    (folder / "result.json").write_text(json.dumps(data), encoding="utf-8")

    found, _ = list_runs(runs)
    text = "\n".join(run_lines(found))

    assert "planted" in text
    for char in HOSTILE:
        assert char not in text
