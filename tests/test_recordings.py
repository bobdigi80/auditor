"""Recordings: scrubbed when saved, faithful when replayed, and loud when stale (spec 006)."""

from dataclasses import replace
from pathlib import Path

import pytest
from claude_agent_sdk import (
    AssistantMessage,
    Message,
    RateLimitEvent,
    RateLimitInfo,
    SystemMessage,
    TextBlock,
    ThinkingBlock,
)

from auditor.agent.options import ScanSettings
from auditor.agent.run import ScanRun, run_scan
from auditor.evals.recordings import (
    Recording,
    RecordingError,
    RecordingStale,
    TextEvent,
    ToolResultEvent,
    ToolUseEvent,
    agent_hash,
    from_messages,
    load,
    recordings_for,
    replay_query,
    save,
)
from auditor.findings import ScanStatus
from auditor.tools import RepoRoot

from .agent.fakes import LOANS, UNPARSED, Call, FakeQuery, loans_finding, result_message

pytestmark = pytest.mark.anyio

ROOT = RepoRoot(LOANS.repo)
SETTINGS = ScanSettings(
    model="claude-test-1", effort="medium", max_turns=9, max_budget_usd=0.2, checker_feedback=False
)

GOOD = loans_finding(0)
CALLS = [
    Call("list_files"),
    Call("read_file", {"path": GOOD["file"], "start": 75, "end": 85}),
    Call("grep", {"text": "except"}),
    Call("read_file", {"path": "../answer_key.toml"}),  # a tool error, recorded as one
    Call("report_findings", {"findings": [{"file": "x"}]}, rejected=True),
    Call("report_findings", {"findings": [GOOD, loans_finding(1, evidence="not in the file")]}),
]


async def live_run(calls: list[Call] = CALLS) -> ScanRun:
    return await run_scan(ROOT, SETTINGS, query=FakeQuery(calls, result_message(turns=7)))


def record(messages: list[Message]) -> Recording:
    return from_messages(messages, sample="loans", root=ROOT, settings=SETTINGS)


async def test_a_recording_holds_the_calls_results_and_result() -> None:
    recording = record((await live_run()).messages)

    kinds = [e.kind for e in recording.events]
    assert kinds[0] == "text"
    assert kinds.count("tool_use") == kinds.count("tool_result") == len(CALLS)
    first = recording.events[1]
    assert isinstance(first, ToolUseEvent)
    assert (first.name, first.input) == ("list_files", {})  # short names, not mcp__auditor__
    assert recording.result is not None
    assert (recording.result.subtype, recording.result.num_turns) == ("success", 7)
    meta = recording.meta
    assert (meta.sample, meta.model, meta.effort, meta.max_turns) == (
        "loans",
        "claude-test-1",
        "medium",
        9,
    )
    assert meta.agent_hash == agent_hash(ROOT, checker_feedback=False)


async def test_a_recording_round_trips_through_a_file(tmp_path: Path) -> None:
    recording = record((await live_run()).messages)
    path = save(recording, tmp_path / "loans")

    assert path.name.startswith("claude-test-1-") and path.name.endswith("-1.json")
    assert load(path) == recording
    assert save(recording, tmp_path / "loans").name.endswith("-2.json")  # never overwrites


async def test_the_scrub_drops_everything_replay_doesnt_need() -> None:
    messages = (await live_run()).messages
    init = SystemMessage(
        subtype="init",
        data={
            "cwd": str(ROOT.path),
            "session_id": "session-1234",
            "claude_code_version": "2.1.332",
            "skills": ["design", "dataviz"],
            "mcp_servers": [{"name": "claude.ai Spotify"}],
        },
    )
    rate = RateLimitEvent(
        rate_limit_info=RateLimitInfo(status="allowed"), uuid="uuid-5678", session_id="session-1234"
    )
    thinking = AssistantMessage(
        content=[ThinkingBlock(thinking="private reasoning", signature="sig-9")], model="m"
    )
    recording = record([init, rate, thinking, *messages])
    text = recording.model_dump_json()

    for leaked in ("session-1234", "uuid-5678", "private reasoning", "sig-9", "Spotify", "dataviz"):
        assert leaked not in text
    assert "cwd" not in text
    assert recording.meta.claude_code_version == "2.1.332"


@pytest.mark.parametrize(
    "text",
    [
        "Found it in C:\\src\\auditor\\samples",
        "see c:/users/someone/file.py",
        "on \\\\server\\share\\repo",
        "admin share \\\\fileserver\\c$\\data",
        "escaped in code: C:\\\\Users\\\\someone\\\\notes.txt",
        "the system folder C:\\Windows\\System32",
        "by address \\\\192.168.1.5\\builds",
        f"the root is {ROOT.path.as_posix()}",
        f"home is {Path.home()}",
    ],
)
async def test_a_recording_with_a_local_path_is_refused(text: str) -> None:
    messages = (await live_run()).messages
    leaky = AssistantMessage(content=[TextBlock(text=text)], model="m")

    with pytest.raises(RecordingError, match="local path"):
        record([leaky, *messages])


