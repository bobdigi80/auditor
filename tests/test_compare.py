"""`auditor compare`: one table across eval results, no model calls (spec 008)."""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from auditor.cli import app
from auditor.evals.answer_key import Difficulty
from auditor.evals.compare import CompareError, compare_markdown, config_label, load_eval
from auditor.evals.runner import EvalResult, EvalRun, SampleEval
from auditor.evals.score import summarise

from .test_score import EXTRA_KEY, KEY, kept, scan, score, with_extra

runner = CliRunner()

MARKED = KEY.model_copy(
    update={
        "bugs": tuple(
            bug.model_copy(update={"difficulty": d})
            for bug, d in zip(
                KEY.bugs, [Difficulty.SUBTLE, Difficulty.TEXTBOOK, Difficulty.TEXTBOOK], strict=True
            )
        )
    }
)


def an_eval(model: str, *, feedback: bool, hits: list[list[int]]) -> EvalResult:
    """One sample ("demo"), one run per entry in `hits`, each hitting the bugs at those lines."""
    runs = [(scan(), score(*(kept(line) for line in lines))) for lines in hits]
    summary = summarise(MARKED, runs)
    return EvalResult(
        mode="replay",
        model=model,
        effort="medium",
        max_turns=40,
        max_budget_usd=0.5,
        started_at="2026-12-09T00:00:00+00:00",
        samples=(
            SampleEval(
                sample="demo",
                runs=tuple(EvalRun(result=r, score=s) for r, s in runs),
                summary=summary,
            ),
        ),
        checker_feedback=feedback,
    )


HAIKU = an_eval("claude-haiku-5-5", feedback=False, hits=[[10], [10, 30]])
SONNET_FB = an_eval("claude-sonnet-5-5", feedback=True, hits=[[10, 30], [10, 30]])


def test_config_labels() -> None:
    """Spec 028, Q1: the effort is always shown, the default included."""
    assert config_label(HAIKU) == "haiku-5-5 medium"
    assert config_label(SONNET_FB) == "sonnet-5-5 medium + feedback"


def test_results_differing_only_in_effort_get_different_labels() -> None:
    high = SONNET_FB.model_copy(update={"effort": "high"})
    assert config_label(high) == "sonnet-5-5 high + feedback"
    assert config_label(high) != config_label(SONNET_FB)
    table = compare_markdown([SONNET_FB, high])
    assert "| sonnet-5-5 medium + feedback |" in table
    assert "| sonnet-5-5 high + feedback |" in table


def test_the_summary_table_has_a_row_per_configuration_and_sample() -> None:
    text = compare_markdown([HAIKU, SONNET_FB])
    lines = text.splitlines()

    header = next(line for line in lines if line.startswith("| Configuration |"))
    assert "| Recall |" in header and "| Subtle |" in header and "| Est. cost |" in header
    rows = [line for line in lines if line.startswith("| haiku") or line.startswith("| sonnet")]
    assert rows[0].startswith("| haiku-5-5 medium | demo | 2 | 0.50 (0.33-0.67) |")
    assert rows[1].startswith("| sonnet-5-5 medium + feedback | demo | 2 | 0.67 (0.67-0.67) |")


def test_the_bug_grid_shows_k_of_n_per_configuration() -> None:
    text = compare_markdown([HAIKU, SONNET_FB])

    assert "### demo: planted bugs found in k of N runs" in text
    assert "| Bug | Difficulty | haiku-5-5 medium | sonnet-5-5 medium + feedback |" in text
    assert "| B01 | subtle | 2 of 2 | 2 of 2 |" in text
    assert "| B02 | textbook | 1 of 2 | 2 of 2 |" in text
    assert "| B03 | textbook | 0 of 2 | 0 of 2 |" in text


def test_extras_have_a_column_and_a_grid_when_the_key_has_them() -> None:
    runs = [(scan(), with_extra(kept(10), kept(40))), (scan(), with_extra(kept(10)))]
    result = HAIKU.model_copy(
        update={
            "samples": (
                SampleEval(
                    sample="demo",
                    runs=tuple(EvalRun(result=r, score=s) for r, s in runs),
                    summary=summarise(EXTRA_KEY, runs),
                ),
            )
        }
    )
    text = compare_markdown([HAIKU, result])
    lines = text.splitlines()

    header = next(line for line in lines if line.startswith("| Configuration |"))
    assert "| Decoys | Extras |" in header
    rows = [line for line in lines if line.startswith("| haiku")]
    assert rows[0].split(" | ")[8] == "-"  # no extras in that key
    assert rows[1].split(" | ")[8] == "1"
    assert "### demo: known extras found in k of N runs" in text
    assert "| E01 | - | 1 of 2 |" in text  # "-": that configuration's key has no E01


def test_without_extras_there_is_no_extras_grid() -> None:
    assert "known extras" not in compare_markdown([HAIKU, SONNET_FB])


def test_compare_needs_something_to_compare() -> None:
    with pytest.raises(CompareError, match="at least one"):
        compare_markdown([])


def test_load_eval_takes_a_file_or_its_folder(tmp_path: Path) -> None:
    folder = tmp_path / "run"
    folder.mkdir()
    (folder / "eval.json").write_text(HAIKU.model_dump_json(), encoding="utf-8")

    assert load_eval(folder) == HAIKU
    assert load_eval(folder / "eval.json") == HAIKU
    with pytest.raises(CompareError, match=r"no eval.json"):
        load_eval(tmp_path / "missing")


def test_the_command_prints_and_writes_the_table(tmp_path: Path) -> None:
    paths: list[str] = []
    for name, result in (("a", HAIKU), ("b", SONNET_FB)):
        path = tmp_path / name / "eval.json"
        path.parent.mkdir()
        path.write_text(result.model_dump_json(), encoding="utf-8")
        paths.append(str(path))
    out = tmp_path / "compare.md"

    result = runner.invoke(app, ["compare", *paths, "--out", str(out)])

    assert result.exit_code == 0, result.output
    assert out.read_text(encoding="utf-8") == result.stdout
    assert "sonnet-5-5 medium + feedback" in result.stdout


def test_the_command_fails_cleanly_on_a_bad_input(tmp_path: Path) -> None:
    result = runner.invoke(app, ["compare", str(tmp_path / "nope")])

    assert result.exit_code == 1
    assert "no eval.json" in result.stderr
