"""Checker feedback is on by default, and every output names the mode (spec 013, ADR-015)."""

import inspect
import json
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Any

import pytest
from claude_agent_sdk import ClaudeAgentOptions, Message
from typer.testing import CliRunner, Result

import auditor.cli
from auditor.agent.options import ScanSettings
from auditor.agent.run import ScanRun, run_scan
from auditor.agent.tools import AuditTools
from auditor.cli import app
from auditor.evals.recordings import RecordingMeta, agent_hash, recordings_for
from auditor.evals.runner import EvalResult
from auditor.findings import ScanResult

from .agent.fakes import LOANS, Call, FakeQuery, loans_finding, result_message

runner = CliRunner()

REPO = Path(__file__).resolve().parents[1]
RECORDINGS = REPO / "tests" / "recordings"
SAMPLES = REPO / "samples"
SNAPSHOT = REPO / "tests" / "snapshots" / "recordings.scores.json"


@pytest.fixture(autouse=True)
def no_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)


# Where the default lives, and where it doesn't ----------------------------------------------------


# ScanSettings().checker_feedback is True: see test_default_settings in agent/test_options.py.


@pytest.mark.parametrize(
    "function", [AuditTools, agent_hash, recordings_for], ids=lambda f: f.__name__
)
def test_internal_functions_take_the_mode_as_a_required_keyword(
    function: Callable[..., object],
) -> None:
    parameter = inspect.signature(function).parameters["checker_feedback"]
    assert parameter.default is inspect.Parameter.empty
    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY


@pytest.mark.parametrize("model", [RecordingMeta, ScanResult, EvalResult], ids=lambda m: m.__name__)
def test_files_written_before_spec_008_still_read_as_no_feedback(model: type[Any]) -> None:
    assert model.model_fields["checker_feedback"].default is False


# auditor scan -------------------------------------------------------------------------------------


def scan_with(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *args: str) -> tuple[Result, bool]:
    seen: list[bool] = []

    async def spy(root: Any, settings: ScanSettings, **kwargs: Any) -> ScanRun:
        seen.append(settings.checker_feedback)
        return await run_scan(root, settings, **kwargs)

    fake = FakeQuery([Call("report_findings", {"findings": [loans_finding(0)]})], result_message())
    monkeypatch.setattr(auditor.cli, "scan_query", fake)
    monkeypatch.setattr(auditor.cli, "run_scan", spy)
    result = runner.invoke(app, ["scan", str(LOANS.repo), "--out", str(tmp_path), *args])
    assert result.exit_code == 0, result.output
    [mode] = seen
    return result, mode


@pytest.mark.parametrize(
    ("args", "expected"),
    [([], True), (["--checker-feedback"], True), (["--no-checker-feedback"], False)],
    ids=["default", "on", "off"],
)
def test_scan_uses_checker_feedback_unless_told_not_to(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, args: list[str], expected: bool
) -> None:
    _, mode = scan_with(monkeypatch, tmp_path, *args)
    assert mode is expected


def test_a_scan_without_feedback_says_so(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    off, _ = scan_with(monkeypatch, tmp_path / "off", "--no-checker-feedback")
    on, _ = scan_with(monkeypatch, tmp_path / "on")

    assert off.stdout.splitlines()[3] == "checker feedback: off"
    assert on.stdout.splitlines()[3] == "checker feedback: on, nothing to feed back"


# auditor eval -------------------------------------------------------------------------------------


async def refuse_agent(
    prompt: str, options: ClaudeAgentOptions, tools: AuditTools
) -> AsyncIterator[Message]:
    pytest.fail("A replay ran the agent")
    yield  # pragma: no cover - makes this an async generator


def replay(
    monkeypatch: pytest.MonkeyPatch, out: Path, *args: str, recordings: Path = RECORDINGS
) -> Result:
    monkeypatch.setattr(auditor.cli, "scan_query", refuse_agent)
    common = ["--samples-dir", str(SAMPLES), "--recordings-dir", str(recordings), "--out", str(out)]
    return runner.invoke(app, ["eval", "loans", *args, *common])


@pytest.mark.parametrize(
    ("args", "feedback", "label", "effort"),
    [
        ([], True, "checker feedback", "high"),
        # No-feedback recordings exist at medium only (spec 032, Q1), so that replay names it.
        (["--no-checker-feedback", "--effort", "medium"], False, "no checker feedback", "medium"),
    ],
    ids=["default", "off"],
)
def test_a_plain_eval_replays_the_committed_recordings_of_its_mode(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    args: list[str],
    feedback: bool,
    label: str,
    effort: str,
) -> None:
    result = replay(monkeypatch, tmp_path, *args)

    assert result.exit_code == 0, result.output
    assert result.stdout.splitlines()[0] == (
        f"loans  3 runs (replay, claude-haiku-5-5, {effort}, {label})"
    )
    [folder] = tmp_path.iterdir()
    evaluated = EvalResult.model_validate_json((folder / "eval.json").read_text(encoding="utf-8"))
    assert evaluated.checker_feedback is feedback
    [sample] = evaluated.samples
    names = [run.recording for run in sample.runs]
    assert all(name is not None and ("-fb-" in name) is feedback for name in names)

    pinned = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    for run in sample.runs:
        assert run.recording is not None
        key = f"loans/{Path(run.recording).name}"
        assert run.score.recall == pytest.approx(pinned[key]["recall"], abs=1e-4)
        assert list(run.score.bugs_hit) == pinned[key]["bugs_hit"]

    report = (folder / "eval.md").read_text(encoding="utf-8")
    assert f"- Mode: replay; model claude-haiku-5-5, effort {effort}, {label}; caps" in report


def test_a_plain_eval_replays_every_sample(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """With no options, eval replays the default model, effort and mode, and every sample has them
    (spec 032: Haiku at high effort with feedback)."""
    monkeypatch.setattr(auditor.cli, "scan_query", refuse_agent)
    common = ["--samples-dir", str(SAMPLES), "--recordings-dir", str(RECORDINGS)]

    result = runner.invoke(app, ["eval", *common, "--out", str(tmp_path)])

    assert result.exit_code == 0, result.output
    [folder] = tmp_path.iterdir()
    evaluated = EvalResult.model_validate_json((folder / "eval.json").read_text(encoding="utf-8"))
    assert (evaluated.effort, evaluated.checker_feedback) == ("high", True)
    assert sorted(s.sample for s in evaluated.samples) == ["invoicing", "loans", "rooms"]
    for sample in evaluated.samples:
        assert sample.problem == "", sample.problem
        assert len(sample.runs) == 3, sample.sample


@pytest.mark.parametrize(
    ("args", "wording"),
    [([], "with checker feedback"), (["--no-checker-feedback"], "without checker feedback")],
    ids=["default", "off"],
)
def test_the_no_recordings_problem_names_the_mode(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, args: list[str], wording: str
) -> None:
    result = replay(monkeypatch, tmp_path / "out", *args, recordings=tmp_path / "none")

    assert result.exit_code == 1
    expected = f"No recordings of loans with claude-haiku-5-5 at effort high {wording} in"
    assert f"loans  PROBLEM: {expected}" in result.stdout