@pytest.mark.parametrize(
    "text",
    [
        # Spec 007's live run, word for word: the SDK echoing a malformed report whose C#
        # evidence was JSON-escaped. A double backslash before a quote isn't a UNC path.
        '"evidence":"$\\\\"SELECT {Columns} FROM custo\nCommon causes: unescaped backslashes '
        "in file paths (use / or \\\\\\\\), unescaped control characters",
        'var lines = text.Split("\\\\n\\\\t");',
        'var pattern = @"\\\\d+";',
        # Spec 012's live run 3: an example in an explanation, not a path on this machine.
        "a rooted path such as '/etc/x' or 'C:/x' replaces the folder entirely",
    ],
)
async def test_escaped_backslashes_in_code_are_not_a_local_path(text: str) -> None:
    messages = (await live_run()).messages
    quoted = AssistantMessage(content=[TextBlock(text=text)], model="m")

    assert record([quoted, *messages]).events[0].kind == "text"


async def test_urls_are_not_mistaken_for_paths() -> None:
    messages = (await live_run()).messages
    note = AssistantMessage(content=[TextBlock(text="See https://example.com/x")], model="m")

    assert record([note, *messages]).events[0] == TextEvent(text="See https://example.com/x")


# Replay ----------------------------------------------------------------------------------------


async def test_replay_reproduces_the_run() -> None:
    live = await live_run()
    recording = record(live.messages)
    replayed = await run_scan(ROOT, SETTINGS, query=replay_query(recording))

    a, b = live.result, replayed.result
    assert b.check == a.check
    assert (b.status, b.turns, b.usage, b.estimated_cost_usd) == (
        a.status,
        a.turns,
        a.usage,
        a.estimated_cost_usd,
    )
    assert (b.tool_calls, b.tool_errors, b.report_rejections) == (
        a.tool_calls,
        a.tool_errors,
        a.report_rejections,
    )
    assert b.duration_s == a.duration_s == 4.0
    assert (len(b.check.kept), len(b.check.dropped), b.report_rejections) == (1, 1, 1)


async def test_replay_skips_a_call_the_sdk_could_not_parse() -> None:
    """Spec 007's live run 3: the handler never saw this call, so replay mustn't run it."""
    unparsed = Call(
        "report_findings",
        {"__unparsedToolInput": {"raw": '{"findings": [{"file": "x", ', "len": 9141}},
        rejected=True,
        rejection=UNPARSED,
    )
    live = await live_run([unparsed, CALLS[-1]])
    replayed = await run_scan(ROOT, SETTINGS, query=replay_query(record(live.messages)))

    assert live.result.report_rejections == replayed.result.report_rejections == 1
    assert replayed.result.check == live.result.check


async def test_replay_of_a_capped_run() -> None:
    capped = result_message("error_max_turns", turns=9, is_error=True)
    live = await run_scan(ROOT, SETTINGS, query=FakeQuery(CALLS[:2], capped))
    replayed = await run_scan(ROOT, SETTINGS, query=replay_query(record(live.messages)))

    assert replayed.result.status is ScanStatus.TURN_CAP


async def test_a_changed_agent_is_stale() -> None:
    recording = record((await live_run()).messages)
    other = recording.model_copy(
        update={"meta": recording.meta.model_copy(update={"agent_hash": "0" * 64})}
    )

    with pytest.raises(RecordingStale, match="different prompts or tool definitions"):
        await run_scan(ROOT, SETTINGS, query=replay_query(other, "loans/x.json"))


async def test_a_changed_tool_output_is_stale() -> None:
    recording = record((await live_run()).messages)
    events = list(recording.events)
    index = next(i for i, e in enumerate(events) if isinstance(e, ToolResultEvent))
    edited = events[index]
    assert isinstance(edited, ToolResultEvent)
    events[index] = edited.model_copy(update={"text": edited.text + "\nextra.py"})
    stale = recording.model_copy(update={"events": tuple(events)})

    with pytest.raises(RecordingStale, match=r"list_files\(\{\}\) now gives a different result"):
        await run_scan(ROOT, SETTINGS, query=replay_query(stale, "loans/x.json"))


async def test_a_result_without_its_call_is_stale() -> None:
    recording = record((await live_run()).messages)
    events = [e for e in recording.events if not isinstance(e, ToolUseEvent)]
    broken = recording.model_copy(update={"events": tuple(events)})

    with pytest.raises(RecordingStale):
        await run_scan(ROOT, SETTINGS, query=replay_query(broken))


