"""Every committed recording replays, holds no local path, and scores what it scored before.

This is the eval in CI (ADR-006): free and deterministic. A change to the matching rules, the
checker, the sample or the agent shows up here as a diff, or as a stale recording to re-make.

After a deliberate change to scoring, or after adding recordings, regenerate the snapshot:
    PowerShell: $env:UPDATE_SNAPSHOTS=1; uv run pytest tests/test_committed_recordings.py
                (then: Remove-Item env:UPDATE_SNAPSHOTS)
    bash:       UPDATE_SNAPSHOTS=1 uv run pytest tests/test_committed_recordings.py
"""

import json
import os
from pathlib import Path
from typing import cast

import pytest

from auditor.agent.options import Effort, ScanSettings
from auditor.agent.run import run_scan
from auditor.evals.answer_key import AnswerKey, load_answer_key, sample_paths
from auditor.evals.recordings import load, refuse_local_paths, replay_query
from auditor.evals.score import Outcome, score_run
from auditor.findings import ScanResult
from auditor.tools import RepoRoot

REPO = Path(__file__).resolve().parents[1]
RECORDINGS = REPO / "tests" / "recordings"
SNAPSHOT = REPO / "tests" / "snapshots" / "recordings.scores.json"
PATHS = sorted(RECORDINGS.rglob("*.json")) if RECORDINGS.is_dir() else []


def _name(path: Path) -> str:
    return path.relative_to(RECORDINGS).as_posix()


def _sample(path: Path) -> tuple[RepoRoot, AnswerKey]:
    paths = sample_paths(REPO / "samples" / path.relative_to(RECORDINGS).parts[0])
    return RepoRoot(paths.repo), load_answer_key(paths.key)


async def _replay(path: Path) -> tuple[ScanResult, AnswerKey]:
    recording = load(path)
    root, key = _sample(path)
    settings = ScanSettings(
        model=recording.meta.model,
        effort=cast(Effort, recording.meta.effort),
        checker_feedback=recording.meta.checker_feedback,  # spec 008
    )
    run = await run_scan(root, settings, query=replay_query(recording, _name(path)))
    return run.result, key


async def _scores() -> dict[str, dict[str, object]]:
    scores: dict[str, dict[str, object]] = {}
    for path in PATHS:
        result, key = await _replay(path)
        score = score_run(result.check, key)
        scores[_name(path)] = {
            "status": str(result.status),
            "recall": round(score.recall, 4),
            "precision": None if score.precision is None else round(score.precision, 4),
            "bugs_hit": list(score.bugs_hit),
            "decoys_hit": list(score.decoys_hit),
            "extras_hit": list(score.extras_hit),  # spec 015
            "outcomes": {str(k): v for k, v in score.outcomes.items()},
            "invented_dropped": score.invented_dropped,
        }
    return scores


@pytest.mark.parametrize("path", PATHS, ids=[_name(p) for p in PATHS])
def test_a_committed_recording_holds_no_local_path(path: Path) -> None:
    root, _ = _sample(path)
    refuse_local_paths(load(path), root)


@pytest.mark.anyio
async def test_committed_recordings_score_as_pinned() -> None:
    scores = await _scores()
    if os.environ.get("UPDATE_SNAPSHOTS"):
        SNAPSHOT.write_text(json.dumps(scores, indent=2) + "\n", encoding="utf-8", newline="\n")
        pytest.skip("snapshot updated")
    assert scores == json.loads(SNAPSHOT.read_text(encoding="utf-8")), (
        "Replayed scores changed. If that's intended (new recordings, or a deliberate change "
        "to scoring), regenerate the snapshot (see this module's docstring) and commit it."
    )


@pytest.mark.anyio
async def test_known_extras_never_change_recall() -> None:
    """Spec 015: an extra only takes a finding out of precision. Scored with and without the
    key's extras, every recording hits the same bugs, and loses no precision."""
    assert any(_sample(p)[1].extras for p in PATHS), "no sample has extras: nothing is tested"
    for path in PATHS:
        result, key = await _replay(path)
        check = result.check
        with_extras = score_run(check, key)
        without = score_run(check, key.model_copy(update={"extras": ()}))

        assert (with_extras.recall, with_extras.bugs_hit) == (without.recall, without.bugs_hit)
        assert with_extras.outcomes[Outcome.HIT] == without.outcomes[Outcome.HIT]
        if without.precision is not None and with_extras.precision is not None:
            assert with_extras.precision >= without.precision, _name(path)
