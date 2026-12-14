"""The matching rules (ADR-011) and the metrics, on a hand-built key and on the loans key."""

from collections.abc import Sequence

import pytest

from auditor.checker import check
from auditor.evals.answer_key import AnswerKey, Difficulty
from auditor.evals.runner import EvalResult, EvalRun, SampleEval
from auditor.evals.score import Outcome, RunScore, score_run, summarise
from auditor.findings import (
    Category,
    CheckResult,
    DroppedFinding,
    DropReason,
    Finding,
    ScanResult,
    ScanStatus,
    Severity,
    TokenUsage,
    VerifiedFinding,
)
from auditor.reporting import eval_summary_lines, render_eval
from auditor.tools import RepoRoot

from .agent.fakes import LOANS, LOANS_KEY, loans_finding

KEY = AnswerKey.model_validate(
    {
        "sample": "demo",
        "language": "python",
        "bug": [
            {
                "id": "B01",
                "file": "app/core.py",
                "lines": [10, 12],
                "category": "bug",
                "severity": "high",
                "anchor": "a",
                "description": "d",
            },
            {
                "id": "B02",
                "file": "app/core.py",
                "lines": [30, 30],
                "category": "security",
                "severity": "low",
                "anchor": "a",
                "description": "d",
                "also": [{"lines": [50, 51], "anchor": "a"}],
            },
            {
                "id": "B03",
                "file": "app/other.py",
                "lines": [5, 6],
                "category": "test_gap",
                "severity": "low",
                "anchor": "a",
                "description": "d",
            },
        ],
        "decoy": [
            {
                "id": "D01",
                "file": "app/core.py",
                "lines": [20, 20],
                "anchor": "a",
                "description": "d",
            }
        ],
    }
)


EXTRA_KEY = AnswerKey.model_validate(
    {
        **KEY.model_dump(by_alias=True),
        "extra": [
            {
                "id": "E01",
                "file": "app/core.py",
                "lines": [40, 40],
                "category": "error_handling",
                "severity": "medium",
                "anchor": "a",
                "description": "d",
                "found_in": "f",
            }
        ],
    }
)
"""KEY plus one known extra (spec 015), at app/core.py:40."""


def kept(
    line: int,
    *,
    lines: int = 1,
    file: str = "app/core.py",
    category: Category = Category.BUG,
    cited: int | None = None,
) -> VerifiedFinding:
    """A kept finding whose quote the checker found at `line`, `lines` lines long."""
    evidence = "\n".join(f"code line {n}" for n in range(line, line + lines))
    finding = Finding(
        file=file,
        line=cited or line,
        category=category,
        severity=Severity.LOW,
        title=f"At {line}",
        evidence=evidence,
        explanation="e",
        suggested_fix="f",
    )
    return VerifiedFinding(finding=finding, file=file, matched_line=line)


def score(*findings: VerifiedFinding, dropped: Sequence[DroppedFinding] = ()) -> RunScore:
    return score_run(CheckResult(kept=findings, dropped=tuple(dropped)), KEY)


def outcomes(result: RunScore) -> list[tuple[Outcome, str | None]]:
    return [(f.outcome, f.entry) for f in result.findings]


# The span and the location -------------------------------------------------------------------


def test_the_span_starts_where_the_checker_found_the_quote() -> None:
    result = score(kept(10, cited=13))  # cited 13, found at 10

    assert outcomes(result) == [(Outcome.HIT, "B01")]
    assert (result.findings[0].start, result.findings[0].end) == (10, 10)


def test_a_quote_starting_above_the_range_but_running_into_it_is_a_hit() -> None:
    """The B08 case from spec 005: the quote starts on the `return` above the dead lines."""
    result = score(kept(8, lines=3))  # 8-10 overlaps 10-12

    assert outcomes(result) == [(Outcome.HIT, "B01")]
    assert (result.findings[0].start, result.findings[0].end) == (8, 10)


@pytest.mark.parametrize("line", [10, 11, 12])
def test_anywhere_in_the_range_is_a_hit(line: int) -> None:
    assert outcomes(score(kept(line))) == [(Outcome.HIT, "B01")]


def test_an_also_location_is_a_hit() -> None:
    assert outcomes(score(kept(51))) == [(Outcome.HIT, "B02")]


def test_the_same_line_in_another_file_is_not_a_hit() -> None:
    assert outcomes(score(kept(10, file="app/elsewhere.py"))) == [(Outcome.UNLISTED, None)]


