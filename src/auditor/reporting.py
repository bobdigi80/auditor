"""What a scan leaves behind: result.json, report.md and messages.jsonl in runs/ (spec 005)."""

import dataclasses
import io
import json
import os
import re
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import TextIO

from claude_agent_sdk import Message

from auditor.agent.options import ScanSettings
from auditor.evals.runner import EvalResult
from auditor.evals.score import Outcome, Spread
from auditor.findings import ScanResult, Severity, by_severity
from auditor.html_report import render_html
from auditor.markdown import clean_text, code_block, code_span
from auditor.sarif import sarif_json
from auditor.tools import RepoRoot

ESTIMATE_NOTE = "estimate; no charge on a subscription"

# The terminal (spec 021) -------------------------------------------------------------------------

OUTPUT_DIR = ".auditor"
"""A scan's default output folder, in the scanned repo. The tools never show it (IGNORED_DIRS)."""

_LINE_BREAKS = re.compile(r"\s*[\r\n]+\s*|\t")
_UNSAFE = re.compile(r"[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")
"""C0 and C1 controls (ESC starts terminal colour, title and cursor codes; 0x9B is a one-byte
CSI), DEL, and the bidi overrides and isolates, which can reorder what a terminal shows."""

_ELLIPSIS = "..."


def safe_text(text: str) -> str:
    """Model text made safe to print: one line, with nothing a terminal would act on.

    The model reads code we're auditing, so what it writes can't be trusted (ADR-019)."""
    return _UNSAFE.sub("?", _LINE_BREAKS.sub(" ", text))


def finding_lines(result: ScanResult, width: int | None) -> list[str]:
    """One line per kept finding, highest severity first, then by file and line. Lines are
    cut to `width`; `None` (output that isn't a terminal) cuts nothing."""
    kept = by_severity(result.check.kept)
    places = [safe_text(f"{k.file}:{k.matched_line}") for k in kept]
    place_width = max((len(p) for p in places), default=0)
    lines: list[str] = []
    for item, place in zip(kept, places, strict=True):
        finding = item.finding
        line = (
            f"{finding.severity.value.upper():<7} {place:<{place_width}}  "
            f"{finding.category.value:<15} {safe_text(finding.title)}"
        )
        if width is not None and len(line) > width:
            line = line[: max(width - len(_ELLIPSIS), 0)] + _ELLIPSIS
        lines.append(line)
    return lines


def start_line(name: str, settings: ScanSettings) -> str:
    return (
        f"Scanning {name} with {settings.model} (effort {settings.effort}; caps: "
        f"{settings.max_turns} turns, ${settings.max_budget_usd:.2f} est.)..."
    )


def ensure_output_folder(repo: Path) -> Path:
    """Create `<repo>/.auditor/`, ignored by git through its own `.gitignore`, and return the
    runs folder inside it.

    A scanned repo may not be trusted, and could commit a link at any of these names to send
    our writes somewhere else. So `.auditor` and `.auditor/runs` must be real folders (or
    absent), and `.auditor/.gitignore` a real file (or absent); anything else is refused."""
    runs = check_output_folder(repo)
    folder = repo / OUTPUT_DIR
    ignore = folder / ".gitignore"
    if is_link(ignore) or (ignore.exists() and not ignore.is_file()):
        raise OSError(f"{ignore.as_posix()} isn't a file Auditor can trust; use --out.")
    folder.mkdir(exist_ok=True)
    if not ignore.exists():
        # "x" creates the file or fails: it never writes through a link made since the check.
        with ignore.open("x", encoding="utf-8", newline="\n") as file:
            file.write("*\n")
    return runs


def check_output_folder(repo: Path) -> Path:
    """`<repo>/.auditor/runs`, after checking that `.auditor` and `.auditor/runs` are real
    folders or absent, never links (spec 021, ADR-023; reused for reading by spec 025).
    Creates nothing; raises OSError otherwise."""
    folder = repo / OUTPUT_DIR
    runs = folder / "runs"
    for path in (folder, runs):  # The folder first: checking runs through a link would follow it.
        if is_link(path) or (path.exists() and not path.is_dir()):
            raise OSError(f"{path.as_posix()} isn't a folder Auditor can use; use --out.")
    return runs


def is_link(path: Path) -> bool:
    """A symlink, or a Windows junction (which `is_symlink` doesn't report)."""
    return path.is_symlink() or os.path.isjunction(path)


def tolerate_unencodable(stream: TextIO) -> None:
    """Make a text stream write `?` for characters its encoding lacks, rather than raise.

    A Windows console or pipe in cp1252 can't encode every character model text holds (the
    WORD JOINER in the 007 gotcha). Streams that can't be reconfigured are left alone."""
    if isinstance(stream, io.TextIOWrapper):
        stream.reconfigure(errors="replace")


def feedback_label(checker_feedback: bool) -> str:
    """Name the mode either way (spec 013, Q1): saved files outlive the default."""
    return "checker feedback" if checker_feedback else "no checker feedback"