async def test_the_agent_hash_covers_the_prompts_and_tools(monkeypatch: pytest.MonkeyPatch) -> None:
    before = agent_hash(ROOT, checker_feedback=False)
    monkeypatch.setattr("auditor.evals.recordings.SYSTEM_PROMPT", "Something else.")

    assert agent_hash(ROOT, checker_feedback=False) != before


# Finding them ----------------------------------------------------------------------------------


async def test_recordings_for_filters_by_model_and_effort(tmp_path: Path) -> None:
    recording = record((await live_run()).messages)
    first = save(recording, tmp_path / "loans")
    second = save(recording, tmp_path / "loans")
    meta = recording.meta.model_copy(update={"model": "claude-other"})
    save(recording.model_copy(update={"meta": meta}), tmp_path / "loans")

    assert recordings_for("loans", "claude-test-1", "medium", tmp_path, checker_feedback=False) == [
        first,
        second,
    ]
    assert recordings_for("loans", "claude-test-1", "high", tmp_path, checker_feedback=False) == []
    assert (
        recordings_for("nothing", "claude-test-1", "medium", tmp_path, checker_feedback=False) == []
    )


def test_an_invalid_recording_is_an_error(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text('{"meta": {}}', encoding="utf-8")

    with pytest.raises(RecordingError, match="isn't a valid recording"):
        load(bad)
    with pytest.raises(RecordingError, match="can't read"):
        load(tmp_path / "missing.json")


# Checker feedback (spec 008) -------------------------------------------------------------------

FEEDBACK = replace(SETTINGS, checker_feedback=True)
MISQUOTED = loans_finding(1, evidence="not in the file")
FEEDBACK_CALLS = [
    Call("report_findings", {"findings": [GOOD, MISQUOTED]}),
    Call("report_findings", {"findings": [GOOD]}),
]
DEFAULT_AGENT_HASH = "f9c035b2db0d2b1d4ba3847ed1b98a9af2e80a0ad60e0653caf5a6da463a99e8"


async def feedback_run() -> ScanRun:
    return await run_scan(ROOT, FEEDBACK, query=FakeQuery(FEEDBACK_CALLS, result_message(turns=3)))


def test_without_feedback_the_agent_hash_is_unchanged() -> None:
    """Pinned: the hash every recording before spec 008 was made with."""
    assert agent_hash(ROOT, checker_feedback=False) == DEFAULT_AGENT_HASH
    assert agent_hash(ROOT, checker_feedback=True) != DEFAULT_AGENT_HASH


async def test_a_feedback_run_records_what_was_fed_back() -> None:
    result = (await feedback_run()).result

    assert (result.checker_feedback, result.feedback_given, result.dropped_before_feedback) == (
        True,
        True,
        1,
    )
    assert len(result.check.kept) == 1  # the second report counts
    assert result.check.dropped == ()


async def test_a_feedback_recording_says_so_and_replays_through_the_checker(
    tmp_path: Path,
) -> None:
    live = await feedback_run()
    recording = from_messages(live.messages, sample="loans", root=ROOT, settings=FEEDBACK)

    assert recording.meta.checker_feedback is True
    assert recording.meta.agent_hash == agent_hash(ROOT, checker_feedback=True)
    assert save(recording, tmp_path).name.startswith("claude-test-1-fb-")

    replayed = await run_scan(ROOT, FEEDBACK, query=replay_query(recording))
    assert replayed.result.check == live.result.check
    assert replayed.result.dropped_before_feedback == 1


async def test_a_feedback_recording_is_stale_without_feedback() -> None:
    recording = from_messages(
        (await feedback_run()).messages, sample="loans", root=ROOT, settings=FEEDBACK
    )

    with pytest.raises(RecordingStale, match="different prompts or tool definitions"):
        await run_scan(ROOT, SETTINGS, query=replay_query(recording))


async def test_recordings_for_filters_by_feedback(tmp_path: Path) -> None:
    plain = save(record((await live_run()).messages), tmp_path / "loans")
    fed = save(
        from_messages(
            (await feedback_run()).messages, sample="loans", root=ROOT, settings=FEEDBACK
        ),
        tmp_path / "loans",
    )

    assert recordings_for("loans", "claude-test-1", "medium", tmp_path, checker_feedback=False) == [
        plain
    ]
    assert recordings_for("loans", "claude-test-1", "medium", tmp_path, checker_feedback=True) == [
        fed
    ]


def test_recordings_from_before_spec_008_load_without_feedback() -> None:
    folder = Path(__file__).parent / "recordings" / "loans"
    committed = [p for p in sorted(folder.glob("*.json")) if "-fb-" not in p.name]
    assert committed
    assert all(load(path).meta.checker_feedback is False for path in committed)
