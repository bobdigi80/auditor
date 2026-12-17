"""report.sarif: a scan's kept findings in SARIF 2.1.0 (spec 024).

SARIF is the OASIS standard for static-analysis results, read by VS Code's SARIF Viewer and
GitHub code scanning. Only findings the checker kept become results (ADR-005). Model text goes
through `clean_text`, and paths stay repo-relative: `SRCROOT` is never given a value, so the
file holds no absolute path and can be shared as it is (Q2).

Spec 026 adds a context region per result (the code around the quote, read through the same
checked read as the checker, and made safe like model text, since file content is untrusted
too) and a help link per rule (the README's section for the category).
"""

import json
from typing import Any
from urllib.parse import quote

from auditor import __version__
from auditor.findings import (
    CONTEXT_LINES,
    Category,
    ScanResult,
    ScanStatus,
    Severity,
    VerifiedFinding,
    by_severity,
    quote_lines,
)
from auditor.markdown import clean_text
from auditor.tools import RepoRoot, ToolError
from auditor.tools.files import load_text_lines

SARIF_VERSION = "2.1.0"
SCHEMA_URI = (
    "https://docs.oasis-open.org/sarif/sarif/v2.1.0/errata01/os/schemas/sarif-schema-2.1.0.json"
)
INFORMATION_URI = "https://github.com/bobdigi80/auditor"
SRCROOT = "SRCROOT"

RULES: dict[Category, tuple[str, str]] = {
    Category.BUG: (
        "Bug",
        "Code that does the wrong thing: a logic error, a wrong condition or calculation, or a "
        "broken contract with its callers.",
    ),
    Category.SECURITY: (
        "Security weakness",
        "Code an attacker could exploit, such as injection, weak hashing, secrets in code or "
        "missing checks on untrusted input.",
    ),
    Category.ERROR_HANDLING: (
        "Error handling",
        "Errors that are swallowed, reported as success, caught too broadly, or not handled "
        "where they can happen.",
    ),
    Category.RESOURCE_LEAK: (
        "Resource leak",
        "A file, connection or other resource that isn't released on every path, including "
        "when an error is raised.",
    ),
    Category.DEAD_CODE: (
        "Dead code",
        "Code that can never run or whose result is never used.",
    ),
    Category.TEST_GAP: (
        "Test gap",
        "A test that can't fail, asserts too little, or leaves important behaviour untested.",
    ),
}
"""One rule per category, in `Category` order. Written by us, never by the model."""

LEVELS = {Severity.HIGH: "error", Severity.MEDIUM: "warning", Severity.LOW: "note"}

_RULE_INDEX = {category: index for index, category in enumerate(Category)}


def render_sarif(result: ScanResult, root: RepoRoot | None = None) -> dict[str, Any]:
    """The SARIF log for one scan: one run, one result per kept finding. With the scanned
    `root`, each result also carries the code around it (spec 026)."""
    return {
        "$schema": SCHEMA_URI,
        "version": SARIF_VERSION,
        "runs": [
            {
                "tool": {"driver": _driver()},
                "invocations": [_invocation(result)],
                "results": [_result(item, root) for item in by_severity(result.check.kept)],
            }
        ],
    }


def sarif_json(result: ScanResult, root: RepoRoot | None = None) -> str:
    """`render_sarif` as the file's text: indented UTF-8 JSON ending in one newline."""
    return json.dumps(render_sarif(result, root), indent=2, ensure_ascii=False) + "\n"


def _driver() -> dict[str, Any]:
    return {
        "name": "Auditor",
        "version": __version__,
        "informationUri": INFORMATION_URI,
        "rules": [
            {
                # No `name`: SARIF1001 says it must differ from the id, and "Bug" matches "bug".
                # The readable name is the short description.
                "id": category.value,
                "shortDescription": {"text": name},
                "fullDescription": {"text": description},
                # The README's `### `<category>`` heading; a test checks each one exists.
                "helpUri": f"{INFORMATION_URI}#{category.value}",
            }
            for category in Category
            for name, description in [RULES[category]]
        ],
    }


def _invocation(result: ScanResult) -> dict[str, Any]:
    usage = result.usage
    return {
        "executionSuccessful": result.status is ScanStatus.COMPLETED,
        "properties": {
            "status": result.status.value,
            "model": result.model,
            "effort": result.effort,
            "turns": result.turns,
            "durationSeconds": result.duration_s,
            "inputTokens": usage.input_tokens,
            "outputTokens": usage.output_tokens,
            "cacheReadTokens": usage.cache_read_tokens,
            "cacheWriteTokens": usage.cache_write_tokens,
            "estimatedCostUsd": result.estimated_cost_usd,
            "checkerFeedback": result.checker_feedback,
            "kept": len(result.check.kept),
            "dropped": len(result.check.dropped),
        },
    }


def _result(item: VerifiedFinding, root: RepoRoot | None) -> dict[str, Any]:
    finding = item.finding
    first = item.matched_line
    last = first + len(quote_lines(finding.evidence)) - 1
    message = "\n\n".join(
        [
            clean_text(finding.title, one_line=True),
            clean_text(finding.explanation),
            "Fix: " + clean_text(finding.suggested_fix),
        ]
    )
    location: dict[str, Any] = {
        "artifactLocation": {"uri": quote(item.file, safe="/"), "uriBaseId": SRCROOT},
        "region": {
            "startLine": first,
            "endLine": last,
            "snippet": {"text": clean_text(finding.evidence)},
        },
    }
    if (context := _context_region(item.file, first, last, root)) is not None:
        location["contextRegion"] = context
    return {
        "ruleId": finding.category.value,
        "ruleIndex": _RULE_INDEX[finding.category],
        "level": LEVELS[finding.severity],
        "message": {"text": message},
        "locations": [{"physicalLocation": location}],
        "properties": {"severity": finding.severity.value, "category": finding.category.value},
    }


def _context_region(
    file: str, first: int, last: int, root: RepoRoot | None
) -> dict[str, Any] | None:
    """The code around the quote, as `report.html` shows it, or None without a root or if the
    file can't be read now (spec 026). SARIF makes the context region optional."""
    if root is None:
        return None
    try:
        lines = load_text_lines(root, file).lines
    except (ToolError, OSError):
        return None
    start = max(1, first - CONTEXT_LINES)
    end = min(len(lines), last + CONTEXT_LINES)
    return {
        "startLine": start,
        "endLine": end,
        "snippet": {"text": clean_text("\n".join(lines[start - 1 : end]))},
    }