def run_folder(out: Path, name: str, started: datetime) -> Path:
    """runs/<UTC yyyymmdd-HHMM>-<name>, with a numeric suffix if that exists."""
    base = out / f"{started:%Y%m%d-%H%M}-{name}"
    folder, n = base, 1
    while folder.exists():
        n += 1
        folder = base.with_name(f"{base.name}-{n}")
    return folder


def write_run(
    folder: Path,
    result: ScanResult,
    messages: Sequence[Message],
    root: RepoRoot | None = None,
    *,
    links: bool = True,
) -> None:
    """The run folder: result.json, report.md, report.html (spec 022: the code around each
    finding is read from `root`; spec 023: `links=False` leaves out the VS Code links, which
    hold the folder's absolute path), report.sarif (spec 024) and messages.jsonl."""
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "result.json").write_text(result.model_dump_json(indent=2), encoding="utf-8")
    (folder / "report.md").write_text(render_report(result), encoding="utf-8")
    (folder / "report.html").write_text(
        render_html(result, root, summary_lines(result), links=links),
        encoding="utf-8",
        newline="\n",
    )
    (folder / "report.sarif").write_text(sarif_json(result, root), encoding="utf-8", newline="\n")
    with (folder / "messages.jsonl").open("w", encoding="utf-8") as out:
        for message in messages:
            record = {"type": type(message).__name__, **dataclasses.asdict(message)}
            out.write(json.dumps(record, default=str) + "\n")


def summary_lines(result: ScanResult, report: Path | None = None) -> list[str]:
    usage = result.usage
    cached = usage.cache_read_tokens
    total_in = usage.input_tokens + cached + usage.cache_write_tokens
    cost = (
        f"${result.estimated_cost_usd:.4f}" if result.estimated_cost_usd is not None else "unknown"
    )
    minutes, seconds = divmod(int(result.duration_s), 60)
    lines = [
        f"{result.status} in {result.turns} turns, {minutes}m {seconds:02}s"
        + (f" ({result.status_detail})" if result.status_detail else ""),
        f"tokens: {total_in:,} in ({cached:,} cached), {usage.output_tokens:,} out   "
        f"est. cost {cost} ({ESTIMATE_NOTE}; {result.model}, effort {result.effort})",
        f"findings: {len(result.check.kept)} kept, {len(result.check.dropped)} dropped"
        + (f"   report: {report.as_posix()}" if report else ""),
    ]
    if result.checker_feedback:
        lines.append(
            f"checker feedback: {result.dropped_before_feedback} dropped from the first report, "
            "fed back once"
            if result.feedback_given
            else "checker feedback: on, nothing to feed back"
        )
    else:
        lines.append("checker feedback: off")
    # The model name, effort and status detail come from result.json, which `auditor show` may
    # read from a repo that planted it (spec 025), and the status detail can quote an SDK error.
    return [safe_text(line) for line in lines]


def render_report(result: ScanResult) -> str:
    lines = ["# Audit report", ""]
    lines += [f"- {line}" for line in summary_lines(result)]
    lines += ["", "## Findings", ""]
    if not result.check.kept:
        lines.append("None kept.")
    for severity in (Severity.HIGH, Severity.MEDIUM, Severity.LOW):
        kept = [k for k in result.check.kept if k.finding.severity is severity]
        if not kept:
            continue
        lines += [f"### {severity.value.capitalize()}", ""]
        for item in kept:
            finding = item.finding
            place = code_span(clean_text(f"{item.file}:{item.matched_line}", one_line=True))
            lines += [
                f"**{clean_text(finding.title, one_line=True)}** ({finding.category}), {place}",
                "",
                code_block(clean_text(finding.evidence).strip("\n")),
                "",
                clean_text(finding.explanation),
                "",
                f"Fix: {clean_text(finding.suggested_fix)}",
                "",
            ]
    lines += ["## Dropped by the checker", ""]
    if not result.check.dropped:
        lines.append("None.")
    for dropped in result.check.dropped:
        title = dropped.finding.title if dropped.finding else "(invalid finding)"
        lines.append(
            f"- #{dropped.index} {clean_text(title, one_line=True)}: {dropped.reason}. "
            f"{clean_text(dropped.detail, one_line=True)}"
        )
    lines += [
        "",
        "## Run",
        "",
        f"- Tool calls: {', '.join(f'{k} {v}' for k, v in result.tool_calls.items()) or 'none'}",
        f"- Tool errors: {result.tool_errors}; report_findings rejected by the schema: "
        f"{result.report_rejections}",
        f"- Started: {result.started_at}",
        "",
    ]
    return "\n".join(lines)


# auditor eval (spec 006) ------------------------------------------------------------------------


def write_eval(folder: Path, result: EvalResult) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "eval.json").write_text(result.model_dump_json(indent=2), encoding="utf-8")
    (folder / "eval.md").write_text(render_eval(result), encoding="utf-8")


def _num(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.2f}"


def _spread(spread: Spread) -> str:
    if spread.mean is None:
        return "n/a"
    return f"{spread.mean:.2f}  ({_num(spread.low)}-{_num(spread.high)})"