def test_a_second_finding_at_a_bug_is_a_duplicate() -> None:
    result = score(kept(10), kept(50), kept(12), kept(30))

    assert outcomes(result) == [
        (Outcome.HIT, "B01"),
        (Outcome.HIT, "B02"),
        (Outcome.DUPLICATE, "B01"),
        (Outcome.DUPLICATE, "B02"),
    ]
    assert result.precision == 1.0  # duplicates count neither way (Q4)


def test_a_decoy() -> None:
    result = score(kept(20), kept(20, category=Category.SECURITY))

    assert outcomes(result) == [(Outcome.DECOY, "D01"), (Outcome.DECOY, "D01")]
    assert result.decoys_hit == ("D01",)


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        (13, (Outcome.NEAR_MISS, "B01")),  # 1 below the range
        (15, (Outcome.NEAR_MISS, "B01")),  # 3 below: the edge of the window
        (16, (Outcome.UNLISTED, None)),  # 4 below
        (7, (Outcome.NEAR_MISS, "B01")),  # 3 above
        (6, (Outcome.UNLISTED, None)),
        (48, (Outcome.NEAR_MISS, "B02")),  # near an `also` location counts too
        (23, (Outcome.UNLISTED, None)),  # near the decoy isn't a near miss of a bug
    ],
)
def test_near_misses_are_within_three_lines_of_a_bug(
    line: int, expected: tuple[Outcome, str | None]
) -> None:
    assert outcomes(score(kept(line))) == [expected]


def test_a_near_miss_names_the_nearest_bug() -> None:
    near_both = AnswerKey.model_validate(
        {
            **KEY.model_dump(by_alias=True, exclude={"bugs", "decoys"}),
            "bug": [
                {**KEY.bugs[0].model_dump(), "lines": [10, 10]},
                {**KEY.bugs[1].model_dump(), "lines": [15, 15], "also": []},
            ],
        }
    )
    result = score_run(CheckResult(kept=(kept(13),)), near_both)  # 3 from B01, 2 from B02

    assert outcomes(result) == [(Outcome.NEAR_MISS, "B02")]


def test_a_span_over_two_entries_goes_to_the_larger_overlap() -> None:
    assert outcomes(score(kept(10, lines=11))) == [(Outcome.HIT, "B01")]  # 3 lines vs 1
    assert outcomes(score(kept(19, lines=12))) == [(Outcome.DECOY, "D01")]  # tie at 1: D01 first
    assert outcomes(score(kept(12, lines=9))) == [(Outcome.HIT, "B01")]  # tie at 1: B01 first


def test_category_is_recorded_not_required() -> None:
    result = score(kept(10, category=Category.BUG), kept(30, category=Category.DEAD_CODE))

    assert [f.outcome for f in result.findings] == [Outcome.HIT, Outcome.HIT]
    assert [f.category_agrees for f in result.findings] == [True, False]
    assert result.category_agreement == 0.5


# Known extras (spec 015) -----------------------------------------------------------------------


def with_extra(*findings: VerifiedFinding) -> RunScore:
    return score_run(CheckResult(kept=findings), EXTRA_KEY)


def test_a_finding_at_an_extra_counts_neither_for_nor_against_precision() -> None:
    result = with_extra(kept(10), kept(40), kept(90))

    assert outcomes(result) == [
        (Outcome.HIT, "B01"),
        (Outcome.EXTRA, "E01"),
        (Outcome.UNLISTED, None),
    ]
    assert result.extras_hit == ("E01",)
    assert result.outcomes[Outcome.EXTRA] == 1
    assert result.precision == 0.5  # 1 hit, 1 unlisted; the extra is in neither
    assert result.recall == pytest.approx(1 / 3)  # extras never count towards recall
    assert result.findings[1].category_agrees is None


def test_only_extras_kept_has_no_precision() -> None:
    result = with_extra(kept(40))

    assert (result.recall, result.precision) == (0.0, None)


def test_every_finding_at_an_extra_is_an_extra() -> None:
    result = with_extra(kept(40), kept(40, category=Category.SECURITY))

    assert outcomes(result) == [(Outcome.EXTRA, "E01"), (Outcome.EXTRA, "E01")]
    assert result.extras_hit == ("E01",)


