"""Recordings: a live scan saved, scrubbed, so it can be replayed for free (spec 006, ADR-006).

A recording holds only what replay needs: the assistant's text, each tool call and its result,
and the final result. Everything else the SDK sends (the init message with its absolute paths
and skill lists, rate-limit events, thinking, session ids) is dropped before it's written.

Replay runs our real tool handlers again and checks each output against the recording, so a
recording made before the sample, the tools or the prompt changed fails as stale instead of
quietly scoring a different agent.
"""

import hashlib
import json
import re
from collections.abc import AsyncIterator, Iterator, Sequence
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from typing import Annotated, Any, Literal, cast

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    Message,
    ResultMessage,
    SystemMessage,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
)
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from auditor import __version__
from auditor.agent.options import ScanSettings
from auditor.agent.prompts import SYSTEM_PROMPT, USER_PROMPT
from auditor.agent.run import QueryFn, rejected_input, result_text
from auditor.agent.tools import AuditTools, qualified, short_name
from auditor.tools import RepoRoot

RECORDINGS_DIR = Path("tests") / "recordings"


class RecordingError(ValueError):
    """A recording can't be read, or can't safely be written."""


class RecordingStale(RecordingError):
    """The recording no longer describes this agent or this sample, so it must be re-made."""


# The format -------------------------------------------------------------------------------------


