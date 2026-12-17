"""`auditor scan` with a scripted query: files written, summary printed, exit codes (spec 005)."""

import json
from pathlib import Path

import pytest
from claude_agent_sdk import ResultMessage
from typer.testing import CliRunner, Result

import auditor.cli
from auditor.agent.run import sdk_query_fn
from auditor.cli import app
from auditor.findings import ScanResult, ScanStatus

from .agent.fakes import LOANS, Call, FakeQuery, loans_finding, result_message

runner = CliRunner()

GOOD = loans_finding(0)
REPORT = Call("report_findings", {"findings": [GOOD, loans_finding(1, evidence="not there")]})


def completed() -> FakeQuery:
    return FakeQuery([Call("read_file", {"path": GOOD["file"]}), REPORT], result_message())


@pytest.fixture(autouse=True)
def no_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)


def scan(monkeypatch: pytest.MonkeyPatch, fake: FakeQuery, out: Path, *args: str) -> Result:
    monkeypatch.setattr(auditor.cli, "scan_query", fake)
    return runner.invoke(app, ["scan", str(LOANS.repo), "--out", str(out), *args])


def only_run_folder(out: Path) -> Path:
    [folder] = out.iterdir()
    return folder


def test_a_completed_scan_writes_the_run_and_exits_0(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fake = completed()
    result = scan(monkeypatch, fake, tmp_path)

    assert result.exit_code == 0, result.output
    folder = only_run_folder(tmp_path)
    assert folder.name.endswith("-repo")
    assert sorted(p.name for p in folder.iterdir()) == [
        "messages.jsonl",
        "report.html",
        "report.md",
        "report.sarif",
        "result.json",
    ]

    saved = ScanResult.model_validate_json((folder / "result.json").read_text(encoding="utf-8"))
    assert saved.status is ScanStatus.COMPLETED
    assert (len(saved.check.kept), len(saved.check.dropped)) == (1, 1)

    report = (folder / "report.md").read_text(encoding="utf-8")
    assert "# Audit report" in report
    assert f"`{GOOD['file']}:{GOOD['line']}`" in report
    assert "evidence_not_found" in report

    records = [
        json.loads(line)
        for line in (folder / "messages.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert [r["type"] for r in records] == [
        "AssistantMessage",
        "AssistantMessage",
        "UserMessage",
        "AssistantMessage",
        "UserMessage",
        "ResultMessage",
    ]


def test_the_summary_marks_the_cost_as_an_estimate(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    result = scan(monkeypatch, completed(), tmp_path)

    lines = result.stdout.splitlines()
    assert lines[0] == "completed in 6 turns, 0m 04s"  # duration_ms 4,000
    assert lines[1].startswith("tokens: 59,200 in (50,000 cached), 340 out   est. cost $0.0123 (")
    assert "no charge on a subscription" in lines[1]
    assert lines[2] == "findings: 1 kept, 1 dropped"
    assert lines[-1].startswith("report: ")
    assert lines[-1].endswith("/report.html")  # spec 023


def test_no_links_leaves_the_path_out_of_the_page(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    result = scan(monkeypatch, completed(), tmp_path, "--no-links")

    assert result.exit_code == 0, result.output
    html = (only_run_folder(tmp_path) / "report.html").read_text(encoding="utf-8")
    assert "vscode://" not in html
    assert LOANS.repo.resolve().as_posix().lstrip("/") not in html
    assert '<pre class="code">' in html


def test_the_page_links_to_vs_code_without_no_links(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    result = scan(monkeypatch, completed(), tmp_path)

    assert result.exit_code == 0, result.output
    html = (only_run_folder(tmp_path) / "report.html").read_text(encoding="utf-8")
    assert "vscode://file/" in html


def test_the_sarif_has_the_code_around_each_finding_and_no_local_path(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Spec 026: `scan` hands the root to the SARIF writer, so the context comes from the
    scanned repo, and the file still holds no absolute path."""
    result = scan(monkeypatch, completed(), tmp_path)

    assert result.exit_code == 0, result.output
    text = (only_run_folder(tmp_path) / "report.sarif").read_text(encoding="utf-8")
    [found] = json.loads(text)["runs"][0]["results"]
    [location] = found["locations"]
    context = location["physicalLocation"]["contextRegion"]
    assert context["startLine"] <= GOOD["line"] <= context["endLine"]
    assert LOANS.repo.resolve().as_posix().lstrip("/") not in text


def test_progress_goes_to_stderr(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    result = scan(monkeypatch, completed(), tmp_path)

    assert result.stderr.splitlines() == [
        "Scanning repo with claude-haiku-5-5 (effort medium; caps: 40 turns, $0.50 est.)...",
        f"  read_file {GOOD['file']}",
        "  report_findings 2 findings",
    ]


def test_json_output_parses_back(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake = completed()
    result = scan(monkeypatch, fake, tmp_path, "--json")

    assert result.exit_code == 0
    assert ScanResult.model_validate_json(result.stdout).status is ScanStatus.COMPLETED


def test_options_reach_the_agent(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake = FakeQuery([REPORT], result_message())
    args = ["--model", "sonnet", "--effort", "high", "--max-turns", "7", "--max-budget", "0.1"]
    result = scan(monkeypatch, fake, tmp_path, *args)

    assert result.exit_code == 0, result.output
    [options] = fake.options
    assert options.model == "claude-sonnet-5-5"
    assert (options.effort, options.max_turns, options.max_budget_usd) == ("high", 7, 0.1)


@pytest.mark.parametrize(
    ("calls", "ending"),
    [
        ([Call("list_files")], result_message()),
        ([REPORT], result_message("error_max_turns", is_error=True)),
        ([REPORT], result_message("error_max_budget_usd", is_error=True)),
        ([REPORT], result_message(stop_reason="refusal")),
    ],
    ids=["no_report", "turn_cap", "budget_cap", "refused"],
)
def test_a_run_that_stops_short_exits_2_and_still_writes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, calls: list[Call], ending: ResultMessage
) -> None:
    fake = FakeQuery(calls, ending)
    result = scan(monkeypatch, fake, tmp_path)

    assert result.exit_code == 2
    assert (only_run_folder(tmp_path) / "result.json").exists()


def test_an_sdk_error_exits_1(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    failed = result_message("error_during_execution", is_error=True, errors=["model not found"])
    result = scan(monkeypatch, FakeQuery([], failed), tmp_path)

    assert result.exit_code == 1
    assert "try --model" in result.stderr
    assert (only_run_folder(tmp_path) / "result.json").exists()


def test_a_bad_path_exits_1(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake = FakeQuery([REPORT], result_message())
    monkeypatch.setattr(auditor.cli, "scan_query", fake)
    result = runner.invoke(app, ["scan", str(tmp_path / "nope"), "--out", str(tmp_path / "out")])

    assert result.exit_code == 1
    assert fake.prompts == []
    assert not (tmp_path / "out").exists()


# The API-key guard (Q4) -----------------------------------------------------------------------


@pytest.mark.parametrize("variable", ["ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"])
def test_a_set_key_stops_the_scan_before_it_starts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, variable: str
) -> None:
    monkeypatch.setenv(variable, "sk-test-not-a-real-key")
    fake = FakeQuery([REPORT], result_message())
    result = scan(monkeypatch, fake, tmp_path)

    assert result.exit_code == 1
    assert f"{variable} is set" in result.stderr
    assert "--allow-api-key" in result.stderr
    assert "sk-test" not in result.output
    assert fake.prompts == []
    assert list(tmp_path.iterdir()) == []


def test_allow_api_key_lets_it_run(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-a-real-key")
    fake = FakeQuery([REPORT], result_message())
    result = scan(monkeypatch, fake, tmp_path, "--allow-api-key")

    assert result.exit_code == 0
    assert fake.prompts != []


def test_the_cli_uses_the_real_sdk_by_default() -> None:
    """Tests replace it; the autouse guard in conftest fails any test that doesn't."""
    assert auditor.cli.scan_query is sdk_query_fn
