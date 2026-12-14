"""Run the agent over the sample repos, N times each or from recordings, and score it (spec 006).

The CLI's `auditor eval` is a thin shell over run_eval(). Replay is the default: it's free and
deterministic. Live runs use Claude through the SDK, exactly as `auditor scan` does.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from auditor.agent.options import ScanSettings
from auditor.agent.run import QueryFn, ScanRun, run_scan, sdk_query_fn
from auditor.evals.answer_key import AnswerKey, AnswerKeyError, load_answer_key, sample_paths
from auditor.evals.recordings import (
    RECORDINGS_DIR,
    RecordingError,
    from_messages,
    load,
    recordings_for,
    replay_query,
    save,
)
from auditor.evals.score import RunScore, SampleSummary, score_run, summarise
from auditor.findings import ScanResult
from auditor.tools import RepoRoot, ToolError

SAMPLES_DIR = Path("samples")

Mode = Literal["replay", "live"]


class EvalError(ValueError):
    """The eval can't start: an unknown sample, or a key that doesn't load."""


class EvalRun(BaseModel):
    """One scan of one sample, and its score."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    result: ScanResult
    score: RunScore
    recording: str | None = None
    """The recording it was replayed from, or the one it was saved as: POSIX, relative to the
    working directory, or `<sample>/<file>` when it's outside it (spec 017)."""


class SampleEval(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    sample: str
    runs: tuple[EvalRun, ...] = ()
    summary: SampleSummary | None = None
    problem: str = ""
    """Why this sample couldn't be fully scored: no recordings, a stale one, an unsaved one."""


class EvalResult(BaseModel):
    """One `auditor eval`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mode: Mode
    model: str
    effort: str
    max_turns: int
    max_budget_usd: float
    started_at: str
    samples: tuple[SampleEval, ...]
    checker_feedback: bool = False
    """Spec 008. The False default is for eval.json files written before 008, not new runs."""


@dataclass(frozen=True)
class RunDone:
    """Passed to the on_run listener after each scan, for progress and run folders."""

    sample: str
    number: int
    total: int
    run: EvalRun
    scan: ScanRun


RunListener = Callable[[RunDone], None]


def available_samples(base: Path = SAMPLES_DIR) -> list[str]:
    """Every folder under samples/ with an answer key."""
    if not base.is_dir():
        return []
    return sorted(p.name for p in base.iterdir() if sample_paths(p).key.is_file())


async def run_eval(
    samples: Sequence[str],
    settings: ScanSettings,
    *,
    mode: Mode = "replay",
    runs: int = 3,
    record: bool = False,
    samples_dir: Path = SAMPLES_DIR,
    recordings_dir: Path = RECORDINGS_DIR,
    query: QueryFn = sdk_query_fn,
    on_run: RunListener | None = None,
) -> EvalResult:
    started_at = datetime.now(UTC).isoformat(timespec="seconds")
    prepared = [_prepare(name, samples_dir) for name in samples]  # fail before any run starts

    evaluated: list[SampleEval] = []
    for name, root, key in prepared:

        def announce(number: int, total: int, run: EvalRun, scan: ScanRun) -> None:
            if on_run is not None:
                on_run(RunDone(name, number, total, run, scan))  # noqa: B023 - called at once

        if mode == "live":
            done, problem = await _live(
                name, root, key, settings, runs, record, recordings_dir, query, announce
            )
        else:
            done, problem = await _replay(name, root, key, settings, recordings_dir, announce)
        evaluated.append(
            SampleEval(
                sample=name,
                runs=tuple(run for run, _ in done),
                summary=summarise(key, [(r.result, r.score) for r, _ in done], name)
                if done
                else None,
                problem=problem,
            )
        )

    return EvalResult(
        mode=mode,
        model=settings.model,
        effort=settings.effort,
        max_turns=settings.max_turns,
        max_budget_usd=settings.max_budget_usd,
        started_at=started_at,
        samples=tuple(evaluated),
        checker_feedback=settings.checker_feedback,
    )


def _prepare(name: str, samples_dir: Path) -> tuple[str, RepoRoot, AnswerKey]:
    paths = sample_paths(samples_dir / name)
    if not paths.key.is_file():
        known = ", ".join(available_samples(samples_dir)) or "none"
        raise EvalError(f"There's no sample called {name!r}. Samples: {known}.")
    try:
        return name, RepoRoot(paths.repo), load_answer_key(paths.key)
    except (AnswerKeyError, ToolError) as err:
        raise EvalError(f"Sample {name!r}: {err}") from err


Done = list[tuple[EvalRun, ScanRun]]
Announce = Callable[[int, int, EvalRun, ScanRun], None]


async def _live(
    name: str,
    root: RepoRoot,
    key: AnswerKey,
    settings: ScanSettings,
    runs: int,
    record: bool,
    recordings_dir: Path,
    query: QueryFn,
    announce: Announce,
) -> tuple[Done, str]:
    done: Done = []
    problem = ""
    for number in range(1, runs + 1):
        scan = await run_scan(root, settings, query=query)
        saved: str | None = None
        if record:
            try:
                recording = from_messages(scan.messages, sample=name, root=root, settings=settings)
                saved = _label(save(recording, recordings_dir / name), name)
            except RecordingError as err:
                problem = f"A run wasn't recorded: {err}"
        run = EvalRun(result=scan.result, score=score_run(scan.result.check, key), recording=saved)
        done.append((run, scan))
        announce(number, runs, run, scan)
    return done, problem


async def _replay(
    name: str,
    root: RepoRoot,
    key: AnswerKey,
    settings: ScanSettings,
    recordings_dir: Path,
    announce: Announce,
) -> tuple[Done, str]:
    try:
        paths = recordings_for(
            name,
            settings.model,
            settings.effort,
            recordings_dir,
            checker_feedback=settings.checker_feedback,
        )
    except RecordingError as err:
        return [], str(err)
    if not paths:
        return [], (
            f"No recordings of {name} with {settings.model} at effort {settings.effort}"
            + (
                " with checker feedback"
                if settings.checker_feedback
                else " without checker feedback"
            )
            + " "
            f"in {_folder_label(recordings_dir / name, name)}."
        )
    done: Done = []
    for number, path in enumerate(paths, start=1):
        label = _label(path, name)
        try:
            scan = await run_scan(root, settings, query=replay_query(load(path), label))
        except RecordingError as err:
            return done, str(err)
        run = EvalRun(result=scan.result, score=score_run(scan.result.check, key), recording=label)
        done.append((run, scan))
        announce(number, len(paths), run, scan)
    return done, ""


def _relative(path: Path) -> str | None:
    """`path` relative to the working directory as POSIX, or None when it's outside it."""
    try:
        return path.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return None


def _label(path: Path, sample: str) -> str:
    """How a recording is named in output: never an absolute local path (spec 017)."""
    return _relative(path) or f"{sample}/{path.name}"


def _folder_label(folder: Path, sample: str) -> str:
    return _relative(folder) or f"{sample}/ under --recordings-dir"