class _Event(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class TextEvent(_Event):
    kind: Literal["text"] = "text"
    text: str


class ToolUseEvent(_Event):
    kind: Literal["tool_use"] = "tool_use"
    id: str
    name: str
    """Our short name: list_files, read_file, grep or report_findings."""
    input: dict[str, Any]


class ToolResultEvent(_Event):
    kind: Literal["tool_result"] = "tool_result"
    id: str
    is_error: bool
    text: str


Event = Annotated[TextEvent | ToolUseEvent | ToolResultEvent, Field(discriminator="kind")]


class RecordedResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    subtype: str
    num_turns: int
    duration_ms: int
    is_error: bool
    stop_reason: str | None = None
    usage: dict[str, Any] | None = None
    total_cost_usd: float | None = None
    errors: list[str] | None = None


class RecordingMeta(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    sample: str
    model: str
    effort: str
    max_turns: int
    max_budget_usd: float
    recorded_at: str
    """UTC, ISO 8601."""
    auditor_version: str
    sdk_version: str
    claude_code_version: str | None
    agent_hash: str
    """SHA-256 of the prompts and tool definitions the run used (see agent_hash())."""
    checker_feedback: bool = False
    """Spec 008. Recordings made before it have no such field and load as False. This default
    describes old files, not new runs (ScanSettings defaults to feedback on, spec 013)."""


class Recording(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    meta: RecordingMeta
    events: tuple[Event, ...]
    result: RecordedResult | None


def agent_hash(root: RepoRoot, *, checker_feedback: bool) -> str:
    """Fingerprint everything the model is told: both prompts and every tool's definition,
    as they are in the run's feedback mode (spec 008)."""
    tools = [
        {"name": t.name, "description": t.description, "input_schema": t.input_schema}
        for t in AuditTools(root, checker_feedback=checker_feedback).definitions()
    ]
    text = json.dumps(
        {"system": SYSTEM_PROMPT, "user": USER_PROMPT, "tools": tools}, sort_keys=True
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# Recording a live run ---------------------------------------------------------------------------


def from_messages(
    messages: Sequence[Message], *, sample: str, root: RepoRoot, settings: ScanSettings
) -> Recording:
    """Keep only what replay needs, and refuse anything that would leak a local path."""
    events: list[TextEvent | ToolUseEvent | ToolResultEvent] = []
    result: RecordedResult | None = None
    claude_code: str | None = None
    for message in messages:
        if isinstance(message, SystemMessage) and message.subtype == "init":
            found = message.data.get("claude_code_version")
            claude_code = found if isinstance(found, str) else None
        elif isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, TextBlock):
                    events.append(TextEvent(text=block.text))
                elif isinstance(block, ToolUseBlock):
                    name = short_name(block.name)
                    events.append(ToolUseEvent(id=block.id, name=name, input=block.input))
        elif isinstance(message, UserMessage) and isinstance(message.content, list):
            for block in message.content:
                if isinstance(block, ToolResultBlock):
                    events.append(
                        ToolResultEvent(
                            id=block.tool_use_id,
                            is_error=bool(block.is_error),
                            text=result_text(block),
                        )
                    )
        elif isinstance(message, ResultMessage):
            result = RecordedResult(
                subtype=message.subtype,
                num_turns=message.num_turns,
                duration_ms=message.duration_ms,
                is_error=message.is_error,
                stop_reason=message.stop_reason,
                usage=message.usage,
                total_cost_usd=message.total_cost_usd,
                errors=message.errors,
            )
    recording = Recording(
        meta=RecordingMeta(
            sample=sample,
            model=settings.model,
            effort=settings.effort,
            max_turns=settings.max_turns,
            max_budget_usd=settings.max_budget_usd,
            recorded_at=datetime.now(UTC).isoformat(timespec="seconds"),
            auditor_version=__version__,
            sdk_version=version("claude-agent-sdk"),
            claude_code_version=claude_code,
            agent_hash=agent_hash(root, checker_feedback=settings.checker_feedback),
            checker_feedback=settings.checker_feedback,
        ),
        events=tuple(events),
        result=result,
    )
    refuse_local_paths(recording, root)
    return recording


_LOCAL_PATH = re.compile(
    r"(?<![A-Za-z])[A-Za-z]:[\\/]+[^\\/\s'\"]+[\\/]+[^\\/\s'\"]"
    r"|\\\\[A-Za-z0-9][\w.-]*\\[\w$.-]"
)
"""A drive path with at least two segments (C:\\Users\\x, c:/src/repo), or a UNC path: two
backslashes, a host, a backslash and a share. A one-segment example such as 'C:/x' (spec 012) or
a bare double backslash in escaped code (spec 007) doesn't count; real local paths are deeper,
and the sample root and home folder are also refused by exact match."""


def refuse_local_paths(recording: Recording, root: RepoRoot) -> None:
    forbidden = {str(root.path), root.path.as_posix(), str(Path.home()), Path.home().as_posix()}
    for text in _strings(recording.model_dump(mode="json")):
        if _LOCAL_PATH.search(text) or any(path in text for path in forbidden):
            raise RecordingError(
                "The recording contains what looks like a local path, so it wasn't written: "
                f"{text[:80]!r}"
            )


def _strings(value: object) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in cast(dict[object, object], value).items():
            yield str(key)
            yield from _strings(item)
    elif isinstance(value, list):
        for item in cast(list[object], value):
            yield from _strings(item)


def save(recording: Recording, folder: Path) -> Path:
    """<model>[-fb]-<UTC yyyymmdd-HHMM>-<n>.json, numbered so nothing is overwritten."""
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.fromisoformat(recording.meta.recorded_at).strftime("%Y%m%d-%H%M")
    n = 1
    config = recording.meta.model + ("-fb" if recording.meta.checker_feedback else "")
    while (path := folder / f"{config}-{stamp}-{n}.json").exists():
        n += 1
    path.write_text(recording.model_dump_json(indent=2) + "\n", encoding="utf-8", newline="\n")
    return path


def load(path: Path) -> Recording:
    try:
        return Recording.model_validate_json(path.read_text(encoding="utf-8"))
    except OSError as err:
        raise RecordingError(f"can't read {path.name}: {err.strerror}") from err
    except ValidationError as err:
        raise RecordingError(f"{path.name} isn't a valid recording: {err}") from err


def recordings_for(
    sample: str,
    model: str,
    effort: str,
    base: Path = RECORDINGS_DIR,
    *,
    checker_feedback: bool,
) -> list[Path]:
    """The recordings of one sample made with this model, effort and feedback mode, oldest
    first."""
    folder = base / sample
    if not folder.is_dir():
        return []
    found: list[Path] = []
    for path in sorted(folder.glob("*.json")):
        meta = load(path).meta
        if (meta.model, meta.effort, meta.checker_feedback) == (model, effort, checker_feedback):
            found.append(path)
    return found


# Replaying one ----------------------------------------------------------------------------------


def replay_query(recording: Recording, name: str = "recording") -> QueryFn:
    """A QueryFn that plays the recording back, running our real tools and checking them."""

    async def query(
        prompt: str, options: ClaudeAgentOptions, tools: AuditTools
    ) -> AsyncIterator[Message]:
        if recording.meta.agent_hash != agent_hash(
            tools.root, checker_feedback=tools.checker_feedback
        ):
            raise RecordingStale(
                f"{name} was made with different prompts or tool definitions. Re-record it."
            )
        calls: dict[str, ToolUseEvent] = {}
        for event in recording.events:
            if isinstance(event, TextEvent):
                yield AssistantMessage(content=[TextBlock(text=event.text)], model="replay")
            elif isinstance(event, ToolUseEvent):
                calls[event.id] = event
                block = ToolUseBlock(id=event.id, name=qualified(event.name), input=event.input)
                yield AssistantMessage(content=[block], model="replay")
            else:
                await _check_result(event, calls.get(event.id), tools, name)
                yield UserMessage(
                    content=[
                        ToolResultBlock(
                            tool_use_id=event.id,
                            content=[{"type": "text", "text": event.text}],
                            is_error=event.is_error,
                        )
                    ]
                )
        if recording.result is not None:
            r = recording.result
            yield ResultMessage(
                subtype=r.subtype,
                duration_ms=r.duration_ms,
                duration_api_ms=r.duration_ms,
                is_error=r.is_error,
                num_turns=r.num_turns,
                session_id="replay",
                stop_reason=r.stop_reason,
                total_cost_usd=r.total_cost_usd,
                usage=r.usage,
                errors=r.errors,
            )

    return query


async def _check_result(
    event: ToolResultEvent, call: ToolUseEvent | None, tools: AuditTools, name: str
) -> None:
    """Run the real handler again; its output must be what the live run saw."""
    if call is None or call.name not in tools.handlers:
        raise RecordingStale(f"{name} has a result for a tool call it doesn't contain.")
    if event.is_error and rejected_input(event.text):
        return  # the SDK refused the input live, so the handler never ran
    output = await tools.handlers[call.name](call.input)
    text = " ".join(str(part.get("text", "")) for part in output["content"])
    if text != event.text or bool(output.get("is_error")) != event.is_error:
        raise RecordingStale(
            f"{name}: {call.name}({json.dumps(call.input)}) now gives a different result. "
            "The sample or the tools changed since it was recorded. Re-record it."
        )
