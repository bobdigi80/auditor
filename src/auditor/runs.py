"""A repo's past runs: find them, read them, list them (spec 025).

Read-only. A run's `result.json` sits inside the scanned repo, so a hostile repo can plant one
(`.auditor/.gitignore` stops accidents, not `git add -f`). Every file is size-capped and
validated against `ScanResult`, linked folders are refused or skipped, and every string from a
file goes through `safe_text` before it's printed.
"""

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from pydantic import ValidationError

from auditor.findings import ScanResult
from auditor.reporting import check_output_folder, is_link, safe_text

RESULT_FILE = "result.json"
MAX_RESULT_BYTES = 10 * 1024 * 1024
LATEST = "latest"


class RunError(Exception):
    """A run that can't be found or read. The message says where Auditor looked."""


@dataclass(frozen=True)
class RunSummary:
    id: str
    folder: Path
    result: ScanResult


def runs_folder(repo: Path, out: Path | None) -> Path:
    """Where a repo's runs are: `out` as given, or `<repo>/.auditor/runs` after checking that
    neither folder is a link (ADR-023). Creates nothing; raises OSError for a link."""
    return out if out is not None else check_output_folder(repo)


def load_result(folder: Path) -> ScanResult | None:
    """The run folder's validated result, or None if it isn't a real folder holding a real,
    small enough, valid `result.json`."""
    path = folder / RESULT_FILE
    try:
        if is_link(folder) or not folder.is_dir() or is_link(path) or not path.is_file():
            return None
        if path.stat().st_size > MAX_RESULT_BYTES:
            return None
        return ScanResult.model_validate_json(path.read_bytes())
    except (OSError, ValidationError, ValueError):
        return None


def list_runs(folder: Path) -> tuple[list[RunSummary], int]:
    """The valid runs in `folder`, newest first, and how many folders were skipped."""
    if not folder.is_dir():
        return [], 0
    runs: list[RunSummary] = []
    skipped = 0
    for child in sorted(folder.iterdir()):
        if not (child.is_dir() or is_link(child)):
            continue  # a stray file isn't a run folder
        result = load_result(child)
        if result is None:
            skipped += 1
        else:
            runs.append(RunSummary(child.name, child, result))
    runs.sort(key=lambda run: (run.result.started_at, run.id), reverse=True)
    return runs, skipped


def find_run(folder: Path, run: str) -> RunSummary:
    """`latest`, a run id (a folder directly inside `folder`), or a path to a run folder."""
    where = folder.as_posix()
    if run == LATEST:
        runs, _ = list_runs(folder)
        if not runs:
            raise RunError(f"No runs in {where}.")
        return runs[0]
    if any(sep in run for sep in "/\\") or ".." in run:
        # Not an id: a path to a run folder, or nothing.
        path = Path(run)
        if not path.is_dir():
            raise RunError(f"{safe_text(run)} isn't a run id in {where} or a run folder.")
        result = load_result(path)
        if result is None:
            raise RunError(f"{safe_text(run)} doesn't hold a valid {RESULT_FILE}.")
        return RunSummary(path.name, path, result)
    candidate = folder / run
    result = load_result(candidate)
    if result is None:
        raise RunError(
            f"No run {safe_text(run)} in {where} with a valid {RESULT_FILE}. "
            "`auditor runs` lists them."
        )
    return RunSummary(run, candidate, result)


def run_lines(runs: list[RunSummary]) -> list[str]:
    """The `auditor runs` table: a header and one line per run, columns sized to fit."""
    header = ["RUN", "STARTED (UTC)", "STATUS", "MODEL", "KEPT", "DROPPED", "EST. COST"]
    rows = [
        [
            safe_text(run.id),
            _started(run.result.started_at),
            safe_text(run.result.status.value),
            safe_text(run.result.model),
            str(len(run.result.check.kept)),
            str(len(run.result.check.dropped)),
            _cost(run.result.estimated_cost_usd),
        ]
        for run in runs
    ]
    widths = [max(len(row[i]) for row in [header, *rows]) for i in range(len(header))]
    numeric = {4, 5, 6}
    return [
        "  ".join(
            cell.rjust(width) if i in numeric else cell.ljust(width)
            for i, (cell, width) in enumerate(zip(row, widths, strict=True))
        ).rstrip()
        for row in [header, *rows]
    ]


def run_records(runs: list[RunSummary]) -> str:
    """`auditor runs --json`: ASCII-only JSON, so nothing from a planted file reaches a
    terminal raw."""
    records = [
        {
            "id": run.id,
            "started_at": run.result.started_at,
            "status": run.result.status.value,
            "model": run.result.model,
            "kept": len(run.result.check.kept),
            "dropped": len(run.result.check.dropped),
            "estimated_cost_usd": run.result.estimated_cost_usd,
        }
        for run in runs
    ]
    return json.dumps(records, indent=2, ensure_ascii=True)


def result_json(result: ScanResult) -> str:
    """`auditor show --json`: the validated result, ASCII-only for the same reason."""
    return json.dumps(result.model_dump(mode="json"), indent=2, ensure_ascii=True)


def _started(started_at: str) -> str:
    try:
        started = datetime.fromisoformat(started_at)
        if started.tzinfo is not None:
            started = started.astimezone(UTC)
        return started.strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return safe_text(started_at)


def _cost(cost: float | None) -> str:
    return "n/a" if cost is None else f"${cost:.4f}"
