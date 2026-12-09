"""A scripted stand-in for the Agent SDK's query(), built from the SDK's own message classes.

It plays the model's side: each Call becomes an AssistantMessage with a tool-use block, the real
tool handler runs (unless the call is marked rejected, as the SDK's schema check would), and the
result comes back as a UserMessage, just as the SDK reports it. No process starts and nothing
reaches the network.
"""

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    Message,
    ResultMessage,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
)

from auditor.agent.tools import AuditTools, qualified
from auditor.evals.answer_key import load_answer_key, sample_paths

LOANS = sample_paths(Path(__file__).resolve().parents[2] / "samples" / "loans")
LOANS_KEY = load_answer_key(LOANS.key)

# What the SDK says when a call's input fails the tool's schema (spec 005 report, deviation).
REJECTED = "Input validation error: 'evidence' is a required property"
# What it says when the input isn't even valid JSON (spec 007's live run 3, shortened).
UNPARSED = (
    "<tool_use_error>InputValidationError: mcp__auditor__report_findings was called with input "
    'that could not be parsed as JSON.\nYou sent (first 200 of 9141 bytes): {"findings": ['
)

USAGE = {
    "input_tokens": 1_200,
    "output_tokens": 340,
    "cache_read_input_tokens": 50_000,
    "cache_creation_input_tokens": 8_000,
}


@dataclass(frozen=True)
class Call:
    """One tool call the scripted model makes."""

    name: str
    args: dict[str, Any] = field(default_factory=dict[str, Any])
    rejected: bool = False
    """The SDK refuses the input before the handler runs."""
    rejection: str = REJECTED
    """What the SDK says when it refuses it."""


def result_message(
    subtype: str = "success",
    *,
    turns: int = 6,
    cost: float | None = 0.0123,
    stop_reason: str | None = "end_turn",
    is_error: bool = False,
    errors: list[str] | None = None,
) -> ResultMessage:
    return ResultMessage(
        subtype=subtype,
        duration_ms=4_000,
        duration_api_ms=3_500,
        is_error=is_error,
        num_turns=turns,
        session_id="fake-session",
        stop_reason=stop_reason,
        total_cost_usd=cost,
        usage=dict(USAGE),
        errors=errors,
    )


@dataclass
class FakeQuery:
    """A QueryFn. Records what it was given, so tests can check the prompt and options."""

    calls: list[Call]
    result: ResultMessage | None = None
    raises: Exception | None = None
    prompts: list[str] = field(default_factory=list[str])
    options: list[ClaudeAgentOptions] = field(default_factory=list[ClaudeAgentOptions])

    async def __call__(
        self, prompt: str, options: ClaudeAgentOptions, tools: AuditTools
    ) -> AsyncIterator[Message]:
        self.prompts.append(prompt)
        self.options.append(options)
        yield AssistantMessage(content=[TextBlock(text="Let me look around.")], model="fake")
        for n, call in enumerate(self.calls):
            use_id = f"toolu_{n:02}"
            block = ToolUseBlock(id=use_id, name=qualified(call.name), input=call.args)
            yield AssistantMessage(content=[block], model="fake")
            if call.rejected:
                content: list[dict[str, Any]] = [{"type": "text", "text": call.rejection}]
                is_error: bool | None = True
            else:
                output = await tools.handlers[call.name](call.args)
                content = output["content"]
                is_error = output.get("is_error")
            yield UserMessage(
                content=[ToolResultBlock(tool_use_id=use_id, content=content, is_error=is_error)]
            )
        if self.result is not None:
            yield self.result
        if self.raises is not None:
            raise self.raises


def loans_finding(index: int = 0, **overrides: object) -> dict[str, object]:
    """A finding quoting one planted bug's anchor in the loans sample: the checker keeps it."""
    bug = LOANS_KEY.bugs[index]
    data: dict[str, object] = {
        "file": bug.file,
        "line": bug.lines[0],
        "category": bug.category.value,
        "severity": bug.severity.value,
        "title": f"Problem {bug.id}",
        "evidence": bug.anchor,
        "explanation": "It goes wrong.",
        "suggested_fix": "Fix it.",
    }
    data.update(overrides)
    return data
