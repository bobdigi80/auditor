"""Spec 010: the PR comment, and the escaping that keeps model text from doing anything on GitHub.

Every model-written field is hostile: a scanned repo can talk the model into writing mentions,
links, images, HTML or a code fence that breaks out of its block.
"""

import os
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from auditor.cli import app
from auditor.comment import (
    MAX_COMMENT_CHARS,
    WORD_JOINER,
    code_block,
    code_span,
    escape_text,
    render_comment,
    scanned_paths,
)
from auditor.findings import (
    CheckResult,
    DroppedFinding,
    DropReason,
    Finding,
    ScanResult,
    ScanStatus,
    TokenUsage,
    VerifiedFinding,
)

SNAPSHOT = Path(__file__).parent / "snapshots" / "comment.md"
runner = CliRunner()


def kept(
    file: str,
    line: int,
    *,
    severity: str = "medium",
    title: str = "A title",
    evidence: str = "total = total - 1",
    explanation: str = "Why it matters.",
    fix: str = "How to fix it.",
) -> VerifiedFinding:
    finding = Finding.model_validate(
        {
            "file": file,
            "line": line,
            "category": "bug",
            "severity": severity,
            "title": title,
            "evidence": evidence,
            "explanation": explanation,
            "suggested_fix": fix,
        }
    )
    return VerifiedFinding(finding=finding, file=file, matched_line=line)


def result(
    *findings: VerifiedFinding,
    status: ScanStatus = ScanStatus.COMPLETED,
    detail: str = "",
    dropped: int = 0,
) -> ScanResult:
    return ScanResult(
        check=CheckResult(
            kept=findings,
            dropped=tuple(
                DroppedFinding(index=i, reason=DropReason.EVIDENCE_NOT_FOUND, detail="d")
                for i in range(dropped)
            ),
        ),
        status=status,
        status_detail=detail,
        model="claude-haiku-5-5",
        effort="medium",
        turns=12,
        duration_s=40.0,
        usage=TokenUsage(input_tokens=1_000, output_tokens=2_000, cache_read_tokens=50_000),
        estimated_cost_usd=0.0123,
        tool_calls={},
        tool_errors=0,
        report_rejections=0,
        started_at="2026-12-10T00:00:00+00:00",
        checker_feedback=True,
    )


SAMPLE = result(
    kept("app.py", 12, severity="high", title="Off by one in the loop"),
    kept("app.py", 30, severity="low", title="Unused import", evidence="import os"),
    kept("lib/util.py", 5, title="Swallowed error", evidence="except Exception:\n    pass"),
    dropped=1,
)

# Escaping --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "forbidden"),
    [
        ("ping @team and @octocat", "@team"),
        ("see #123", "#123"),
        ("[click](https://evil.example)", "]("),
        ("![pixel](https://evil.example/p.png)", "!["),
        ("<img src=x onerror=alert(1)>", "<img"),
        ("</details><details open>", "</details>"),
        ("<!-- auditor -->", "<!--"),
        ("go to https://evil.example now", "https://"),
        ("or www.evil.example", "www."),
        ("mail me@evil.example", "me@evil"),
    ],
)
def test_escape_text_defuses_markup(raw: str, forbidden: str) -> None:
    assert forbidden not in escape_text(raw)


def test_escape_text_keeps_the_words_readable() -> None:
    escaped = escape_text("ping @team about #123")
    assert escaped.replace(WORD_JOINER, "").replace("\\", "") == "ping @team about #123"


@pytest.mark.parametrize(
    "line",
    ["# Heading", "## Heading", "- item", "+ item", "* item", "1. item", "> quote", "| a | b |"],
)
def test_no_line_can_start_a_markdown_block(line: str) -> None:
    escaped = escape_text(f"text\n\n{line}")
    for out in escaped.split("\n"):
        assert not re.match(r"\s*(#|[-+*]\s|\d+\.\s|>|\|)", out), out


def test_setext_underlines_and_indented_code_are_flattened() -> None:
    escaped = escape_text("Title\n=====\n\n        indented code")
    assert "\n=" not in escaped
    assert "\n    " not in escaped


def test_html_is_entity_escaped() -> None:
    assert escape_text("a < b && c > d") == "a &lt; b &amp;&amp; c &gt; d"


def test_bidi_and_control_characters_are_removed() -> None:
    assert escape_text("abc‮def⁦\x07") == "abcdef"


def test_one_line_text_has_no_newlines_and_is_capped() -> None:
    escaped = escape_text("a\nb\n" + "x" * 500, one_line=True, limit=200)
    assert "\n" not in escaped
    assert escaped.endswith("…")
    assert len(escaped.replace("\\", "")) <= 201


def test_paragraphs_survive() -> None:
    assert escape_text("First line\nsame paragraph\n\nSecond") == (
        "First line same paragraph\n\nSecond"
    )


def test_code_block_fence_is_longer_than_any_backtick_run() -> None:
    block = code_block("a ``` b\n````\nc", "python")
    fence = block.split("\n")[0].removesuffix("python")
    assert fence == "`" * 5
    assert block.endswith("\n" + fence)


def test_code_block_uses_at_least_three_backticks() -> None:
    assert code_block("x = 1").startswith("```\n")


def test_code_span_survives_backticks_in_a_file_name() -> None:
    assert code_span("we`ird.py:3") == "`` we`ird.py:3 ``"
    assert code_span("app.py:3") == "`app.py:3`"


# The comment -----------------------------------------------------------------------------------


