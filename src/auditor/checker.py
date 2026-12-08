"""The model writes, a dumb check reads: keep a finding only if its quote is really there.

Plain, deterministic code (ADR-005). A finding is kept when its evidence, after normalising
whitespace, starts within WINDOW lines of the line it cites.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from pydantic import ValidationError

from auditor.findings import CheckResult, DroppedFinding, DropReason, Finding, VerifiedFinding
from auditor.tools import RepoRoot, ToolError, load_text_lines
from auditor.tools.files import split_lines

WINDOW = 3
MIN_EVIDENCE_CHARS = 6
_MAX_REPORTED_ERRORS = 5
_WHITESPACE = re.compile(r"\s+")


def normalise(line: str) -> str:
    """Strip a line and collapse runs of whitespace, so re-indented quotes still match."""
    return _WHITESPACE.sub(" ", line).strip()


def parse_findings(
    raw: Sequence[object],
) -> tuple[list[tuple[int, Finding]], list[DroppedFinding]]:
    """Validate each item separately. Invalid ones are dropped, never repaired."""
    valid: list[tuple[int, Finding]] = []
    dropped: list[DroppedFinding] = []
    for index, item in enumerate(raw):
        try:
            valid.append((index, Finding.model_validate(item)))
        except ValidationError as err:
            dropped.append(
                DroppedFinding(index=index, reason=DropReason.INVALID, detail=_summarise(err))
            )
    return valid, dropped


def verify(root: RepoRoot, findings: Sequence[Finding]) -> CheckResult:
    """Check each finding's evidence against the code under `root`."""
    kept, dropped = _verify(root, enumerate(findings))
    return CheckResult(kept=tuple(kept), dropped=tuple(dropped))


def check(root: RepoRoot, raw: Sequence[object]) -> CheckResult:
    """Validate the model's raw output, then verify what's valid. Both lists keep input order."""
    valid, invalid = parse_findings(raw)
    kept, unverified = _verify(root, valid)
    dropped = sorted([*invalid, *unverified], key=lambda d: d.index)
    return CheckResult(kept=tuple(kept), dropped=tuple(dropped))


@dataclass(frozen=True)
class _Located:
    file: str
    line: int


@dataclass(frozen=True)
class _Refused:
    reason: DropReason
    detail: str


@dataclass(frozen=True)
class _NormalisedFile:
    path: str
    lines: tuple[str, ...]


def _verify(
    root: RepoRoot, findings: Iterable[tuple[int, Finding]]
) -> tuple[list[VerifiedFinding], list[DroppedFinding]]:
    files: dict[str, _NormalisedFile | ToolError] = {}
    seen: set[tuple[str, int, str]] = set()
    kept: list[VerifiedFinding] = []
    dropped: list[DroppedFinding] = []

    for index, finding in findings:
        outcome = _locate(root, finding, files)
        if isinstance(outcome, _Located):
            key = (outcome.file, outcome.line, finding.category.value)
            if key in seen:
                outcome = _Refused(
                    DropReason.DUPLICATE,
                    f"Same file, line and category as an earlier finding "
                    f"({outcome.file}:{outcome.line}).",
                )
            else:
                seen.add(key)
                kept.append(
                    VerifiedFinding(finding=finding, file=outcome.file, matched_line=outcome.line)
                )
                continue
        dropped.append(
            DroppedFinding(
                index=index, reason=outcome.reason, detail=outcome.detail, finding=finding
            )
        )
    return kept, dropped


def _locate(
    root: RepoRoot, finding: Finding, files: dict[str, _NormalisedFile | ToolError]
) -> _Located | _Refused:
    loaded = files.get(finding.file)
    if loaded is None:
        try:
            text = load_text_lines(root, finding.file)
            loaded = _NormalisedFile(text.path, tuple(normalise(line) for line in text.lines))
        except ToolError as err:
            loaded = err
        files[finding.file] = loaded
    if isinstance(loaded, ToolError):
        return _Refused(DropReason.FILE_REJECTED, str(loaded))

    code = loaded.lines
    if finding.line > len(code):
        return _Refused(
            DropReason.LINE_OUT_OF_RANGE,
            f"Line {finding.line} is past the end of '{loaded.path}' ({len(code)} lines).",
        )

    evidence = _normalised_evidence(finding.evidence)
    if sum(not char.isspace() for char in "".join(evidence)) < MIN_EVIDENCE_CHARS:
        return _Refused(
            DropReason.EVIDENCE_TOO_SHORT,
            f"The evidence is too short to verify. Quote at least {MIN_EVIDENCE_CHARS} "
            "non-space characters; the whole line is best.",
        )

    near = range(max(1, finding.line - WINDOW), finding.line + WINDOW + 1)
    for start in sorted(near, key=lambda s: (abs(s - finding.line), s)):
        if _quote_starts_at(code, evidence, start):
            return _Located(loaded.path, start)

    elsewhere = next(
        (s for s in range(1, len(code) + 1) if _quote_starts_at(code, evidence, s)), None
    )
    where = f" It appears at line {elsewhere}." if elsewhere else ""
    return _Refused(
        DropReason.EVIDENCE_NOT_FOUND,
        f"The evidence isn't within {WINDOW} lines of line {finding.line} "
        f"in '{loaded.path}'.{where}",
    )


def evidence_line_count(evidence: str) -> int:
    """How many code lines a quote covers, counted as the checker matches it (blank edges
    ignored). The eval uses it to find a kept finding's span (spec 006)."""
    return max(1, len(_normalised_evidence(evidence)))


def _normalised_evidence(evidence: str) -> list[str]:
    lines = [normalise(line) for line in split_lines(evidence)]
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    return lines


def _quote_starts_at(code: tuple[str, ...], evidence: list[str], start: int) -> bool:
    """True if the evidence's n lines sit inside code lines start..start+n-1.

    Joined with newlines, so the first evidence line may be the end of a code line and the
    last may be the start of one, but every line in between must match whole.
    """
    end = start + len(evidence) - 1
    if start < 1 or end > len(code):
        return False
    return "\n".join(evidence) in "\n".join(code[start - 1 : end])


def _summarise(err: ValidationError) -> str:
    errors = err.errors()
    parts = [
        f"{'.'.join(str(part) for part in e['loc']) or 'finding'}: {e['msg']}"
        for e in errors[:_MAX_REPORTED_ERRORS]
    ]
    more = len(errors) - _MAX_REPORTED_ERRORS
    if more > 0:
        parts.append(f"and {more} more")
    return "Invalid finding: " + "; ".join(parts) + "."