def test_an_extra_no_finding_touches_changes_nothing() -> None:
    findings = (kept(10), kept(5, file="app/other.py"), kept(20), kept(14), kept(90))
    without = score(*findings)
    with_it = with_extra(*findings)

    assert with_it == without
    assert with_it.extras_hit == ()


@pytest.mark.parametrize("line", [37, 41, 43])
def test_near_an_extra_is_unlisted_not_a_near_miss(line: int) -> None:
    assert outcomes(with_extra(kept(line))) == [(Outcome.UNLISTED, None)]


def test_a_span_over_a_bug_and_an_extra_follows_the_overlap_rule() -> None:
    assert outcomes(with_extra(kept(30, lines=11))) == [(Outcome.HIT, "B02")]  # tie: B02 first
    assert outcomes(with_extra(kept(39, lines=12))) == [(Outcome.EXTRA, "E01")]  # tie: E01 first
    assert outcomes(with_extra(kept(40, lines=12))) == [(Outcome.HIT, "B02")]  # 2 lines vs 1


# `also` in another file (spec 018) -------------------------------------------------------------

ELSEWHERE_KEY = AnswerKey.model_validate(
    {
        **EXTRA_KEY.model_dump(by_alias=True, exclude_none=True),
        "bug": [
            *KEY.model_dump(by_alias=True, exclude_none=True)["bug"][:1],
            {
                **KEY.model_dump(by_alias=True, exclude_none=True)["bug"][1],
                "also": [{"file": "app/other.py", "lines": [70, 70], "anchor": "a"}],
            },
            *KEY.model_dump(by_alias=True, exclude_none=True)["bug"][2:],
        ],
        "extra": [
            {
                **EXTRA_KEY.model_dump(by_alias=True, exclude_none=True)["extra"][0],
                "also": [{"file": "app/other.py", "lines": [60, 60], "anchor": "a"}],
            }
        ],
    }
)
"""EXTRA_KEY, with E01 also at app/other.py:60 and B02 also at app/other.py:70 (not core.py)."""


def elsewhere(*findings: VerifiedFinding) -> RunScore:
    return score_run(CheckResult(kept=findings), ELSEWHERE_KEY)


def test_a_finding_at_an_extras_also_in_another_file_is_an_extra() -> None:
    result = elsewhere(kept(10), kept(60, file="app/other.py"))

    assert outcomes(result) == [(Outcome.HIT, "B01"), (Outcome.EXTRA, "E01")]
    assert result.extras_hit == ("E01",)
    assert result.precision == 1.0
    assert result.recall == pytest.approx(1 / 3)


def test_an_alsos_lines_in_the_entrys_own_file_dont_match() -> None:
    assert outcomes(elsewhere(kept(60))) == [(Outcome.UNLISTED, None)]
    assert outcomes(elsewhere(kept(70))) == [(Outcome.UNLISTED, None)]


def test_a_bugs_also_in_another_file_is_a_hit_there() -> None:
    assert outcomes(elsewhere(kept(70, file="app/other.py"))) == [(Outcome.HIT, "B02")]
    assert outcomes(elsewhere(kept(51))) == [(Outcome.UNLISTED, None)]  # its old also is gone


def test_a_near_miss_uses_the_file_of_each_location() -> None:
    assert outcomes(elsewhere(kept(73, file="app/other.py"))) == [(Outcome.NEAR_MISS, "B02")]
    assert outcomes(elsewhere(kept(73))) == [(Outcome.UNLISTED, None)]


def test_a_summary_counts_extras_found_per_run() -> None:
    runs = [
        (scan(), with_extra(kept(10), kept(40))),
        (scan(), with_extra(kept(40), kept(40))),
        (scan(), with_extra(kept(10))),
    ]
    summary = summarise(EXTRA_KEY, runs)

    assert summary.extra_hits == {"E01": 2}
    assert summary.outcomes[Outcome.EXTRA] == 3
    assert summary.precision.mean == pytest.approx(1.0)  # two runs at 1.0, one with none


def test_a_key_without_extras_summarises_no_extras() -> None:
    assert summarise(KEY, [(scan(), score(kept(10)))]).extra_hits == {}


# Metrics -------------------------------------------------------------------------------------


