"""What a scan leaves behind: result.json, report.md and messages.jsonl in runs/ (spec 005)."""

import dataclasses
import json
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from claude_agent_sdk import Message

from auditor.findings import ScanResult, Severity

ESTIMATE_NOTE = "estimate; no charge on a subscription"


def run_folder(out: Path, repo: Path, started: datetime) -> Path:
    """runs/<UTC yyyymmdd-HHMM>-<repo folder name>, with a numeric suffix if that exists."""
    base = out / f"{started:%Y%m%d-%H%M}-{repo.resolve().name}"
    folder, n = base, 1
    while folder.exists():
        n += 1
        folder = base.with_name(f"{base.name}-{n}")
    return folder


def write_run(folder: Path, result: ScanResult, messages: Sequence[Message]) -> None:
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "result.json").write_text(result.model_dump_json(indent=2), encoding="utf-8")
    (folder / "report.md").write_text(render_report(result), encoding="utf-8")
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
    return lines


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
            lines += [
                f"**{finding.title}** ({finding.category}), `{item.file}:{item.matched_line}`",
                "",
                "```",
                finding.evidence.strip("\n"),
                "```",
                "",
                finding.explanation,
                "",
                f"Fix: {finding.suggested_fix}",
                "",
            ]
    lines += ["## Dropped by the checker", ""]
    if not result.check.dropped:
        lines.append("None.")
    for dropped in result.check.dropped:
        title = dropped.finding.title if dropped.finding else "(invalid finding)"
        lines.append(f"- #{dropped.index} {title}: {dropped.reason}. {dropped.detail}")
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
