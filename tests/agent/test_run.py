"""run_scan with a scripted query: every outcome mapped, totals taken from the result (spec 005)."""

from typing import Any

import pytest
from claude_agent_sdk import ClaudeSDKError, ResultMessage

import auditor.agent.run
from auditor.agent.options import ScanSettings
from auditor.agent.prompts import USER_PROMPT
from auditor.agent.run import ScanRun, api_key_variables, run_scan, sdk_query_fn
from auditor.findings import DropReason, ScanStatus
from auditor.tools import RepoRoot

from ..conftest import REAL_QUERY_CALLED
from .fakes import LOANS, REJECTED, UNPARSED, Call, FakeQuery, loans_finding, result_message

pytestmark = pytest.mark.anyio

SETTINGS = ScanSettings(
    model="claude-test-1", effort="low", max_turns=9, max_budget_usd=0.2, checker_feedback=False
)

GOOD = loans_finding(0)
MISQUOTED = loans_finding(1, evidence="this text is nowhere in the file")
INVALID = loans_finding(2, severity="urgent")

EXPLORE = [
    Call("list_files"),
    Call("read_file", {"path": GOOD["file"]}),
    Call("grep", {"text": "def "}),
]
REPORT = Call("report_findings", {"findings": [GOOD, MISQUOTED, INVALID]})


@pytest.fixture
def root() -> RepoRoot:
    return RepoRoot(LOANS.repo)


async def scan(root: RepoRoot, fake: FakeQuery, **kwargs: Any) -> ScanRun:
    return await run_scan(root, SETTINGS, query=fake, **kwargs)


async def test_a_completed_run_is_checked_and_totalled(root: RepoRoot) -> None:
    fake = FakeQuery([*EXPLORE, REPORT], result_message(turns=6, cost=0.0123))
    run = await scan(root, fake)
    result = run.result

    assert result.status is ScanStatus.COMPLETED
    assert result.status_detail == ""
    assert [k.file for k in result.check.kept] == [GOOD["file"]]
    assert [d.reason for d in result.check.dropped] == [
        DropReason.EVIDENCE_NOT_FOUND,
        DropReason.INVALID,
    ]
    assert (result.model, result.effort, result.turns) == ("claude-test-1", "low", 6)
    assert result.duration_s == 4.0  # the SDK's duration_ms, so replays report the live time
    assert result.estimated_cost_usd == 0.0123
    assert result.usage.input_tokens == 1_200
    assert result.usage.output_tokens == 340
    assert result.usage.cache_read_tokens == 50_000
    assert result.usage.cache_write_tokens == 8_000
    assert result.tool_calls == {"grep": 1, "list_files": 1, "read_file": 1, "report_findings": 1}
    assert (result.tool_errors, result.report_rejections) == (0, 0)
    assert result.started_at.endswith("+00:00")
    # A text message, then a call and its result for each of the four tools, then the result.
    assert len(run.messages) == 1 + 2 * 4 + 1


async def test_the_agent_gets_our_prompt_and_options(root: RepoRoot) -> None:
    fake = FakeQuery([REPORT], result_message())
    await scan(root, fake)

    assert fake.prompts == [USER_PROMPT]
    [options] = fake.options
    assert (options.model, options.max_turns, options.max_budget_usd) == ("claude-test-1", 9, 0.2)
    assert options.cwd == root.path


async def test_success_without_a_report(root: RepoRoot) -> None:
    run = await scan(root, FakeQuery(EXPLORE, result_message()))

    assert run.result.status is ScanStatus.NO_REPORT
    assert "report_findings" in run.result.status_detail
    assert run.result.check.kept == ()


async def test_the_turn_cap_still_checks_what_was_reported(root: RepoRoot) -> None:
    capped = result_message("error_max_turns", turns=9, is_error=True)
    run = await scan(root, FakeQuery([REPORT], capped))

    assert run.result.status is ScanStatus.TURN_CAP
    assert "9 turns" in run.result.status_detail
    assert len(run.result.check.kept) == 1


async def test_the_budget_cap(root: RepoRoot) -> None:
    capped = result_message("error_max_budget_usd", is_error=True, cost=0.21)
    run = await scan(root, FakeQuery(EXPLORE, capped))

    assert run.result.status is ScanStatus.BUDGET_CAP
    assert run.result.estimated_cost_usd == 0.21


async def test_a_refusal(root: RepoRoot) -> None:
    run = await scan(root, FakeQuery(EXPLORE, result_message(stop_reason="refusal")))

    assert run.result.status is ScanStatus.REFUSED


async def test_an_error_result_keeps_its_reason(root: RepoRoot) -> None:
    failed = result_message("error_during_execution", is_error=True, errors=["usage limit hit"])
    run = await scan(root, FakeQuery(EXPLORE, failed))

    assert run.result.status is ScanStatus.ERROR
    assert "usage limit hit" in run.result.status_detail