def test_recall_and_precision() -> None:
    result = score(kept(10), kept(5, file="app/other.py"), kept(20), kept(14), kept(90))

    assert result.bugs_hit == ("B01", "B03")
    assert result.recall == pytest.approx(2 / 3)
    assert result.precision == pytest.approx(2 / 5)  # 2 hits; a decoy, a near miss, unlisted
    assert result.outcomes == {
        Outcome.HIT: 2,
        Outcome.DUPLICATE: 0,
        Outcome.DECOY: 1,
        Outcome.NEAR_MISS: 1,
        Outcome.UNLISTED: 1,
        Outcome.EXTRA: 0,
    }


def test_nothing_kept() -> None:
    result = score()

    assert (result.recall, result.precision, result.category_agreement) == (0.0, None, None)


def test_checker_drops_are_counted_by_reason() -> None:
    def drop(reason: DropReason) -> DroppedFinding:
        return DroppedFinding(index=0, reason=reason, detail="d")

    reasons = [
        DropReason.EVIDENCE_NOT_FOUND,
        DropReason.EVIDENCE_NOT_FOUND,
        DropReason.LINE_OUT_OF_RANGE,
        DropReason.FILE_REJECTED,
        DropReason.INVALID,
        DropReason.DUPLICATE,
        DropReason.EVIDENCE_TOO_SHORT,
    ]
    result = score(dropped=[drop(r) for r in reasons])

    assert result.dropped[DropReason.EVIDENCE_NOT_FOUND] == 2
    assert result.dropped[DropReason.INVALID] == 1
    assert result.invented_dropped == 4  # not found, out of range, file rejected


# Across runs ---------------------------------------------------------------------------------


def scan(status: ScanStatus = ScanStatus.COMPLETED, cost: float | None = 0.01) -> ScanResult:
    return ScanResult(
        check=CheckResult(),
        status=status,
        model="m",
        effort="medium",
        turns=10,
        duration_s=20.0,
        usage=TokenUsage(input_tokens=100, output_tokens=10, cache_read_tokens=1000),
        estimated_cost_usd=cost,
        tool_calls={},
        tool_errors=0,
        report_rejections=0,
        started_at="2026-12-08T00:00:00+00:00",
    )


def test_a_summary_over_runs() -> None:
    runs = [
        (scan(), score(kept(10), kept(30))),  # B01, B02
        (scan(), score(kept(10), kept(20))),  # B01, decoy
        (scan(ScanStatus.TURN_CAP, cost=None), score()),
    ]
    summary = summarise(KEY, runs)

    assert (summary.sample, summary.runs) == ("demo", 3)
    assert summary.bug_hits == {"B01": 2, "B02": 1, "B03": 0}
    assert summary.decoy_hits == {"D01": 1}
    assert summary.recall.mean == pytest.approx((2 / 3 + 1 / 3 + 0) / 3)
    assert (summary.recall.low, summary.recall.high) == (0.0, pytest.approx(2 / 3))
    assert summary.precision.mean == pytest.approx(0.75)  # 1.0 and 0.5; the empty run has none
    assert summary.statuses == {"completed": 2, "turn_cap": 1}
    assert summary.outcomes[Outcome.HIT] == 3
    assert summary.usage.input_tokens == 300
    assert summary.estimated_cost_usd == pytest.approx(0.02)
    assert summary.mean_duration_s == 20.0
    assert summary.category_agreement == pytest.approx(2 / 3)


def test_without_difficulty_there_is_no_split() -> None:
    assert summarise(KEY, [(scan(), score(kept(10)))]).recall_by_difficulty == {}


def test_recall_by_difficulty() -> None:
    marked = KEY.model_copy(
        update={
            "bugs": tuple(
                bug.model_copy(update={"difficulty": d})
                for bug, d in zip(
                    KEY.bugs,
                    [Difficulty.SUBTLE, Difficulty.TEXTBOOK, Difficulty.TEXTBOOK],
                    strict=True,
                )
            )
        }
    )
    runs = [
        (scan(), score(kept(10), kept(30))),  # B01 (subtle), B02 (textbook)
        (scan(), score(kept(30), kept(5, file="app/other.py"))),  # B02, B03 (both textbook)
    ]
    groups = summarise(marked, runs).recall_by_difficulty

    assert list(groups) == [Difficulty.TEXTBOOK, Difficulty.SUBTLE]
    assert groups[Difficulty.TEXTBOOK].bugs == ("B02", "B03")
    assert groups[Difficulty.TEXTBOOK].recall.mean == pytest.approx(0.75)  # 1/2 and 2/2
    assert (groups[Difficulty.TEXTBOOK].recall.low, groups[Difficulty.TEXTBOOK].recall.high) == (
        0.5,
        1.0,
    )
    assert groups[Difficulty.SUBTLE].bugs == ("B01",)
    assert groups[Difficulty.SUBTLE].recall.mean == pytest.approx(0.5)


