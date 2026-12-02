import json
import os
from pathlib import Path

import pytest
from pydantic import ValidationError

from auditor.findings import Category, Finding, Severity

from .conftest import finding_data

SNAPSHOT = Path(__file__).parent / "snapshots" / "finding.schema.json"


def test_a_valid_finding_validates() -> None:
    finding = Finding.model_validate(finding_data())
    assert finding.category is Category.SECURITY
    assert finding.severity is Severity.HIGH
    assert finding.line == 20


def test_twenty_lines_of_evidence_is_allowed() -> None:
    Finding.model_validate(finding_data(evidence="\n".join(["x = 1"] * 20)))


def _without(field: str) -> dict[str, object]:
    data = finding_data()
    del data[field]
    return data


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(_without("title"), id="missing field"),
        pytest.param(finding_data(confidence=0.9), id="unknown field"),
        pytest.param(finding_data(line=0), id="line 0"),
        pytest.param(finding_data(line="12"), id="line as string"),
        pytest.param(finding_data(line=12.0), id="line as float"),
        pytest.param(finding_data(line=True), id="line as bool"),
        pytest.param(finding_data(category="Bug"), id="category wrong case"),
        pytest.param(finding_data(category="performance"), id="unknown category"),
        pytest.param(finding_data(severity="critical"), id="unknown severity"),
        pytest.param(finding_data(title=""), id="empty title"),
        pytest.param(finding_data(title="x" * 121), id="long title"),
        pytest.param(finding_data(title="two\nlines"), id="multi-line title"),
        pytest.param(finding_data(file=""), id="empty file"),
        pytest.param(finding_data(evidence=""), id="empty evidence"),
        pytest.param(finding_data(evidence="x" * 2_001), id="long evidence"),
        pytest.param(finding_data(evidence="\n".join(["x = 1"] * 21)), id="21 evidence lines"),
        pytest.param(finding_data(explanation=""), id="empty explanation"),
        pytest.param(finding_data(suggested_fix="x" * 2_001), id="long fix"),
    ],
)
def test_invalid_findings_are_rejected(data: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Finding.model_validate(data)


def test_findings_are_immutable() -> None:
    finding = Finding.model_validate(finding_data())
    with pytest.raises(ValidationError, match="frozen"):
        setattr(finding, "line", 3)  # noqa: B010 (a plain assignment would be a type error)


def test_json_schema_matches_the_snapshot() -> None:
    """The schema becomes the model's tool definition (005), so changes must be visible.

    After changing the schema on purpose, regenerate the snapshot:
        PowerShell: $env:UPDATE_SNAPSHOTS=1; uv run pytest tests/test_findings.py
                    (then: Remove-Item env:UPDATE_SNAPSHOTS)
        bash:       UPDATE_SNAPSHOTS=1 uv run pytest tests/test_findings.py
    """
    schema = Finding.model_json_schema()
    if os.environ.get("UPDATE_SNAPSHOTS"):
        SNAPSHOT.parent.mkdir(exist_ok=True)
        SNAPSHOT.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8", newline="\n")
        pytest.skip("snapshot updated")
    assert schema == json.loads(SNAPSHOT.read_text(encoding="utf-8")), (
        "The Finding schema changed. If that's intended, regenerate the snapshot "
        "(see this test's docstring) and commit it with the spec that changes it."
    )
