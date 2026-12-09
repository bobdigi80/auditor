"""The agent's tools: formats pinned, errors safe, the answer key out of reach (spec 005)."""

import json
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, cast

import jsonschema  # pyright: ignore[reportMissingTypeStubs]
import pytest

from auditor.agent.tools import (
    TOOL_NAMES,
    AuditTools,
    ToolOutput,
    qualified,
    report_findings_schema,
    short_name,
)
from auditor.findings import Finding
from auditor.tools import RepoRoot

from ..conftest import LONG_FILE_LINES, finding_data
from .fakes import LOANS

pytestmark = pytest.mark.anyio

SNAPSHOT = Path(__file__).parents[1] / "snapshots" / "finding.schema.json"

validate = cast(Callable[[object, Mapping[str, Any]], None], jsonschema.validate)
ValidationError = cast(type[Exception], jsonschema.ValidationError)


def text_of(output: ToolOutput) -> str:
    [part] = output["content"]
    assert part["type"] == "text"
    return part["text"]


async def call(root: RepoRoot, name: str, **args: Any) -> ToolOutput:
    return await AuditTools(root, checker_feedback=False).handlers[name](args)


# Formats (Q2: line numbers in a gutter) -------------------------------------------------------


async def test_read_file_shows_line_numbers_in_a_gutter(repo: RepoRoot) -> None:
    output = await call(repo, "read_file", path="src/app/main.py")

    assert "is_error" not in output
    assert text_of(output) == (
        "src/app/main.py, lines 1-5 of 5\n"
        "1 | import os\n"
        "2 | \n"
        "3 | \n"
        "4 | def main():\n"
        "5 |     print('hello')"
    )


async def test_read_file_right_aligns_the_gutter(repo: RepoRoot) -> None:
    output = await call(repo, "read_file", path="long.py", start=9, end=11)

    assert text_of(output) == (
        f"long.py, lines 9-11 of {LONG_FILE_LINES}\n 9 | line 9\n10 | line 10\n11 | line 11"
    )


async def test_read_file_says_where_a_long_read_was_cut(repo: RepoRoot) -> None:
    lines = text_of(await call(repo, "read_file", path="long.py")).splitlines()

    assert lines[0] == f"long.py, lines 1-400 of {LONG_FILE_LINES}"
    assert lines[-2] == "400 | line 400"
    assert lines[-1] == "(cut at 400 lines; read from line 401 to see more)"


async def test_read_file_on_an_empty_file(repo: RepoRoot) -> None:
    assert text_of(await call(repo, "read_file", path="empty.txt")) == "empty.txt is empty."


async def test_list_files_prints_one_path_per_line(repo: RepoRoot) -> None:
    output = await call(repo, "list_files", path="src")

    assert text_of(output) == "src/Program.cs\nsrc/app/main.py\nsrc/app/util.py"


async def test_list_files_with_nothing_found(repo: RepoRoot) -> None:
    output = await call(repo, "list_files", pattern="*.rs")

    assert text_of(output) == "No files found."


async def test_grep_prints_path_line_and_text(repo: RepoRoot) -> None:
    lines = text_of(await call(repo, "grep", text="TODO")).splitlines()

    assert lines[:2] == [
        "src/Program.cs:2:     // TODO: tidy",
        "src/app/util.py:2:     return a + b  # TODO check types",
    ]
    assert lines[2].startswith("(2 matches in ")


# Errors ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "args"),
    [
        ("read_file", {"path": "../outside.txt"}),
        ("read_file", {"path": "nope.py"}),
        ("list_files", {"path": ".."}),
        ("grep", {"text": "secret", "path": ".."}),
    ],
)
async def test_tool_errors_come_back_as_errors_without_an_absolute_path(
    repo: RepoRoot, tmp_path: Path, name: str, args: dict[str, Any]
) -> None:
    output = await AuditTools(repo, checker_feedback=False).handlers[name](args)

    assert output["is_error"] is True
    message = text_of(output)
    assert message
    assert str(tmp_path) not in message
    assert tmp_path.as_posix() not in message
    assert "secret outside" not in message


@pytest.mark.parametrize(
    ("name", "args"),
    [
        ("read_file", {"path": "../answer_key.toml"}),
        ("list_files", {"path": ".."}),
        ("grep", {"text": "anchor", "path": ".."}),
    ],
)
async def test_the_loans_answer_key_is_out_of_reach(name: str, args: dict[str, Any]) -> None:
    output = await call(RepoRoot(LOANS.repo), name, **args)

    assert output["is_error"] is True
    assert "anchor =" not in text_of(output)


async def test_grep_across_the_loans_repo_never_finds_the_key() -> None:
    output = await call(RepoRoot(LOANS.repo), "grep", text="anchor =")

    assert text_of(output).startswith("(0 matches")


# report_findings ------------------------------------------------------------------------------


async def test_report_findings_stores_the_raw_list_and_counts_calls(repo: RepoRoot) -> None:
    tools = AuditTools(repo, checker_feedback=False)
    first = [finding_data()]
    second = [finding_data(line=1), {"not": "a finding"}]

    assert tools.reported is None
    reply = await tools.handlers["report_findings"]({"findings": first})
    assert text_of(reply) == "Recorded 1 findings. You're done; stop now."
    await tools.handlers["report_findings"]({"findings": second})

    assert tools.reported == second  # the last call wins, unvalidated: the checker decides
    assert tools.report_calls == 2