def _rendered(key: AnswerKey, *findings: VerifiedFinding) -> tuple[list[str], str]:
    run = score_run(CheckResult(kept=findings or (kept(10),)), key)
    summary = summarise(key, [(scan(), run)])
    result = EvalResult(
        mode="replay",
        model="m",
        effort="medium",
        max_turns=40,
        max_budget_usd=0.5,
        started_at="2026-12-09T00:00:00+00:00",
        samples=(
            SampleEval(sample="demo", runs=(EvalRun(result=scan(), score=run),), summary=summary),
        ),
    )
    return eval_summary_lines(result), render_eval(result)


def test_an_unmarked_key_reports_as_before() -> None:
    lines, report = _rendered(KEY)

    assert not any("textbook" in line or "subtle" in line for line in lines)
    assert "| Bug | Found |" in report
    assert "| B01 | 1 of 1 |" in report
    assert not any("extras" in line for line in lines)
    assert "| Extra | Found |" not in report


def test_a_key_with_extras_reports_them() -> None:
    lines, report = _rendered(EXTRA_KEY, kept(10), kept(40))

    assert any("extras found 1" in line for line in lines)
    assert "| Extra | Found |" in report
    assert "| E01 | 1 of 1 |" in report
    assert "| Hits | Dup | Decoy | Near | Unlisted | Extra |" in report
    assert "| 1 | 0 | 0 | 0 | 0 | 1 |" in report


def test_a_marked_key_reports_recall_by_difficulty() -> None:
    marked = KEY.model_copy(
        update={
            "bugs": tuple(
                bug.model_copy(update={"difficulty": Difficulty.SUBTLE}) for bug in KEY.bugs
            )
        }
    )
    lines, report = _rendered(marked)

    assert "    subtle   0.33  (0.33-0.33)    3 bugs" in lines
    assert "| B01 | subtle | 1 of 1 |" in report


def test_a_summary_with_no_costs() -> None:
    assert summarise(KEY, [(scan(cost=None), score())]).estimated_cost_usd is None


# On the loans key, through the real checker ----------------------------------------------------


LOANS_ROOT = RepoRoot(LOANS.repo)


def loans(*findings: dict[str, object]) -> RunScore:
    return score_run(check(LOANS_ROOT, list(findings)), LOANS_KEY)


def test_quoting_every_bug_anchor_scores_full_marks() -> None:
    result = loans(*(loans_finding(i) for i in range(len(LOANS_KEY.bugs))))

    assert (result.recall, result.precision, result.category_agreement) == (1.0, 1.0, 1.0)


def test_quoting_every_decoy_hits_every_decoy() -> None:
    findings = [
        loans_finding(0, file=d.file, line=d.start, evidence=d.anchor, category="bug")
        for d in LOANS_KEY.decoys
    ]
    result = loans(*findings)

    assert result.decoys_hit == ("D01", "D02", "D03")
    assert result.precision == 0.0


def test_the_005_b08_finding_is_a_hit() -> None:
    """Run 1 of spec 005, word for word: the quote starts on the `return` at line 103."""
    finding = loans_finding(
        0,
        file="loans/lending.py",
        line=103,
        category="dead_code",
        evidence='    return book["copies"] - on_loan\n'
        '    if on_loan > book["copies"]:\n'
        '        raise LendingError(f"more copies of {isbn} are on loan than the library owns")',
    )
    assert outcomes(loans(finding)) == [(Outcome.HIT, "B08")]


def test_the_005_b06_finding_at_the_caller_is_a_hit() -> None:
    """Run 2 of spec 005: cited at line 60, found at 63, in renew_all, filed as a bug."""
    finding = loans_finding(
        0,
        file="loans/lending.py",
        line=60,
        category="bug",
        evidence="for loan_id in loan_ids:\n"
        "        renew(conn, loan_id, today)\n"
        "        renewed += 1",
    )
    result = loans(finding)

    assert outcomes(result) == [(Outcome.HIT, "B06")]
    assert result.findings[0].category_agrees is False
