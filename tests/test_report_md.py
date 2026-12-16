"""report.md made safe to print and to render (spec 023, Q1).

The model reads the code it audits, so its text can carry terminal control codes and Markdown
that breaks out of a code block. The control characters are built with chr() so this file
holds none itself."""

import re
from pathlib import Path

from auditor.checker import check
from auditor.findings import ScanResult
from auditor.reporting import render_report
from auditor.tools import RepoRoot

from .agent.fakes import loans_finding

ESC = chr(0x1B)
BEL = chr(0x07)
CSI = chr(0x9B)  # The one-byte C1 control sequence introducer.
RLO = chr(0x202E)  # RIGHT-TO-LEFT OVERRIDE.
ZWSP_FORMAT = chr(0x2060)  # WORD JOINER, a format (Cf) character.
UNSAFE = [ESC, BEL, CSI, RLO, ZWSP_FORMAT, chr(0x00), chr(0x7F)]

CODE_LINE = f"x = 1  # {ESC}[31mred{BEL} {RLO}evil{CSI}0m ```` end"


def result_for(root: RepoRoot, findings: list[dict[str, object]]) -> ScanResult:
    return ScanResult.model_validate(
        {
            "status": "completed",
            "model": "claude-haiku-5-5",
            "effort": "medium",
            "turns": 3,
            "duration_s": 5.0,
            "usage": {"input_tokens": 100, "output_tokens": 50, "cache_read_tokens": 0},
            "estimated_cost_usd": 0.001,
            "tool_calls": {"read_file": 1, "report_findings": 1},
            "tool_errors": 0,
            "report_rejections": 0,
            "check": check(root, findings).model_dump(),
            "started_at": "2026-12-16T10:00:00Z",
            "checker_feedback": True,
        }
    )


def hostile_repo(tmp_path: Path) -> RepoRoot:
    (tmp_path / "app.py").write_text(CODE_LINE + "\ny = 2\n", encoding="utf-8")
    return RepoRoot(tmp_path)


def hostile_finding(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "file": "app.py",
        "line": 1,
        "evidence": CODE_LINE,
        "title": f"Bad {ESC}]0;pwned{BEL}\ttitle {RLO}here{ZWSP_FORMAT}",  # the schema refuses \n
        "explanation": f"Line one {ESC}[2J\nLine two {CSI}31m{chr(0)}",
        "suggested_fix": f"Do {ESC}[1mthis{chr(0x7F)}\nand that",
    }
    return loans_finding(0, **(fields | overrides))


def test_kept_findings_lose_every_control_bidi_and_format_character(tmp_path: Path) -> None:
    root = hostile_repo(tmp_path)
    result = result_for(root, [hostile_finding()])
    report = render_report(result)

    assert (len(result.check.kept), len(result.check.dropped)) == (1, 0)
    for char in UNSAFE:
        assert char not in report, f"U+{ord(char):04X} reached report.md"


def test_the_title_stays_on_one_line(tmp_path: Path) -> None:
    root = hostile_repo(tmp_path)
    report = render_report(result_for(root, [hostile_finding()]))

    [title_line] = [line for line in report.splitlines() if line.startswith("**Bad")]
    assert title_line.startswith("**Bad ]0;pwned title here** (")


def test_the_evidence_is_one_code_block_whatever_backticks_it_holds(tmp_path: Path) -> None:
    root = hostile_repo(tmp_path)
    report = render_report(result_for(root, [hostile_finding()]))

    lines = report.splitlines()
    fences = [i for i, line in enumerate(lines) if re.fullmatch(r"`{3,}", line)]
    assert len(fences) == 2, "one opening and one closing fence"
    opening, closing = fences
    assert lines[opening] == lines[closing] == "`" * 5  # longer than the four inside
    assert lines[opening + 1 : closing] == ["x = 1  # [31mred evil0m ```` end"]


def test_the_explanation_and_fix_keep_their_line_breaks(tmp_path: Path) -> None:
    root = hostile_repo(tmp_path)
    report = render_report(result_for(root, [hostile_finding()]))

    assert "Line one [2J\nLine two 31m" in report
    assert "Fix: Do [1mthis\nand that" in report


def test_dropped_findings_are_one_clean_line_each(tmp_path: Path) -> None:
    root = hostile_repo(tmp_path)
    dropped = hostile_finding(evidence=f"not in the file {ESC}[31m\nat all {RLO}")
    result = result_for(root, [dropped])
    report = render_report(result)

    assert result.check.dropped[0].finding is not None  # dropped by the checker, not the schema
    section = report.split("## Dropped by the checker", 1)[1].split("## Run", 1)[0]
    entries = [line for line in section.splitlines() if line.strip()]
    assert len(entries) == 1
    assert entries[0].startswith("- #0 Bad ]0;pwned title here: evidence_not_found.")
    for char in UNSAFE:
        assert char not in section


def test_a_backtick_in_a_file_name_still_makes_one_code_span(tmp_path: Path) -> None:
    (tmp_path / "we`ird.py").write_text("password = 'hunter2'\n", encoding="utf-8")
    root = RepoRoot(tmp_path)
    finding = loans_finding(0, file="we`ird.py", line=1, evidence="password = 'hunter2'")
    report = render_report(result_for(root, [finding]))

    assert "`` we`ird.py:1 ``" in report


def test_ordinary_text_is_unchanged(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("total = a +\tb\n", encoding="utf-8")
    root = RepoRoot(tmp_path)
    finding = loans_finding(
        0,
        file="app.py",
        line=1,
        evidence="total = a +\tb",
        title="Sum *may* overflow",
        explanation="It adds `a` and b.\n\nSecond paragraph.",
    )
    report = render_report(result_for(root, [finding]))

    assert "**Sum *may* overflow** (" in report
    assert "`app.py:1`" in report
    assert "```\ntotal = a +\tb\n```" in report
    assert "It adds `a` and b.\n\nSecond paragraph." in report