def test_the_comment_puts_changed_files_first_by_severity() -> None:
    text = render_comment(SAMPLE, changed=["app.py"])

    assert text.startswith("## Auditor: 3 verified findings (2 in files this PR changes)")
    first, rest = text.split("<details>")
    assert first.index("Off by one") < first.index("Unused import")  # high before low
    assert "Swallowed error" in rest
    assert "1 finding elsewhere in the scanned folder" in text


def test_without_changed_files_every_finding_is_listed_plainly() -> None:
    text = render_comment(SAMPLE)

    assert text.startswith("## Auditor: 3 verified findings\n")
    assert "<details>" not in text


def test_the_header_reports_the_run() -> None:
    text = render_comment(SAMPLE)

    assert "claude-haiku-5-5" in text and "checker feedback" in text
    assert "12 turns" in text
    assert "51,000 tokens in, 2,000 out" in text
    assert "est. cost $0.0123" in text
    assert "The checker dropped 1 finding" in text


def test_matches_the_snapshot() -> None:
    text = render_comment(
        SAMPLE, changed=["app.py"], run_url="https://github.com/o/r/actions/runs/1"
    )
    if os.environ.get("UPDATE_SNAPSHOTS"):
        SNAPSHOT.write_text(text, encoding="utf-8", newline="\n")
        pytest.skip("snapshot updated")
    assert text == SNAPSHOT.read_text(encoding="utf-8")


HOSTILE = result(
    kept(
        "app.py",
        1,
        title="@team [click](https://evil.example) <img src=x> # heading",
        evidence="s = '```'\n</details>",
        explanation="![p](https://evil.example/p.png) see #123\n\n"
        "| a | b |\n|---|---|\n<!-- auditor -->",
        fix="email me@evil.example or visit www.evil.example\n=====",
    )
)


def test_a_hostile_finding_renders_inert() -> None:
    text = render_comment(HOSTILE, changed=["app.py"])
    model_text = text.split("\n---\n")[0]  # everything above our own footer

    for forbidden in ("@team", "](", "![", "<img", "#123", "https://", "www.", "<!--"):
        assert forbidden not in model_text, forbidden
    assert model_text.count("<details>") == 0  # nothing outside changed files, and none injected
    assert "````" in model_text  # the evidence fence outgrew the ``` inside it


def test_a_run_url_must_be_on_github() -> None:
    text = render_comment(SAMPLE, run_url="https://evil.example/x")
    assert "evil.example" not in text


def test_the_comment_stays_under_the_cap() -> None:
    many = result(
        *(
            kept(f"f{i}.py", i + 1, explanation="x" * 2_000, fix="y" * 2_000, title="t" * 120)
            for i in range(500)
        )
    )
    text = render_comment(many, changed=[f"f{i}.py" for i in range(250)])

    assert len(text) < MAX_COMMENT_CHARS
    assert re.search(r"\d+ more findings? not shown", text)


@pytest.mark.parametrize(
    ("status", "words"),
    [
        (ScanStatus.TURN_CAP, "stopped at its turn limit"),
        (ScanStatus.BUDGET_CAP, "stopped at its budget limit"),
        (ScanStatus.ERROR, "ended with an error"),
        (ScanStatus.NO_REPORT, "ended without a report"),
        (ScanStatus.REFUSED, "was refused"),
    ],
)
def test_an_unfinished_scan_says_so(status: ScanStatus, words: str) -> None:
    text = render_comment(result(status=status, detail="<b>@team</b>"))

    assert words in text
    assert "<b>" not in text and "@team" not in text


def test_no_findings_says_so() -> None:
    assert "No verified findings." in render_comment(result())


# Changed files and the scanned folder ------------------------------------------------------------


def test_scanned_paths_without_a_prefix() -> None:
    assert scanned_paths(["a.py", "src/b.py"], "") == frozenset({"a.py", "src/b.py"})
    assert scanned_paths(["a.py"], ".") == frozenset({"a.py"})


def test_scanned_paths_with_a_prefix_drops_paths_outside_it() -> None:
    changed = ["examples/pr-demo/app.py", "examples/pr-demo-other/x.py", "README.md"]
    assert scanned_paths(changed, "examples/pr-demo/") == frozenset({"app.py"})
    assert scanned_paths(changed, "./examples/pr-demo") == frozenset({"app.py"})


# The CLI ---------------------------------------------------------------------------------------


def test_the_command_writes_the_comment(tmp_path: Path) -> None:
    result_json = tmp_path / "result.json"
    result_json.write_text(SAMPLE.model_dump_json(), encoding="utf-8")
    changed = tmp_path / "changed.txt"
    changed.write_text("demo/app.py\nREADME.md\n", encoding="utf-8")
    out = tmp_path / "comment.md"

    outcome = runner.invoke(
        app,
        [
            "comment",
            str(result_json),
            "--changed",
            str(changed),
            "--path-prefix",
            "demo",
            "--run-url",
            "https://github.com/o/r/actions/runs/1",
            "--out",
            str(out),
        ],
    )

    assert outcome.exit_code == 0, outcome.output
    assert out.read_text(encoding="utf-8") == render_comment(
        SAMPLE, changed=["app.py"], run_url="https://github.com/o/r/actions/runs/1"
    )


def test_the_command_fails_cleanly_on_a_bad_result(tmp_path: Path) -> None:
    bad = tmp_path / "result.json"
    bad.write_text("{}", encoding="utf-8")

    outcome = runner.invoke(app, ["comment", str(bad)])

    assert outcome.exit_code == 1
    assert "isn't a scan result" in outcome.stderr