def eval_summary_lines(result: EvalResult) -> list[str]:
    lines: list[str] = []
    for sample in result.samples:
        summary = sample.summary
        if summary is not None:
            usage = summary.usage
            total_in = usage.input_tokens + usage.cache_read_tokens + usage.cache_write_tokens
            cost = (
                f"${summary.estimated_cost_usd:.4f}"
                if summary.estimated_cost_usd is not None
                else "unknown"
            )
            lines += [
                f"{sample.sample}  {summary.runs} runs ({result.mode}, {result.model}, "
                f"{result.effort}, {feedback_label(result.checker_feedback)})",
                f"  recall     {_spread(summary.recall)}    "
                f"precision  {_spread(summary.precision)}",
                *(
                    f"    {difficulty:<9}{_spread(group.recall)}    {len(group.bugs)} bugs"
                    for difficulty, group in summary.recall_by_difficulty.items()
                ),
                f"  decoys hit {sum(summary.decoy_hits.values())}     "
                f"invented dropped {summary.invented_dropped}    "
                f"category agreement {_num(summary.category_agreement)}",
                *(
                    [
                        f"  extras found {sum(summary.extra_hits.values())}     "
                        f"(known real defects, not planted; counted neither way)"
                    ]
                    if summary.extra_hits
                    else []
                ),
                f"  tokens {total_in:,} in, {usage.output_tokens:,} out   est. cost {cost} "
                f"({ESTIMATE_NOTE})",
            ]
        if sample.problem:
            lines.append(f"{sample.sample}  PROBLEM: {sample.problem}")
    return lines


def render_eval(result: EvalResult) -> str:
    lines = [
        "# Eval report",
        "",
        f"- Mode: {result.mode}; model {result.model}, effort {result.effort}, "
        f"{feedback_label(result.checker_feedback)}; "
        f"caps {result.max_turns} turns, ${result.max_budget_usd:.2f} estimated",
        f"- Started: {result.started_at}",
        "",
        "```",
        *eval_summary_lines(result),
        "```",
    ]
    for sample in result.samples:
        lines += ["", f"## {sample.sample}", ""]
        if sample.problem:
            lines += [f"**Problem:** {sample.problem}", ""]
        summary = sample.summary
        if summary is None:
            continue
        lines += ["### Planted bugs: found in k of N runs", ""]
        difficulty_of = {
            bug: str(difficulty)
            for difficulty, group in summary.recall_by_difficulty.items()
            for bug in group.bugs
        }
        if difficulty_of:
            lines += ["| Bug | Difficulty | Found |", "|---|---|---|"]
            lines += [
                f"| {bug} | {difficulty_of[bug]} | {k} of {summary.runs} |"
                for bug, k in summary.bug_hits.items()
            ]
        else:
            lines += ["| Bug | Found |", "|---|---|"]
            lines += [f"| {bug} | {k} of {summary.runs} |" for bug, k in summary.bug_hits.items()]
        lines += ["", "| Decoy | Flagged |", "|---|---|"]
        lines += [f"| {d} | {k} of {summary.runs} |" for d, k in summary.decoy_hits.items()]
        if summary.extra_hits:
            lines += ["", "| Extra | Found |", "|---|---|"]
            lines += [f"| {e} | {k} of {summary.runs} |" for e, k in summary.extra_hits.items()]
        lines += [
            "",
            "### Runs",
            "",
            "| Run | Status | Recall | Precision | Hits | Dup | Decoy | Near | Unlisted | Extra "
            "| Invented dropped | Fed back | Turns | Est. cost | Recording |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
        ]
        for n, run in enumerate(sample.runs, start=1):
            s, r = run.score, run.result
            o = s.outcomes
            cost = f"${r.estimated_cost_usd:.4f}" if r.estimated_cost_usd is not None else "?"
            lines.append(
                f"| {n} | {r.status} | {s.recall:.2f} | {_num(s.precision)} "
                f"| {o[Outcome.HIT]} | {o[Outcome.DUPLICATE]} | {o[Outcome.DECOY]} "
                f"| {o[Outcome.NEAR_MISS]} | {o[Outcome.UNLISTED]} "
                f"| {o.get(Outcome.EXTRA, 0)} | {s.invented_dropped} "
                f"| {r.dropped_before_feedback if r.feedback_given else '-'} "
                f"| {r.turns} | {cost} | {run.recording or ''} |"
            )
        review = [
            (n, f)
            for n, run in enumerate(sample.runs, start=1)
            for f in run.score.findings
            if f.outcome in (Outcome.NEAR_MISS, Outcome.UNLISTED, Outcome.DECOY)
        ]
        lines += ["", "### For review: decoys, near misses and unlisted findings", ""]
        if not review:
            lines.append("None.")
        for n, f in review:
            near = f" (near {f.entry})" if f.outcome is Outcome.NEAR_MISS else ""
            on = f" ({f.entry})" if f.outcome is Outcome.DECOY else ""
            lines.append(
                f"- Run {n}, {f.outcome}{near}{on}: `{f.file}:{f.start}-{f.end}` "
                f"{f.category}, {f.title}"
            )
    lines.append("")
    return "\n".join(lines)
