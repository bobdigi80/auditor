"""Compare eval results across configurations: one Markdown table, no model calls (spec 008).

Each input is an `eval.json` written by `auditor eval` (live or replay). A configuration is the
model plus whether checker feedback was on; the table has a row per configuration and sample,
and a per-bug grid per sample shows "k of N" in each configuration.
"""

from collections.abc import Sequence
from pathlib import Path

from pydantic import ValidationError

from auditor.evals.answer_key import Difficulty
from auditor.evals.runner import EvalResult, EvalRun
from auditor.evals.score import SampleSummary, Spread


class CompareError(ValueError):
    """An input can't be read, or there's nothing to compare."""


def load_eval(path: Path) -> EvalResult:
    """An eval result from `eval.json`, or from a run folder that contains one."""
    file = path / "eval.json" if path.is_dir() else path
    if not file.is_file():
        raise CompareError(f"no eval.json at {path.as_posix()}")
    try:
        return EvalResult.model_validate_json(file.read_text(encoding="utf-8"))
    except ValidationError as err:
        raise CompareError(f"{file.as_posix()} isn't an eval result: {err}") from err


def config_label(result: EvalResult) -> str:
    """`sonnet-5-5 high + feedback`: the model without its `claude-` prefix, the effort (always,
    the default included, spec 028), and the feedback mode."""
    model = result.model.removeprefix("claude-")
    return f"{model} {result.effort}" + (" + feedback" if result.checker_feedback else "")


def compare_markdown(results: Sequence[EvalResult]) -> str:
    if not results:
        raise CompareError("give at least one eval result to compare")

    lines = [
        "# Comparison",
        "",
        "Estimated cost is the SDK's estimate; on a subscription it isn't a charge.",
        "",
        "| Configuration | Sample | Runs | Recall | Textbook | Subtle | Precision | Decoys "
        "| Extras | Invented dropped | Fed back | Turns | Tokens in / out | Est. cost |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for result in results:
        for sample in result.samples:
            if sample.summary is not None:
                lines.append(_row(result, sample.sample, sample.summary, sample.runs))

    for name in _sample_names(results):
        lines += ["", f"### {name}: planted bugs found in k of N runs", ""]
        columns = [(config_label(r), _summary(r, name)) for r in results]
        present = [(label, s) for label, s in columns if s is not None]
        lines.append("| Bug | Difficulty | " + " | ".join(label for label, _ in present) + " |")
        lines.append("|---|---|" + "---|" * len(present))
        difficulty = _difficulties(present)
        bugs = list(dict.fromkeys(bug for _, s in present for bug in s.bug_hits))
        for bug in bugs:
            cells = [f"{s.bug_hits.get(bug, 0)} of {s.runs}" for _, s in present]
            lines.append(f"| {bug} | {difficulty.get(bug, '')} | " + " | ".join(cells) + " |")
        extras = list(dict.fromkeys(e for _, s in present for e in s.extra_hits))
        if extras:
            lines += ["", f"### {name}: known extras found in k of N runs", ""]
            lines.append("| Extra | " + " | ".join(label for label, _ in present) + " |")
            lines.append("|---|" + "---|" * len(present))
            for extra in extras:
                cells = [
                    f"{s.extra_hits[extra]} of {s.runs}" if extra in s.extra_hits else "-"
                    for _, s in present
                ]
                lines.append(f"| {extra} | " + " | ".join(cells) + " |")
    lines.append("")
    return "\n".join(lines)


def _row(result: EvalResult, name: str, summary: SampleSummary, typed: Sequence[EvalRun]) -> str:
    by_difficulty = summary.recall_by_difficulty
    textbook = by_difficulty.get(Difficulty.TEXTBOOK)
    subtle = by_difficulty.get(Difficulty.SUBTLE)
    fed_back = sum(r.result.dropped_before_feedback for r in typed if r.result.feedback_given)
    turns = sum(r.result.turns for r in typed) / len(typed) if typed else 0
    usage = summary.usage
    tokens_in = usage.input_tokens + usage.cache_read_tokens + usage.cache_write_tokens
    cost = "?" if summary.estimated_cost_usd is None else f"${summary.estimated_cost_usd:.4f}"
    cells = [
        config_label(result),
        name,
        str(summary.runs),
        _spread(summary.recall),
        _mean(textbook.recall) if textbook else "-",
        _mean(subtle.recall) if subtle else "-",
        _mean(summary.precision),
        str(sum(summary.decoy_hits.values())),
        str(sum(summary.extra_hits.values())) if summary.extra_hits else "-",
        str(summary.invented_dropped),
        str(fed_back) if result.checker_feedback else "-",
        f"{turns:.1f}",
        f"{tokens_in:,} / {usage.output_tokens:,}",
        cost,
    ]
    return "| " + " | ".join(cells) + " |"


def _spread(spread: Spread) -> str:
    if spread.mean is None or spread.low is None or spread.high is None:
        return "n/a"
    return f"{spread.mean:.2f} ({spread.low:.2f}-{spread.high:.2f})"


def _mean(spread: Spread) -> str:
    return "n/a" if spread.mean is None else f"{spread.mean:.2f}"


def _sample_names(results: Sequence[EvalResult]) -> list[str]:
    return list(dict.fromkeys(s.sample for r in results for s in r.samples if s.summary))


def _summary(result: EvalResult, name: str) -> SampleSummary | None:
    return next((s.summary for s in result.samples if s.sample == name), None)


def _difficulties(columns: Sequence[tuple[str, SampleSummary]]) -> dict[str, str]:
    return {
        bug: str(difficulty)
        for _, summary in columns
        for difficulty, group in summary.recall_by_difficulty.items()
        for bug in group.bugs
    }