async def test_an_empty_report_is_still_a_report(repo: RepoRoot) -> None:
    tools = AuditTools(repo, checker_feedback=False)
    await tools.handlers["report_findings"]({"findings": []})

    assert tools.reported == []
    assert tools.report_calls == 1


# Checker feedback (spec 008) -------------------------------------------------------------------

KEPT = finding_data(file="src/app/main.py", line=5, evidence="print('hello')", title="Prints")
MISQUOTED = finding_data(file="src/app/main.py", line=4, evidence="print('goodbye')", title="Bye")
DONE = "You're done; stop now."


async def test_without_feedback_drops_are_not_mentioned(repo: RepoRoot) -> None:
    tools = AuditTools(repo, checker_feedback=False)

    reply = await tools.handlers["report_findings"]({"findings": [KEPT, MISQUOTED]})

    assert text_of(reply) == f"Recorded 2 findings. {DONE}"
    assert (tools.feedback_given, tools.dropped_before_feedback) == (False, 0)


async def test_feedback_when_everything_is_kept_is_the_plain_reply(repo: RepoRoot) -> None:
    tools = AuditTools(repo, checker_feedback=True)

    reply = await tools.handlers["report_findings"]({"findings": [KEPT]})

    assert text_of(reply) == f"Recorded 1 findings. {DONE}"
    assert tools.feedback_given is False


async def test_feedback_lists_each_drop_and_invites_one_resubmission(repo: RepoRoot) -> None:
    tools = AuditTools(repo, checker_feedback=True)

    reply = text_of(await tools.handlers["report_findings"]({"findings": [KEPT, MISQUOTED]}))

    lines = reply.splitlines()
    assert lines[0] == "The checker couldn't verify 1 of your 2 findings:"
    assert lines[1].startswith('- #1 "Bye": evidence_not_found. ')
    assert lines[-1] == (
        "Kept 1 of 2. You may call report_findings once more with the complete, corrected "
        "list; the last call counts."
    )
    assert DONE not in reply
    assert (tools.feedback_given, tools.dropped_before_feedback) == (True, 1)
    assert tools.reported == [KEPT, MISQUOTED]


async def test_feedback_names_an_invalid_finding_by_position(repo: RepoRoot) -> None:
    tools = AuditTools(repo, checker_feedback=True)

    reply = text_of(await tools.handlers["report_findings"]({"findings": [{"file": "x"}]}))

    assert reply.splitlines()[1].startswith("- #0 (invalid finding): invalid. ")


async def test_the_second_report_is_accepted_plainly_even_with_drops(repo: RepoRoot) -> None:
    tools = AuditTools(repo, checker_feedback=True)
    await tools.handlers["report_findings"]({"findings": [KEPT, MISQUOTED]})

    reply = await tools.handlers["report_findings"]({"findings": [MISQUOTED]})

    assert text_of(reply) == f"Recorded 1 findings. {DONE}"
    assert tools.reported == [MISQUOTED]
    assert (tools.report_calls, tools.dropped_before_feedback) == (2, 1)


async def test_feedback_only_follows_the_first_report(repo: RepoRoot) -> None:
    tools = AuditTools(repo, checker_feedback=True)
    await tools.handlers["report_findings"]({"findings": [KEPT]})

    reply = await tools.handlers["report_findings"]({"findings": [MISQUOTED]})

    assert text_of(reply) == f"Recorded 1 findings. {DONE}"
    assert tools.feedback_given is False


def test_feedback_mode_says_so_in_the_report_description(repo: RepoRoot) -> None:
    def description(tools: AuditTools) -> str:
        return next(t.description for t in tools.definitions() if t.name == "report_findings")

    plain = description(AuditTools(repo, checker_feedback=False))
    with_feedback = description(AuditTools(repo, checker_feedback=True))

    assert plain == "Hand in your findings. Call once, when you have finished."
    assert with_feedback.startswith(plain + " ")
    assert "checker" in with_feedback


# The report schema (Q3) -----------------------------------------------------------------------


def test_report_schema_wraps_the_snapshotted_finding_schema() -> None:
    snapshot = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    schema = report_findings_schema()

    item = dict(schema["properties"]["findings"]["items"])
    assert schema["$defs"] == snapshot.pop("$defs")
    assert item == snapshot
    assert Finding.model_json_schema()["properties"] == item["properties"]
    assert schema["required"] == ["findings"]


def test_a_good_report_passes_the_schema() -> None:
    validate({"findings": [finding_data(), finding_data(severity="low")]}, report_findings_schema())
    validate({"findings": []}, report_findings_schema())


@pytest.mark.parametrize(
    "report",
    [
        {},
        {"findings": "none"},
        {"findings": [{k: v for k, v in finding_data().items() if k != "evidence"}]},
        {"findings": [finding_data(severity="urgent")]},
        {"findings": [finding_data(line="20")]},
        {"findings": [finding_data(extra="field")]},
        {"findings": [], "notes": "extra"},
    ],
)
def test_a_bad_report_fails_the_schema(report: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        validate(report, report_findings_schema())


# Definitions and names ------------------------------------------------------------------------


def test_the_server_offers_exactly_the_four_tools(repo: RepoRoot) -> None:
    tools = AuditTools(repo, checker_feedback=False)

    assert [t.name for t in tools.definitions()] == list(TOOL_NAMES)
    assert tools.server()["name"] == "auditor"


def test_qualified_and_short_names() -> None:
    assert qualified("read_file") == "mcp__auditor__read_file"
    assert short_name("mcp__auditor__read_file") == "read_file"
    assert short_name("Bash") == "Bash"