async def test_an_error_result_followed_by_the_sdk_raising(root: RepoRoot) -> None:
    """The SDK yields the error result and then raises; the result says what happened."""
    capped = result_message("error_max_turns", turns=9, is_error=True)
    run = await scan(root, FakeQuery([REPORT], capped, raises=ClaudeSDKError("turns")))

    assert run.result.status is ScanStatus.TURN_CAP
    assert len(run.result.check.kept) == 1


async def test_the_sdk_failing_before_any_result(root: RepoRoot) -> None:
    run = await scan(root, FakeQuery(EXPLORE, raises=ClaudeSDKError("Not logged in")))
    result = run.result

    assert result.status is ScanStatus.ERROR
    assert result.status_detail == "ClaudeSDKError: Not logged in"
    assert (result.turns, result.estimated_cost_usd) == (0, None)
    assert result.tool_calls["read_file"] == 1


async def test_the_stream_ending_without_a_result(root: RepoRoot) -> None:
    run = await scan(root, FakeQuery(EXPLORE))

    assert run.result.status is ScanStatus.ERROR
    assert run.result.status_detail == "The agent ended without a result."


@pytest.mark.parametrize("rejection", [REJECTED, UNPARSED], ids=["schema", "unparsed JSON"])
async def test_a_report_rejected_by_the_sdk_is_counted(root: RepoRoot, rejection: str) -> None:
    """The deviation: the SDK refuses the whole call, and the model sends it again. It has two
    wordings, for input that breaks the schema and input that isn't JSON (spec 007)."""
    rejected = Call(
        "report_findings", {"findings": [{"file": "x"}]}, rejected=True, rejection=rejection
    )
    run = await scan(root, FakeQuery([rejected, REPORT], result_message()))
    result = run.result

    assert result.status is ScanStatus.COMPLETED
    assert result.report_rejections == 1
    assert result.tool_errors == 1
    assert result.tool_calls["report_findings"] == 2
    assert len(result.check.kept) == 1


async def test_tool_errors_are_counted_but_are_not_rejections(root: RepoRoot) -> None:
    calls = [Call("read_file", {"path": "../answer_key.toml"}), REPORT]
    run = await scan(root, FakeQuery(calls, result_message()))

    assert (run.result.tool_errors, run.result.report_rejections) == (1, 0)


async def test_the_last_report_wins(root: RepoRoot) -> None:
    calls = [REPORT, Call("report_findings", {"findings": []})]
    run = await scan(root, FakeQuery(calls, result_message()))

    assert run.result.status is ScanStatus.COMPLETED
    assert run.result.check.kept == ()
    assert run.result.tool_calls["report_findings"] == 2


async def test_each_tool_call_is_announced(root: RepoRoot) -> None:
    heard: list[tuple[str, dict[str, Any]]] = []

    def hear(name: str, args: dict[str, Any]) -> None:
        heard.append((name, args))

    await scan(root, FakeQuery([*EXPLORE, REPORT], result_message()), on_tool=hear)

    assert [name for name, _ in heard] == ["list_files", "read_file", "grep", "report_findings"]
    assert heard[1][1] == {"path": GOOD["file"]}


async def test_missing_usage_and_cost_become_zero_and_none(root: RepoRoot) -> None:
    bare = ResultMessage(
        subtype="success",
        duration_ms=1,
        duration_api_ms=1,
        is_error=False,
        num_turns=1,
        session_id="s",
    )
    run = await scan(root, FakeQuery([REPORT], bare))

    assert run.result.usage.input_tokens == 0
    assert run.result.estimated_cost_usd is None


# The guards -----------------------------------------------------------------------------------


async def test_the_real_query_is_never_reached_in_tests(root: RepoRoot) -> None:
    """The autouse guard in conftest: the default query would start Claude Code."""
    assert auditor.agent.run.run_scan.__kwdefaults__ is not None
    assert auditor.agent.run.run_scan.__kwdefaults__["query"] is sdk_query_fn

    with pytest.raises(pytest.fail.Exception, match=REAL_QUERY_CALLED):
        await run_scan(root, SETTINGS)


@pytest.mark.parametrize(
    ("env", "found"),
    [
        ({}, []),
        ({"ANTHROPIC_API_KEY": ""}, []),
        ({"ANTHROPIC_API_KEY": "x"}, ["ANTHROPIC_API_KEY"]),
        ({"ANTHROPIC_AUTH_TOKEN": "x", "OTHER": "y"}, ["ANTHROPIC_AUTH_TOKEN"]),
    ],
)
async def test_api_key_variables(env: dict[str, str], found: list[str]) -> None:
    assert api_key_variables(env) == found
