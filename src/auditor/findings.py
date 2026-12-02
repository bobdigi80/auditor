"""What a finding is, and what the checker says about each one (ADR-005).

`Finding.model_json_schema()` becomes the input schema of the model's `report_findings` tool
(spec 005), so the field descriptions are written for the model. Changing this schema needs an
approved spec; tests/snapshots/finding.schema.json makes any change visible.
"""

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
