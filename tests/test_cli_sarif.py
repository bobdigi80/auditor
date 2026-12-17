"""`auditor sarif`: a scan's SARIF for GitHub code scanning, with paths from the repo root
(spec 027). It calls no model and no network."""

import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from auditor.cli import app
from auditor.sarif import sarif_json

from .test_html_report import FINDINGS, LOANS_ROOT, scan_result

runner = CliRunner()


@pytest.fixture
def result_json(tmp_path: Path) -> Path:
    path = tmp_path / "result.json"
    path.write_text(scan_result(LOANS_ROOT, FINDINGS).model_dump_json(indent=2), encoding="utf-8")
    return path


def run(*args: str) -> Any:
    return runner.invoke(app, ["sarif", *args])


def locations(path: Path) -> list[Any]:
    log = json.loads(path.read_text(encoding="utf-8"))
    return [found["locations"][0]["physicalLocation"] for found in log["runs"][0]["results"]]


def test_writes_repo_root_paths_with_the_code_around_them(
    result_json: Path, tmp_path: Path
) -> None:
    out = tmp_path / "code-scanning.sarif"
    outcome = run(
        str(result_json),
        "--path-prefix",
        "samples/loans/repo",
        "--root",
        str(LOANS_ROOT.path),
        "--out",
        str(out),
    )
    assert outcome.exit_code == 0, outcome.output
    found = locations(out)
    assert len(found) == len(FINDINGS)
    for location in found:
        assert location["artifactLocation"]["uri"].startswith("samples/loans/repo/loans/")
        assert "contextRegion" in location
    text = out.read_text(encoding="utf-8")
    assert LOANS_ROOT.path.as_posix().lstrip("/") not in text
    assert str(LOANS_ROOT.path) not in text


def test_the_file_is_what_sarif_json_writes(result_json: Path, tmp_path: Path) -> None:
    out = tmp_path / "out.sarif"
    assert run(str(result_json), "--out", str(out)).exit_code == 0
    expected = sarif_json(scan_result(LOANS_ROOT, FINDINGS))
    assert out.read_text(encoding="utf-8") == expected  # no prefix, no root: no context
    assert all("contextRegion" not in location for location in locations(out))


def test_a_climbing_prefix_is_refused_and_nothing_is_written(
    result_json: Path, tmp_path: Path
) -> None:
    out = tmp_path / "out.sarif"
    outcome = run(str(result_json), "--path-prefix", "../elsewhere", "--out", str(out))
    assert outcome.exit_code == 1
    assert "relative folder" in outcome.stderr
    assert not out.exists()


def test_a_missing_file_is_refused(tmp_path: Path) -> None:
    out = tmp_path / "out.sarif"
    outcome = run(str(tmp_path / "nope.json"), "--out", str(out))
    assert outcome.exit_code == 1
    assert "Can't read" in outcome.stderr
    assert not out.exists()


def test_a_file_that_isnt_a_scan_result_is_refused(tmp_path: Path) -> None:
    bad = tmp_path / "result.json"
    bad.write_text('{"status": "completed"}', encoding="utf-8")
    out = tmp_path / "out.sarif"
    outcome = run(str(bad), "--out", str(out))
    assert outcome.exit_code == 1
    assert "isn't a scan result" in outcome.stderr
    assert not out.exists()


def test_a_root_that_isnt_a_folder_is_refused(result_json: Path, tmp_path: Path) -> None:
    out = tmp_path / "out.sarif"
    outcome = run(str(result_json), "--root", str(tmp_path / "missing"), "--out", str(out))
    assert outcome.exit_code == 1
    assert not out.exists()
