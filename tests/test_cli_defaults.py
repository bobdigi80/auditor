"""The CLI takes every default from ScanSettings and options.py, so they can't drift (spec 011)."""

import inspect
from collections.abc import Callable
from pathlib import Path
from typing import Any

import click
import pytest
from typer.testing import CliRunner

import auditor.cli
from auditor.agent.options import DEFAULT_MODEL, DEFAULT_MODEL_ALIAS, MODELS, ScanSettings
from auditor.agent.run import ScanRun, run_scan
from auditor.cli import app
from auditor.evals.runner import EvalResult

from .agent.fakes import LOANS, Call, FakeQuery, loans_finding, result_message

runner = CliRunner()


@pytest.fixture(autouse=True)
def no_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)


def test_the_default_model_is_named_by_its_alias() -> None:
    assert MODELS[DEFAULT_MODEL_ALIAS] == DEFAULT_MODEL
    assert ScanSettings().model == DEFAULT_MODEL


def test_scan_with_no_options_runs_with_the_default_settings(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    seen: list[ScanSettings] = []

    async def spy(root: Any, settings: ScanSettings, **kwargs: Any) -> ScanRun:
        seen.append(settings)
        return await run_scan(root, settings, **kwargs)

    fake = FakeQuery([Call("report_findings", {"findings": [loans_finding(0)]})], result_message())
    monkeypatch.setattr(auditor.cli, "scan_query", fake)
    monkeypatch.setattr(auditor.cli, "run_scan", spy)

    result = runner.invoke(app, ["scan", str(LOANS.repo), "--out", str(tmp_path)])

    assert result.exit_code == 0, result.output
    assert seen == [ScanSettings()]


def test_eval_with_no_options_runs_with_the_default_settings(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    seen: list[ScanSettings] = []

    async def spy(names: list[str], settings: ScanSettings, **kwargs: Any) -> EvalResult:
        seen.append(settings)
        raise click.exceptions.Exit(0)  # the settings are all this test needs

    monkeypatch.setattr(auditor.cli, "run_eval", spy)

    runner.invoke(app, ["eval", "loans", "--out", str(tmp_path)])

    assert seen == [ScanSettings()]


@pytest.mark.parametrize("command", [auditor.cli.scan, auditor.cli.eval_], ids=["scan", "eval"])
def test_help_still_shows_the_model_alias(command: Callable[..., None]) -> None:
    """typer takes each option's default from the signature, so --help shows "haiku"."""
    assert inspect.signature(command).parameters["model"].default == "haiku"
    assert DEFAULT_MODEL_ALIAS == "haiku"
