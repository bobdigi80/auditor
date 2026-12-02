from pathlib import Path

import pytest
from typer.testing import CliRunner

from auditor import __version__
from auditor.cli import app
from auditor.findings import CheckResult, DropReason

runner = CliRunner()


def test_version_prints_name_and_version() -> None:
    result = runner.invoke(app, ["--version"])

    assert result.exit_code == 0
    assert result.output.strip() == f"auditor {__version__}"


def test_help_exits_cleanly() -> None:
    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0
    assert "Audit a code repository" in result.output


DEMO = Path(__file__).parents[1] / "examples" / "verify-demo"


def test_verify_the_demo() -> None:
    result = runner.invoke(app, ["verify", str(DEMO / "repo"), str(DEMO / "findings.json")])

    assert result.exit_code == 0
    lines = result.output.splitlines()
    assert lines[0] == "KEPT     app.py:5  security  Hard-coded database password"
    assert "KEPT     app.py:9  security  SQL built from user input" in lines
    assert any(line.startswith("DROPPED  #5  evidence_not_found") for line in lines)
    assert "It appears at line 10." in result.output
    assert lines[-1] == "4 kept, 5 dropped."


def test_verify_json_parses_back_into_a_check_result() -> None:
    args = ["verify", str(DEMO / "repo"), str(DEMO / "findings.json"), "--json"]
    result = runner.invoke(app, args)

    assert result.exit_code == 0
    parsed = CheckResult.model_validate_json(result.output)
    assert [k.matched_line for k in parsed.kept] == [5, 9, 14, 21]
    assert [d.reason for d in parsed.dropped] == [
        DropReason.EVIDENCE_NOT_FOUND,
        DropReason.EVIDENCE_NOT_FOUND,
        DropReason.INVALID,
        DropReason.DUPLICATE,
        DropReason.FILE_REJECTED,
    ]


def test_verify_a_missing_repo_fails(tmp_path: Path) -> None:
    result = runner.invoke(app, ["verify", str(tmp_path / "nope"), str(DEMO / "findings.json")])

    assert result.exit_code == 1
    assert "does not exist" in result.output


@pytest.mark.parametrize(
    ("content", "message"),
    [("{not json", "isn't valid JSON"), ('{"findings": []}', "must hold a JSON list")],
)
def test_verify_a_bad_findings_file_fails(tmp_path: Path, content: str, message: str) -> None:
    bad = tmp_path / "findings.json"
    bad.write_text(content)
    result = runner.invoke(app, ["verify", str(DEMO / "repo"), str(bad)])

    assert result.exit_code == 1
    assert message in result.output
