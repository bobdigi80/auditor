"""`auditor eval` and the runner: live with a scripted agent, then replayed (spec 006)."""

import json
from collections.abc import AsyncIterator
from pathlib import Path

import click
import pytest
from claude_agent_sdk import ClaudeAgentOptions, Message
from typer.testing import CliRunner, Result

import auditor.cli
from auditor.agent.options import ScanSettings
from auditor.agent.tools import AuditTools
from auditor.cli import app
from auditor.evals.answer_key import AnswerKeyError
from auditor.evals.runner import EvalError, EvalResult, available_samples, run_eval

from .agent.fakes import LOANS, LOANS_KEY, Call, FakeQuery, loans_finding, result_message

runner = CliRunner()

SAMPLES = LOANS.repo.parents[1]
DECOY = LOANS_KEY.decoys[0]
FINDINGS = [
    loans_finding(0),  # B01: a hit
    loans_finding(0, file=DECOY.file, line=DECOY.start, evidence=DECOY.anchor),  # D01
    loans_finding(1, evidence="nowhere in the file"),  # dropped by the checker
]


def agent() -> FakeQuery:
    calls = [Call("read_file", {"path": "loans/lending.py", "start": 1, "end": 20})]
    return FakeQuery([*calls, Call("report_findings", {"findings": FINDINGS})], result_message())


@pytest.fixture(autouse=True)
def no_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)


def evaluate(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    *args: str,
    fake: FakeQuery | None = None,
    out: str = "runs",
) -> Result:
    monkeypatch.setattr(auditor.cli, "scan_query", fake or refuse_agent)
    common = [
        "--samples-dir",
        str(SAMPLES),
        "--recordings-dir",
        str(tmp_path / "recordings"),
        "--out",
        str(tmp_path / out),
    ]
    return runner.invoke(app, ["eval", *args, *common])


async def refuse_agent(
    prompt: str, options: ClaudeAgentOptions, tools: AuditTools
) -> AsyncIterator[Message]:
    pytest.fail("A replay ran the agent")
    yield  # pragma: no cover - makes this an async generator


def eval_folder(tmp_path: Path, out: str = "runs") -> Path:
    [folder] = (tmp_path / out).iterdir()
    return folder


