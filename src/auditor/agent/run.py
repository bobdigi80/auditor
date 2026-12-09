"""Run one scan: the SDK drives the agent, then the checker decides what to keep (spec 005)."""

import os
import time
from collections import Counter
from collections.abc import AsyncIterator, Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKError,
    Message,
    ResultMessage,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
)
from claude_agent_sdk import query as sdk_query

from auditor.agent.options import ScanSettings, build_options
from auditor.agent.prompts import USER_PROMPT
from auditor.agent.tools import AuditTools, short_name
from auditor.checker import check
from auditor.findings import ScanResult, ScanStatus, TokenUsage
from auditor.tools import RepoRoot

KEY_VARIABLES = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")
"""If either is set, Claude Code bills it instead of using the logged-in subscription."""

REJECTED_INPUT = ("Input validation error", "InputValidationError")
"""How the SDK words a tool call it refused before our handler ran: input that breaks the schema
(spec 005), and input that isn't valid JSON at all (spec 007's live run 3)."""


def rejected_input(text: str) -> bool:
    """Whether a tool error is the SDK refusing the input, so the handler never saw the call."""
    return any(marker in text for marker in REJECTED_INPUT)


QueryFn = Callable[[str, ClaudeAgentOptions, AuditTools], AsyncIterator[Message]]
"""Runs the agent. Tests pass a fake that yields scripted messages and calls the tools."""
ToolListener = Callable[[str, dict[str, Any]], None]


async def sdk_query_fn(
    prompt: str, options: ClaudeAgentOptions, tools: AuditTools
) -> AsyncIterator[Message]:
    """The real thing: the Claude Agent SDK, through the logged-in Claude Code."""
    async for message in sdk_query(prompt=prompt, options=options):
        yield message


def api_key_variables(environ: Mapping[str, str] | None = None) -> list[str]:
    """Which billing-key variables are set, so a scan can refuse to run on them (spec 005, Q4)."""
    env = os.environ if environ is None else environ
    return [name for name in KEY_VARIABLES if env.get(name)]


@dataclass(frozen=True)
class ScanRun:
    result: ScanResult
    messages: list[Message]


async def run_scan(
    root: RepoRoot,
    settings: ScanSettings,
    *,
    query: QueryFn = sdk_query_fn,
    on_tool: ToolListener | None = None,
) -> ScanRun:
    started_at = datetime.now(UTC)
    clock = time.monotonic()
    tools = AuditTools(root, checker_feedback=settings.checker_feedback)
    options = build_options(settings, root, tools.server())

    messages: list[Message] = []
    outcome: ResultMessage | None = None
    failure = ""
    calls: Counter[str] = Counter()
    tool_of: dict[str, str] = {}
    errors = 0
    rejections = 0

    try:
        async for message in query(USER_PROMPT, options, tools):
            messages.append(message)
            if isinstance(message, AssistantMessage):
                for block in message.content:
                    if isinstance(block, ToolUseBlock):
                        name = short_name(block.name)
                        calls[name] += 1
                        tool_of[block.id] = name
                        if on_tool is not None:
                            on_tool(name, block.input)
            elif isinstance(message, UserMessage) and isinstance(message.content, list):
                for block in message.content:
                    if isinstance(block, ToolResultBlock) and block.is_error:
                        errors += 1
                        if tool_of.get(block.tool_use_id) == "report_findings" and (
                            rejected_input(result_text(block))
                        ):
                            rejections += 1
            elif isinstance(message, ResultMessage):
                outcome = message
    except ClaudeSDKError as err:
        # After a failed run the SDK yields the error result, then raises. The result already
        # says what happened; the exception only matters when no result arrived.
        if outcome is None:
            failure = f"{type(err).__name__}: {err}"

    status, detail = _status(outcome, failure, reported=tools.reported is not None)
    usage = outcome.usage if outcome is not None and outcome.usage else {}
    result = ScanResult(
        check=check(root, tools.reported or []),
        status=status,
        status_detail=detail,
        model=settings.model,
        effort=settings.effort,
        turns=outcome.num_turns if outcome is not None else 0,
        # The SDK's own wall time, so a replayed run reports the time the live run took.
        duration_s=round(outcome.duration_ms / 1000, 1)
        if outcome is not None
        else round(time.monotonic() - clock, 1),
        usage=TokenUsage(
            input_tokens=int(usage.get("input_tokens") or 0),
            output_tokens=int(usage.get("output_tokens") or 0),
            cache_read_tokens=int(usage.get("cache_read_input_tokens") or 0),
            cache_write_tokens=int(usage.get("cache_creation_input_tokens") or 0),
        ),
        estimated_cost_usd=outcome.total_cost_usd if outcome is not None else None,
        tool_calls=dict(sorted(calls.items())),
        tool_errors=errors,
        report_rejections=rejections,
        started_at=started_at.isoformat(timespec="seconds"),
        checker_feedback=settings.checker_feedback,
        feedback_given=tools.feedback_given,
        dropped_before_feedback=tools.dropped_before_feedback,
    )
    return ScanRun(result=result, messages=messages)


def _status(
    outcome: ResultMessage | None, failure: str, *, reported: bool
) -> tuple[ScanStatus, str]:
    if outcome is None:
        return ScanStatus.ERROR, failure or "The agent ended without a result."
    if outcome.stop_reason == "refusal":
        return ScanStatus.REFUSED, "The model declined to continue."
    if outcome.subtype == "error_max_turns":
        return ScanStatus.TURN_CAP, f"Stopped at the turn limit ({outcome.num_turns} turns)."
    if outcome.subtype == "error_max_budget_usd":
        return ScanStatus.BUDGET_CAP, "Stopped at the usage budget."
    if outcome.subtype == "success" and not outcome.is_error:
        if reported:
            return ScanStatus.COMPLETED, ""
        return ScanStatus.NO_REPORT, "The agent finished without calling report_findings."
    reasons = [*(outcome.errors or []), outcome.result or ""]
    if outcome.api_error_status:
        reasons.append(f"API status {outcome.api_error_status}")
    detail = "; ".join(reason for reason in reasons if reason) or outcome.subtype
    return ScanStatus.ERROR, detail


def result_text(block: ToolResultBlock) -> str:
    if isinstance(block.content, str):
        return block.content
    if block.content is None:
        return ""
    return " ".join(str(part.get("text", "")) for part in block.content)
