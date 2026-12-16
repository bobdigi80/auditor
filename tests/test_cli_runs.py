"""`auditor runs` and `auditor show` through the CLI (spec 025). No model is called: runs are
written from fixed results, or by `scan` with the fake query. Control characters are built with
chr() so this file holds none itself."""

import json
from pathlib import Path

import pytest
import typer
from typer.testing import CliRunner

import auditor.cli
from auditor.cli import app

from .agent.fakes import LOANS
from .test_cli_scan import completed
from .test_runs import a_result, add_run

runner = CliRunner()

ESC, BEL, CSI, RLO = chr(0x1B), chr(0x07), chr(0x9B), chr(0x202E)
HOSTILE = [ESC, BEL, CSI, RLO]


@pytest.fixture(autouse=True)
def no_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A repo folder with two runs in its default output folder."""
    root = tmp_path / "repo"
    runs = root / ".auditor" / "runs"
    add_run(runs, "20261215-2128-repo", a_result("2026-12-15T21:28:00+00:00"))
    add_run(runs, "20261216-0900-repo", a_result("2026-12-16T09:00:00+00:00"))
    return root


def files_and_times(folder: Path) -> dict[str, int]:
    return {p.relative_to(folder).as_posix(): p.stat().st_mtime_ns for p in folder.rglob("*")}


# auditor runs -----------------------------------------------------------------------------------


def test_runs_lists_a_repos_runs_newest_first(repo: Path) -> None:
    result = runner.invoke(app, ["runs", str(repo)])

    assert result.exit_code == 0, result.output
    lines = result.stdout.splitlines()
    assert lines[0].startswith("RUN")
    assert [line.split()[0] for line in lines[1:3]] == [
        "20261216-0900-repo",
        "20261215-2128-repo",
    ]
    assert lines[-1] == "2 runs"


def test_runs_says_how_many_folders_it_skipped(repo: Path) -> None:
    (repo / ".auditor" / "runs" / "20261215-2200-eval").mkdir()
    result = runner.invoke(app, ["runs", str(repo)])
    assert result.stdout.splitlines()[-1] == "2 runs (1 folder skipped: no valid result.json)"


def test_runs_reads_out_when_given(tmp_path: Path) -> None:
    add_run(tmp_path / "elsewhere", "20261215-2128-repo")
    result = runner.invoke(app, ["runs", str(tmp_path), "--out", str(tmp_path / "elsewhere")])
    assert result.exit_code == 0, result.output
    assert "20261215-2128-repo" in result.stdout


def test_no_runs_says_so_and_exits_0(tmp_path: Path) -> None:
    result = runner.invoke(app, ["runs", str(tmp_path)])
    assert result.exit_code == 0
    assert result.stdout == f"No runs in {(tmp_path / '.auditor' / 'runs').as_posix()}.\n"


def test_runs_json_lists_the_same_fields(repo: Path) -> None:
    result = runner.invoke(app, ["runs", str(repo), "--json"])
    listed = json.loads(result.stdout)
    assert listed[0] == {
        "id": "20261216-0900-repo",
        "started_at": "2026-12-16T09:00:00+00:00",
        "status": "completed",
        "model": "claude-haiku-5-5",
        "kept": 3,
        "dropped": 0,
        "estimated_cost_usd": 0.005,
    }
    assert len(listed) == 2


def test_a_linked_output_folder_is_refused(tmp_path: Path) -> None:
    from .test_terminal_output import _link_dir  # pyright: ignore[reportPrivateUsage]

    elsewhere = tmp_path / "elsewhere"
    add_run(elsewhere / "runs", "planted")
    (tmp_path / "repo").mkdir()
    _link_dir(tmp_path / "repo" / ".auditor", elsewhere)

    for command in (["runs", str(tmp_path / "repo")], ["show", "--path", str(tmp_path / "repo")]):
        result = runner.invoke(app, command)
        assert result.exit_code == 1
        assert "isn't a folder" in result.output
        assert "planted" not in result.stdout


# auditor show -----------------------------------------------------------------------------------


def test_show_prints_what_scan_printed(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(auditor.cli, "scan_query", completed())
    scanned = runner.invoke(app, ["scan", str(LOANS.repo), "--out", str(tmp_path)])
    assert scanned.exit_code == 0, scanned.output

    shown = runner.invoke(app, ["show", "--out", str(tmp_path)])

    assert shown.exit_code == 0, shown.output
    assert shown.stdout == scanned.stdout


def test_show_by_id_and_by_path(repo: Path) -> None:
    runs = repo / ".auditor" / "runs"
    by_id = runner.invoke(app, ["show", "20261215-2128-repo", "--path", str(repo)])
    by_path = runner.invoke(app, ["show", str(runs / "20261215-2128-repo")])
    latest = runner.invoke(app, ["show", "--path", str(repo)])

    assert by_id.exit_code == by_path.exit_code == latest.exit_code == 0
    assert by_id.stdout.splitlines()[-1].endswith("20261215-2128-repo/report.html")
    assert by_path.stdout == by_id.stdout
    assert latest.stdout.splitlines()[-1].endswith("20261216-0900-repo/report.html")


def test_show_names_report_md_for_a_run_without_a_page(repo: Path) -> None:
    (repo / ".auditor" / "runs" / "20261216-0900-repo" / "report.html").unlink()
    result = runner.invoke(app, ["show", "--path", str(repo)])
    assert result.stdout.splitlines()[-1].endswith("20261216-0900-repo/report.md")


@pytest.mark.parametrize("page", [True, False])
def test_show_open_launches_the_page_or_the_markdown(
    repo: Path, monkeypatch: pytest.MonkeyPatch, page: bool
) -> None:
    folder = repo / ".auditor" / "runs" / "20261216-0900-repo"
    if not page:
        (folder / "report.html").unlink()
    launched: list[str] = []

    def fake_launch(url: str, wait: bool = False, locate: bool = False) -> int:
        launched.append(url)
        return 0

    monkeypatch.setattr(typer, "launch", fake_launch)

    result = runner.invoke(app, ["show", "--path", str(repo), "--open"])

    assert result.exit_code == 0, result.output
    assert launched == [str(folder / ("report.html" if page else "report.md"))]


def test_show_json_prints_the_validated_result(repo: Path) -> None:
    result = runner.invoke(app, ["show", "--path", str(repo), "--json"])
    assert json.loads(result.stdout) == a_result("2026-12-16T09:00:00+00:00").model_dump(
        mode="json"
    )


@pytest.mark.parametrize("run", ["nope", "../repo", "a/b"])
def test_show_an_unknown_run_exits_1_naming_the_folder(repo: Path, run: str) -> None:
    result = runner.invoke(app, ["show", run, "--path", str(repo)])
    assert result.exit_code == 1
    assert (repo / ".auditor" / "runs").as_posix() in result.output


def test_show_with_no_runs_exits_1(tmp_path: Path) -> None:
    result = runner.invoke(app, ["show", "--path", str(tmp_path)])
    assert result.exit_code == 1
    assert "No runs in " in result.output


# Untrusted runs ---------------------------------------------------------------------------------


def test_hostile_text_in_a_planted_result_reaches_neither_command(repo: Path) -> None:
    data = json.loads(a_result("2026-12-17T00:00:00+00:00").model_dump_json())
    data["model"] = f"haiku{ESC}]0;pwned{BEL}{RLO}"
    data["status"] = "error"
    data["status_detail"] = f"boom {ESC}[2J{CSI}31m"
    data["check"]["kept"][0]["finding"]["title"] = f"Title {ESC}[31m{RLO}x"
    folder = repo / ".auditor" / "runs" / "planted"
    folder.mkdir()
    (folder / "result.json").write_text(json.dumps(data), encoding="utf-8")

    for command in (
        ["runs", str(repo)],
        ["runs", str(repo), "--json"],
        ["show", "--path", str(repo)],
        ["show", "--path", str(repo), "--json"],
    ):
        result = runner.invoke(app, command)
        assert result.exit_code == 0, (command, result.output)
        assert "planted" in result.output or "pwned" in result.output, command
        for char in HOSTILE:
            assert char not in result.output, (command, f"U+{ord(char):04X}")


def test_neither_command_changes_any_file(repo: Path) -> None:
    before = files_and_times(repo)
    for command in (
        ["runs", str(repo)],
        ["runs", str(repo), "--json"],
        ["show", "--path", str(repo)],
        ["show", "20261215-2128-repo", "--path", str(repo), "--json"],
    ):
        assert runner.invoke(app, command).exit_code == 0
    assert files_and_times(repo) == before
