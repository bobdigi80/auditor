"""What a finding is, and what the checker says about each one (ADR-005).

`Finding.model_json_schema()` becomes the input schema of the model's `report_findings` tool
(spec 005), so the field descriptions are written for the model. Changing this schema needs an
approved spec; tests/snapshots/finding.schema.json makes any change visible.
"""

from collections.abc import Iterable
from enum import StrEnum
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from auditor.tools.files import split_lines

MAX_TEXT_CHARS = 2_000
MAX_EVIDENCE_LINES = 20


class Category(StrEnum):
    BUG = "bug"
    SECURITY = "security"
    ERROR_HANDLING = "error_handling"
    RESOURCE_LEAK = "resource_leak"
    DEAD_CODE = "dead_code"
    TEST_GAP = "test_gap"


class Severity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


def _one_line(value: str) -> str:
    if "\n" in value or "\r" in value:
        raise ValueError("must be a single line")
    return value


def _at_most_evidence_lines(value: str) -> str:
    if len(split_lines(value)) > MAX_EVIDENCE_LINES:
        raise ValueError(f"must be at most {MAX_EVIDENCE_LINES} lines")
    return value


Text = Annotated[str, Field(min_length=1, max_length=MAX_TEXT_CHARS)]


class Finding(BaseModel):
    """One problem in the code, as the model reports it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    file: Annotated[
        str,
        Field(
            min_length=1,
            max_length=500,
            description="Repo-relative path of the file, e.g. src/app/db.py.",
        ),
    ]
    line: Annotated[
        int,
        Field(strict=True, ge=1, description="1-based line number where the evidence starts."),
    ]
    category: Annotated[Category, Field(description="The kind of problem.")]
    severity: Annotated[Severity, Field(description="How much it matters.")]
    title: Annotated[
        str,
        Field(min_length=1, max_length=120, description="One-line summary."),
        AfterValidator(_one_line),
    ]
    evidence: Annotated[
        Text,
        Field(
            description=(
                "The code this finding is about, copied exactly from the file: whole lines, "
                f"at most {MAX_EVIDENCE_LINES}, without line numbers."
            )
        ),
        AfterValidator(_at_most_evidence_lines),
    ]
    explanation: Annotated[Text, Field(description="Why this is a problem.")]
    suggested_fix: Annotated[Text, Field(description="How to fix it.")]


class DropReason(StrEnum):
    INVALID = "invalid"
    FILE_REJECTED = "file_rejected"
    LINE_OUT_OF_RANGE = "line_out_of_range"
    EVIDENCE_TOO_SHORT = "evidence_too_short"
    EVIDENCE_NOT_FOUND = "evidence_not_found"
    DUPLICATE = "duplicate"


class VerifiedFinding(BaseModel):
    """A finding whose evidence the checker found in the code."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    finding: Finding
    file: str
    """Normalised repo-relative POSIX path."""
    matched_line: int
    """Where the quote actually starts, which may differ from finding.line by the window."""


class DroppedFinding(BaseModel):
    """A finding the checker refused, and why."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    index: int
    """Position in the model's output."""
    reason: DropReason
    detail: str
    """Written for the model to read. Never contains an absolute path."""
    finding: Finding | None = None
    """None when the finding failed validation."""


class CheckResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kept: tuple[VerifiedFinding, ...] = ()
    dropped: tuple[DroppedFinding, ...] = ()


class ScanStatus(StrEnum):
    """How a scan ended (spec 005)."""

    COMPLETED = "completed"
    NO_REPORT = "no_report"
    TURN_CAP = "turn_cap"
    BUDGET_CAP = "budget_cap"
    REFUSED = "refused"
    ERROR = "error"


class TokenUsage(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0


class ScanResult(BaseModel):
    """One `auditor scan`: what the checker kept and dropped, and what the run used (O1, P4)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    check: CheckResult
    status: ScanStatus
    status_detail: str = ""
    model: str
    effort: str
    turns: int
    duration_s: float
    usage: TokenUsage
    estimated_cost_usd: float | None
    """The SDK's client-side estimate. On a Claude subscription it is not a charge."""
    tool_calls: dict[str, int]
    """Calls per tool, by short name (list_files, read_file, grep, report_findings)."""
    tool_errors: int
    """Tool results returned with is_error, including inputs the SDK rejected."""
    report_rejections: int
    """report_findings calls the SDK rejected because the input failed the schema."""
    started_at: str
    """UTC, ISO 8601."""
    checker_feedback: bool = False
    """Whether the run used checker feedback (spec 008). The False default is for result.json
    files written before 008, not new runs (ScanSettings defaults to on, spec 013)."""
    feedback_given: bool = False
    """Whether the first report got the checker's feedback."""
    dropped_before_feedback: int = 0
    """How many findings the checker dropped from that first report."""


_SEVERITY_RANK = {Severity.HIGH: 0, Severity.MEDIUM: 1, Severity.LOW: 2}


def by_severity(kept: Iterable[VerifiedFinding]) -> list[VerifiedFinding]:
    """Kept findings in the order people read them: highest severity first, then by file and
    line (specs 021, 022)."""
    return sorted(kept, key=lambda k: (_SEVERITY_RANK[k.finding.severity], k.file, k.matched_line))


CONTEXT_LINES = 3
"""Lines of code shown before the matched line and after the quote's last line, in
`report.html` and in `report.sarif`'s context regions (specs 022, 026)."""


def quote_lines(evidence: str) -> list[str]:
    """The lines a quote spans, with blank lines at either end trimmed (specs 022, 024): its
    first line is the matched line, so the quote ends at matched_line + len(...) - 1."""
    lines = split_lines(evidence)
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return lines or [evidence]
