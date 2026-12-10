"""The agent's tools: the read-only repo tools (ADR-004) and report_findings, as SDK tools.

Each handler wraps a function from `auditor.tools`, bound to one RepoRoot, and returns plain
text for the model. A ToolError comes back as an error result whose message never contains an
absolute path. The SDK checks every call's arguments against the tool's input schema before
the handler runs; calls that fail it never reach these handlers.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from claude_agent_sdk import SdkMcpTool, create_sdk_mcp_server
from claude_agent_sdk.types import McpSdkServerConfig

from auditor.checker import check
from auditor.findings import CheckResult, Finding
from auditor.tools import FileExcerpt, FileList, GrepResult, RepoRoot, ToolError
from auditor.tools import grep as grep_tool
from auditor.tools import list_files as list_files_tool
from auditor.tools import read_file as read_file_tool
from auditor.tools.files import MAX_LINES, walk_stopped_note

SERVER_NAME = "auditor"
TOOL_NAMES = ("list_files", "read_file", "grep", "report_findings")
GUTTER = " | "

ToolOutput = dict[str, Any]
Handler = Callable[[dict[str, Any]], Awaitable[ToolOutput]]


def qualified(name: str) -> str:
    """The name Claude Code gives one of our tools, e.g. mcp__auditor__read_file."""
    return f"mcp__{SERVER_NAME}__{name}"


def short_name(name: str) -> str:
    """read_file from mcp__auditor__read_file; other names unchanged."""
    prefix = qualified("")
    return name.removeprefix(prefix)


# Output formats, pinned by tests -------------------------------------------------------------


def format_excerpt(excerpt: FileExcerpt) -> str:
    if excerpt.total_lines == 0:
        return f"{excerpt.path} is empty."
    width = len(str(excerpt.end))
    lines = [f"{excerpt.path}, lines {excerpt.start}-{excerpt.end} of {excerpt.total_lines}"]
    lines += [
        f"{number:>{width}}{GUTTER}{text}"
        for number, text in enumerate(excerpt.lines, start=excerpt.start)
    ]
    if excerpt.truncated:
        lines.append(f"(cut at {MAX_LINES} lines; read from line {excerpt.end + 1} to see more)")
    return "\n".join(lines)


def format_file_list(found: FileList) -> str:
    if not found.paths:
        return "No files found." + (f" ({walk_stopped_note()})" if found.walk_stopped else "")
    lines = list(found.paths)
    if found.truncated:
        lines.append(f"(showing {len(found.paths)} of {found.total})")
    if found.walk_stopped:
        lines.append(f"({walk_stopped_note()})")
    return "\n".join(lines)


def format_grep(result: GrepResult) -> str:
    lines = [f"{match.path}:{match.line}: {match.text}" for match in result.matches]
    summary = f"{len(result.matches)} matches in {result.files_searched} files searched"
    if result.files_skipped:
        summary += f", {result.files_skipped} skipped"
    if result.truncated:
        summary += ", list cut short"
    if result.walk_stopped:
        summary += f", {walk_stopped_note()}"
    lines.append(f"({summary})")
    return "\n".join(lines)


# Input schemas, written by hand ---------------------------------------------------------------

_PATH = {"type": "string", "description": "Repo-relative path, e.g. src/app.py."}
_PATTERN = {"type": "string", "description": "Optional glob on the file path, e.g. *.py."}

LIST_FILES_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "path": {**_PATH, "description": "Folder to list. Defaults to the repository root."},
        "pattern": _PATTERN,
    },
    "additionalProperties": False,
}

READ_FILE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "path": _PATH,
        "start": {"type": "integer", "minimum": 1, "description": "First line. Default 1."},
        "end": {"type": "integer", "minimum": 1, "description": "Last line. Default: the end."},
    },
    "required": ["path"],
    "additionalProperties": False,
}

GREP_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "text": {"type": "string", "description": "Literal text to find (not a regex)."},
        "path": {**_PATH, "description": "Folder or file to search. Defaults to the root."},
        "pattern": _PATTERN,
        "ignore_case": {"type": "boolean", "description": "Default false."},
    },
    "required": ["text"],
    "additionalProperties": False,
}


def report_findings_schema() -> dict[str, Any]:
    """`{"findings": [Finding, ...]}`, built from the snapshotted Finding schema (spec 003)."""
    finding = Finding.model_json_schema()
    defs = finding.pop("$defs", {})
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "findings": {
                "type": "array",
                "items": finding,
                "description": "Every finding, or an empty list if you found none.",
            }
        },
        "required": ["findings"],
        "additionalProperties": False,
    }
    if defs:
        schema["$defs"] = defs
    return schema


# The tools ------------------------------------------------------------------------------------


@dataclass
class AuditTools:
    """The four tools for one scan, bound to one repository, and what the model reported."""

    root: RepoRoot
    checker_feedback: bool = field(kw_only=True)
    """Spec 008: reply to the first report with what the checker would drop, once. Required
    (spec 013), so every caller states its mode; the default lives in ScanSettings."""
    reported: list[object] | None = None
    """The raw `findings` list from the last report_findings call; None if never called."""
    report_calls: int = 0
    feedback_given: bool = False
    """Whether the first report got a feedback reply (only in checker_feedback mode)."""
    dropped_before_feedback: int = 0
    """How many findings the checker dropped from the report that got feedback."""
    handlers: dict[str, Handler] = field(init=False)

    def __post_init__(self) -> None:
        self.handlers = {
            "list_files": self._list_files,
            "read_file": self._read_file,
            "grep": self._grep,
            "report_findings": self._report_findings,
        }

    def definitions(self) -> list[SdkMcpTool[Any]]:
        described = {
            "list_files": ("List the text files in a folder of the repository.", LIST_FILES_SCHEMA),
            "read_file": (
                f"Read lines of a file, at most {MAX_LINES} at a time. Each line is shown as "
                "`NN | code`; the `NN | ` part is the line number, not code.",
                READ_FILE_SCHEMA,
            ),
            "grep": ("Find lines containing some literal text.", GREP_SCHEMA),
            "report_findings": (
                REPORT_DESCRIPTION + (FEEDBACK_DESCRIPTION if self.checker_feedback else ""),
                report_findings_schema(),
            ),
        }
        return [
            SdkMcpTool(
                name=name,
                description=described[name][0],
                input_schema=described[name][1],
                handler=self.handlers[name],
            )
            for name in TOOL_NAMES
        ]

    def server(self) -> McpSdkServerConfig:
        return create_sdk_mcp_server(name=SERVER_NAME, tools=self.definitions())

    async def _list_files(self, args: dict[str, Any]) -> ToolOutput:
        return _run(
            lambda: format_file_list(
                list_files_tool(self.root, args.get("path", "."), args.get("pattern"))
            )
        )

    async def _read_file(self, args: dict[str, Any]) -> ToolOutput:
        return _run(
            lambda: format_excerpt(
                read_file_tool(self.root, args["path"], args.get("start", 1), args.get("end"))
            )
        )

    async def _grep(self, args: dict[str, Any]) -> ToolOutput:
        return _run(
            lambda: format_grep(
                grep_tool(
                    self.root,
                    args["text"],
                    args.get("path", "."),
                    args.get("pattern"),
                    bool(args.get("ignore_case", False)),
                )
            )
        )

    async def _report_findings(self, args: dict[str, Any]) -> ToolOutput:
        raw: object = args.get("findings", [])
        self.reported = list(raw) if isinstance(raw, list) else [raw]  # pyright: ignore[reportUnknownArgumentType]
        self.report_calls += 1
        if self.checker_feedback and self.report_calls == 1:
            result = check(self.root, self.reported)
            if result.dropped:
                self.feedback_given = True
                self.dropped_before_feedback = len(result.dropped)
                return _text(feedback_reply(result, len(self.reported)))
        return _text(f"Recorded {len(self.reported)} findings. You're done; stop now.")


REPORT_DESCRIPTION = "Hand in your findings. Call once, when you have finished."
FEEDBACK_DESCRIPTION = (
    " A checker then looks for each evidence quote in its file, near the cited line, and tells"
    " you about any it can't find, so you can correct them once."
)


def feedback_reply(result: CheckResult, reported: int) -> str:
    """What the checker would drop, one line each, and an invitation to resubmit (spec 008)."""
    lines = [f"The checker couldn't verify {len(result.dropped)} of your {reported} findings:"]
    for dropped in result.dropped:
        name = f'"{dropped.finding.title}"' if dropped.finding else "(invalid finding)"
        lines.append(f"- #{dropped.index} {name}: {dropped.reason}. {dropped.detail}")
    lines.append(
        f"Kept {len(result.kept)} of {reported}. You may call report_findings once more with the "
        "complete, corrected list; the last call counts."
    )
    return "\n".join(lines)


def _text(text: str, *, is_error: bool = False) -> ToolOutput:
    output: ToolOutput = {"content": [{"type": "text", "text": text}]}
    if is_error:
        output["is_error"] = True
    return output


def _run(produce: Callable[[], str]) -> ToolOutput:
    try:
        return _text(produce())
    except ToolError as err:
        return _text(str(err), is_error=True)