def record_two(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Result:
    return evaluate(
        monkeypatch, tmp_path, "loans", "--live", "--runs", "2", "--record", fake=agent()
    )


# Live ------------------------------------------------------------------------------------------


def test_a_live_eval_scores_each_run_and_records_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fake = agent()
    result = evaluate(
        monkeypatch, tmp_path, "loans", "--live", "--runs", "2", "--record", fake=fake
    )

    assert result.exit_code == 0, result.output
    assert len(fake.prompts) == 2
    assert result.stderr.splitlines()[1:] == [
        "  loans run 1/2 ... completed, recall 0.10, precision 0.50",
        "  loans run 2/2 ... completed, recall 0.10, precision 0.50",
    ]
    recordings = sorted((tmp_path / "recordings" / "loans").iterdir())
    assert [p.name.endswith(f"-{n}.json") for n, p in enumerate(recordings, 1)] == [True, True]

    folder = eval_folder(tmp_path)
    assert folder.name.endswith("-eval")
    assert sorted(p.name for p in folder.iterdir()) == [
        "eval.json",
        "eval.md",
        "loans-1",
        "loans-2",
    ]
    assert (folder / "loans-1" / "result.json").exists()
    assert "<article" in (folder / "loans-1" / "report.html").read_text(encoding="utf-8")
    assert '"version": "2.1.0"' in (folder / "loans-1" / "report.sarif").read_text(encoding="utf-8")
    evaluated = EvalResult.model_validate_json((folder / "eval.json").read_text(encoding="utf-8"))
    [sample] = evaluated.samples
    assert sample.summary is not None
    assert sample.summary.bug_hits["B01"] == 2
    assert sample.summary.decoy_hits["D01"] == 2
    assert sample.summary.invented_dropped == 2
    assert [run.recording is not None for run in sample.runs] == [True, True]


def test_the_summary_and_report(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    result = evaluate(
        monkeypatch,
        tmp_path,
        "loans",
        "--live",
        "--runs",
        "2",
        "--no-checker-feedback",
        fake=agent(),
    )

    lines = result.stdout.splitlines()
    assert lines[0] == "loans  2 runs (live, claude-haiku-5-5, medium, no checker feedback)"
    assert lines[1] == "  recall     0.10  (0.10-0.10)    precision  0.50  (0.50-0.50)"
    assert lines[2] == "    textbook 0.10  (0.10-0.10)    10 bugs"  # spec 007
    assert lines[3] == "  decoys hit 2     invented dropped 2    category agreement 1.00"
    assert lines[4].startswith("  extras found 0 ")  # loans has a known extra (spec 015)
    assert "est. cost $0.0246 (estimate; no charge on a subscription)" in lines[5]
    assert lines[6].startswith("report: ") and lines[6].endswith("-eval/eval.md")

    report = (eval_folder(tmp_path) / "eval.md").read_text(encoding="utf-8")
    assert "| Bug | Difficulty | Found |" in report
    assert "| B01 | textbook | 2 of 2 |" in report
    assert "| B02 | textbook | 0 of 2 |" in report
    assert "| D01 | 2 of 2 |" in report
    assert f"- Run 1, decoy (D01): `{DECOY.file}:{DECOY.start}-{DECOY.start}`" in report
    assert not (tmp_path / "recordings").exists()  # no --record, nothing saved


def test_live_json_output(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    result = evaluate(monkeypatch, tmp_path, "--live", "--runs", "1", "--json", fake=agent())

    assert result.exit_code == 0
    samples = EvalResult.model_validate_json(result.stdout).samples
    assert [s.sample for s in samples] == ["invoicing", "loans", "rooms"]  # every sample by default


def test_an_sdk_error_exits_1(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    failed = FakeQuery([], result_message("error_during_execution", is_error=True, errors=["x"]))
    result = evaluate(monkeypatch, tmp_path, "loans", "--live", "--runs", "1", fake=failed)

    assert result.exit_code == 1
    assert (eval_folder(tmp_path) / "eval.json").exists()


@pytest.mark.parametrize("variable", ["ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"])
def test_a_set_key_stops_a_live_eval(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, variable: str
) -> None:
    monkeypatch.setenv(variable, "sk-test-not-a-real-key")
    fake = agent()
    result = evaluate(monkeypatch, tmp_path, "loans", "--live", fake=fake)

    assert result.exit_code == 1
    assert f"{variable} is set" in result.stderr
    assert fake.prompts == []


# Replay ----------------------------------------------------------------------------------------


def test_a_replay_gives_the_live_numbers_without_the_agent(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    assert record_two(monkeypatch, tmp_path).exit_code == 0
    live = EvalResult.model_validate_json(
        (eval_folder(tmp_path) / "eval.json").read_text(encoding="utf-8")
    )

    monkeypatch.setenv("ANTHROPIC_API_KEY", "set, but a replay doesn't care")
    result = evaluate(monkeypatch, tmp_path, "loans", out="replay")  # refuse_agent stands by

    assert result.exit_code == 0, result.output
    replay_folder = eval_folder(tmp_path, "replay")
    replayed = EvalResult.model_validate_json(
        (replay_folder / "eval.json").read_text(encoding="utf-8")
    )
    assert replayed.mode == "replay"
    a, b = live.samples[0], replayed.samples[0]
    assert [r.score for r in b.runs] == [r.score for r in a.runs]
    assert b.summary is not None and a.summary is not None
    assert b.summary.recall == a.summary.recall
    assert b.summary.usage == a.summary.usage
    assert [r.recording for r in b.runs] == [r.recording for r in a.runs]
    assert sorted(p.name for p in replay_folder.iterdir()) == ["eval.json", "eval.md"]


def test_a_replay_with_no_recordings_exits_1(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    result = evaluate(monkeypatch, tmp_path, "loans")

    assert result.exit_code == 1
    assert "loans  PROBLEM: No recordings of loans with claude-haiku-5-5" in result.stdout


def test_checker_feedback_reaches_the_agent_and_the_report(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    misquoted = loans_finding(1, evidence="nowhere in the file")
    fake = FakeQuery(
        [
            Call("report_findings", {"findings": [loans_finding(0), misquoted]}),
            Call("report_findings", {"findings": [loans_finding(0)]}),
        ],
        result_message(),
    )

    result = evaluate(
        monkeypatch,
        tmp_path,
        "loans",
        "--live",
        "--runs",
        "1",
        "--record",
        "--checker-feedback",
        fake=fake,
    )

    assert result.exit_code == 0, result.output
    assert result.stdout.splitlines()[0] == (
        "loans  1 runs (live, claude-haiku-5-5, medium, checker feedback)"
    )
    report = (eval_folder(tmp_path) / "eval.md").read_text(encoding="utf-8")
    assert "| Fed back |" in report
    assert "| 1 | completed | 0.10 |" in report
    saved = list((tmp_path / "recordings" / "loans").glob("*.json"))
    assert [p.name.startswith("claude-haiku-5-5-fb-") for p in saved] == [True]

    # A replay without feedback doesn't use feedback recordings; a plain one (spec 013) does.
    off = evaluate(monkeypatch, tmp_path, "loans", "--no-checker-feedback", out="off")
    assert (
        "No recordings of loans with claude-haiku-5-5 at effort medium without checker feedback in"
        in off.stdout
    )
    plain = evaluate(monkeypatch, tmp_path, "loans", out="plain")
    assert plain.exit_code == 0, plain.output


def test_a_replay_only_uses_recordings_of_that_model(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    record_two(monkeypatch, tmp_path)
    result = evaluate(monkeypatch, tmp_path, "loans", "--model", "sonnet")

    assert result.exit_code == 1
    assert "No recordings of loans with claude-sonnet-5-5" in result.stdout


def test_a_stale_recording_exits_1_naming_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    record_two(monkeypatch, tmp_path)
    path = sorted((tmp_path / "recordings" / "loans").iterdir())[0]
    data = json.loads(path.read_text(encoding="utf-8"))
    data["meta"]["agent_hash"] = "0" * 64
    path.write_text(json.dumps(data), encoding="utf-8")

    result = evaluate(monkeypatch, tmp_path, "loans")

    assert result.exit_code == 1
    assert "PROBLEM" in result.stdout
    assert path.name in result.stdout
    assert "different prompts or tool definitions" in result.stdout


# Usage errors ----------------------------------------------------------------------------------


def test_record_needs_live(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    result = evaluate(monkeypatch, tmp_path, "loans", "--record")

    assert result.exit_code == 2
    assert "only works with --live" in click.unstyle(result.output)  # CI colours the panel


def test_an_unknown_sample_exits_1(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    result = evaluate(monkeypatch, tmp_path, "nope")

    assert result.exit_code == 1
    assert "There's no sample called 'nope'. Samples: invoicing, loans, rooms." in result.stderr


# The runner directly -----------------------------------------------------------------------------


def test_available_samples(tmp_path: Path) -> None:
    assert available_samples(SAMPLES) == ["invoicing", "loans", "rooms"]
    assert available_samples(tmp_path / "missing") == []


@pytest.mark.anyio
async def test_an_invalid_key_stops_the_eval_before_any_run(tmp_path: Path) -> None:
    sample = tmp_path / "broken"
    (sample / "repo").mkdir(parents=True)
    (sample / "answer_key.toml").write_text("not = [valid", encoding="utf-8")
    fake = agent()

    with pytest.raises(EvalError, match="isn't valid TOML") as err:
        await run_eval(["broken"], ScanSettings(), mode="live", samples_dir=tmp_path, query=fake)
    assert isinstance(err.value.__cause__, AnswerKeyError)
    assert fake.prompts == []


@pytest.mark.anyio
async def test_a_live_eval_runs_n_times(tmp_path: Path) -> None:
    fake = agent()
    result = await run_eval(
        ["loans"], ScanSettings(), mode="live", runs=3, samples_dir=SAMPLES, query=fake
    )

    assert len(fake.prompts) == 3
    assert result.samples[0].summary is not None
    assert result.samples[0].summary.runs == 3
    assert [r.recording for r in result.samples[0].runs] == [None, None, None]


# Recording paths (spec 017) --------------------------------------------------------------------


def _no_local_path(text: str, tmp_path: Path) -> bool:
    return str(tmp_path) not in text and tmp_path.as_posix() not in text


def test_a_recording_outside_the_working_folder_is_named_by_sample_and_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    assert record_two(monkeypatch, tmp_path).exit_code == 0
    names = [p.name for p in sorted((tmp_path / "recordings" / "loans").iterdir())]
    live = (eval_folder(tmp_path) / "eval.json").read_text(encoding="utf-8")

    result = evaluate(monkeypatch, tmp_path, "loans", out="replay")
    replayed = (eval_folder(tmp_path, "replay") / "eval.json").read_text(encoding="utf-8")

    assert result.exit_code == 0, result.output
    for text in (live, replayed):
        runs = EvalResult.model_validate_json(text).samples[0].runs
        assert [r.recording for r in runs] == [f"loans/{name}" for name in names]
        assert _no_local_path(text, tmp_path)
    report = (eval_folder(tmp_path, "replay") / "eval.md").read_text(encoding="utf-8")
    assert _no_local_path(report, tmp_path)


def test_a_recording_inside_the_working_folder_is_relative_to_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    assert record_two(monkeypatch, tmp_path).exit_code == 0

    runs = (
        EvalResult.model_validate_json(
            (eval_folder(tmp_path) / "eval.json").read_text(encoding="utf-8")
        )
        .samples[0]
        .runs
    )

    assert [r.recording for r in runs] == [
        f"recordings/loans/{p.name}" for p in sorted((tmp_path / "recordings" / "loans").iterdir())
    ]


def test_the_no_recordings_problem_names_no_local_path(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    result = evaluate(monkeypatch, tmp_path, "loans")

    assert result.exit_code == 1
    assert "without checker feedback" not in result.stdout  # the default is on (013)
    [problem] = [line for line in result.stdout.splitlines() if "PROBLEM" in line]
    assert problem.endswith("in loans/ under --recordings-dir.")
    assert _no_local_path(problem, tmp_path)  # the report: line names --out, which we chose
