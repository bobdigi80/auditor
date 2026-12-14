"""Score a scan against an answer key: the matching rules of ADR-011 (spec 006).

Pure functions: kept findings and a key in, scores out. Only findings the checker kept are
scored, so every one has already been found in the code at `matched_line`.
"""

from collections import Counter
from collections.abc import Sequence
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from auditor.checker import WINDOW, evidence_line_count
from auditor.evals.answer_key import AnswerKey, Decoy, Difficulty, Extra, Place, PlantedBug
from auditor.findings import (
    Category,
    CheckResult,
    DropReason,
    ScanResult,
    TokenUsage,
    VerifiedFinding,
)

INVENTED = frozenset(
    {DropReason.EVIDENCE_NOT_FOUND, DropReason.LINE_OUT_OF_RANGE, DropReason.FILE_REJECTED}
)
"""Checker drops that mean the finding was invented or misquoted, not just malformed."""


class Outcome(StrEnum):
    HIT = "hit"
    DUPLICATE = "duplicate"
    DECOY = "decoy"
    NEAR_MISS = "near_miss"
    UNLISTED = "unlisted"
    EXTRA = "extra"
    """At a known extra (spec 015): a real, unplanted defect. Counts neither way."""


FALSE_POSITIVES = frozenset({Outcome.DECOY, Outcome.NEAR_MISS, Outcome.UNLISTED})


class ScoredFinding(BaseModel):
    """One kept finding and what it matched."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    index: int
    """Position among the scan's kept findings, which is the order the model reported them."""
    file: str
    start: int
    end: int
    """The finding's span: matched_line over the evidence's lines."""
    category: Category
    title: str
    outcome: Outcome
    entry: str | None = None
    """The key entry it's at (B06, D01), or for a near miss the nearest bug."""
    category_agrees: bool | None = None
    """For hits only: whether the finding's category is the bug's."""


class RunScore(BaseModel):
    """One scan, scored."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    findings: tuple[ScoredFinding, ...]
    bugs_total: int
    bugs_hit: tuple[str, ...]
    decoys_hit: tuple[str, ...]
    extras_hit: tuple[str, ...] = ()
    """Known extras found (spec 015). Defaulted so eval.json files from before 015 still load."""
    outcomes: dict[Outcome, int]
    recall: float
    precision: float | None
    """None when nothing was kept."""
    category_agreement: float | None
    """Hits in the key's category, out of all hits. None with no hits."""
    dropped: dict[DropReason, int]
    invented_dropped: int


def score_run(check: CheckResult, key: AnswerKey) -> RunScore:
    hit_ids: list[str] = []
    decoy_ids: list[str] = []
    extra_ids: list[str] = []
    scored: list[ScoredFinding] = []

    for index, kept in enumerate(check.kept):
        finding = kept.finding
        start = kept.matched_line
        end = start + evidence_line_count(finding.evidence) - 1
        span = (index, kept, start, end)

        entry = _entry_at(key, kept.file, start, end)
        if isinstance(entry, PlantedBug):
            if entry.id in hit_ids:
                scored.append(_scored(*span, Outcome.DUPLICATE, entry.id))
            else:
                hit_ids.append(entry.id)
                agrees = finding.category is entry.category
                scored.append(_scored(*span, Outcome.HIT, entry.id, agrees))
        elif isinstance(entry, Decoy):
            if entry.id not in decoy_ids:
                decoy_ids.append(entry.id)
            scored.append(_scored(*span, Outcome.DECOY, entry.id))
        elif isinstance(entry, Extra):
            if entry.id not in extra_ids:
                extra_ids.append(entry.id)
            scored.append(_scored(*span, Outcome.EXTRA, entry.id))
        else:
            near = _nearest_bug(key, kept.file, start, end)
            outcome = Outcome.NEAR_MISS if near is not None else Outcome.UNLISTED
            scored.append(_scored(*span, outcome, near))

    outcomes = Counter(s.outcome for s in scored)
    hits = outcomes[Outcome.HIT]
    false_positives = sum(outcomes[o] for o in FALSE_POSITIVES)
    agreeing = sum(1 for s in scored if s.category_agrees)
    dropped = Counter(d.reason for d in check.dropped)
    return RunScore(
        findings=tuple(scored),
        bugs_total=len(key.bugs),
        bugs_hit=tuple(sorted(hit_ids)),
        decoys_hit=tuple(sorted(decoy_ids)),
        extras_hit=tuple(sorted(extra_ids)),
        outcomes={o: outcomes[o] for o in Outcome},
        recall=hits / len(key.bugs),
        precision=hits / (hits + false_positives) if hits + false_positives else None,
        category_agreement=agreeing / hits if hits else None,
        dropped=dict(sorted(dropped.items())),
        invented_dropped=sum(n for reason, n in dropped.items() if reason in INVENTED),
    )


def _scored(
    index: int,
    kept: VerifiedFinding,
    start: int,
    end: int,
    outcome: Outcome,
    entry: str | None = None,
    agrees: bool | None = None,
) -> ScoredFinding:
    return ScoredFinding(
        index=index,
        file=kept.file,
        start=start,
        end=end,
        category=kept.finding.category,
        title=kept.finding.title,
        outcome=outcome,
        entry=entry,
        category_agrees=agrees,
    )


def _overlap(start: int, end: int, place: Place) -> int:
    return min(end, place.end) - max(start, place.start) + 1


type Entry = PlantedBug | Decoy | Extra


def _entry_at(key: AnswerKey, file: str, start: int, end: int) -> Entry | None:
    """The entry the span overlaps most; a tie goes to the overlapped range that starts first.
    Each place is compared in its own file, which an `also` may name (spec 018)."""
    best: tuple[int, int, Entry] | None = None
    for entry in (*key.bugs, *key.decoys, *key.extras):
        for place in entry.locations:
            if place.file != file:
                continue
            overlap = _overlap(start, end, place)
            if overlap <= 0:
                continue
            if best is None or (overlap, -place.start) > (best[0], -best[1]):
                best = (overlap, place.start, entry)
    return best[2] if best is not None else None


def _nearest_bug(key: AnswerKey, file: str, start: int, end: int) -> str | None:
    """The bug within WINDOW lines of the span (any of its locations in that file), nearest
    first."""
    gaps = [
        (place.start - end if end < place.start else start - place.end, bug.id)
        for bug in key.bugs
        for place in bug.locations
        if place.file == file
    ]
    near = sorted(gap for gap in gaps if gap[0] <= WINDOW)
    return near[0][1] if near else None


# Across runs -----------------------------------------------------------------------------------


class Spread(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    mean: float | None
    low: float | None
    high: float | None


class DifficultyRecall(BaseModel):
    """Recall over the bugs of one difficulty (spec 007)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    bugs: tuple[str, ...]
    recall: Spread
    """Per run: this difficulty's bugs hit / its bugs."""


class SampleSummary(BaseModel):
    """N runs of one sample with one setting."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    sample: str
    runs: int
    recall: Spread
    recall_by_difficulty: dict[Difficulty, DifficultyRecall]
    """Empty when the key doesn't mark difficulty."""
    precision: Spread
    category_agreement: float | None
    """Over every hit in every run."""
    bug_hits: dict[str, int]
    """Per bug id, in how many runs it was hit. Every bug is listed, 0 included."""
    decoy_hits: dict[str, int]
    extra_hits: dict[str, int] = {}
    """Per known extra, in how many runs it was found (spec 015). Empty when the key has none."""
    outcomes: dict[Outcome, int]
    statuses: dict[str, int]
    invented_dropped: int
    usage: TokenUsage
    estimated_cost_usd: float | None
    """The sum of the runs' estimates; None if no run had one."""
    mean_duration_s: float | None


def summarise(
    key: AnswerKey, runs: Sequence[tuple[ScanResult, RunScore]], sample: str | None = None
) -> SampleSummary:
    scores = [score for _, score in runs]
    results = [result for result, _ in runs]
    hits = sum(s.outcomes[Outcome.HIT] for s in scores)
    agreeing = sum(1 for s in scores for f in s.findings if f.category_agrees)
    costs = [r.estimated_cost_usd for r in results if r.estimated_cost_usd is not None]
    outcomes: Counter[Outcome] = Counter()
    for score in scores:
        outcomes.update(score.outcomes)
    return SampleSummary(
        sample=sample or key.sample,
        runs=len(runs),
        recall=_spread([s.recall for s in scores]),
        recall_by_difficulty=_by_difficulty(key, scores),
        precision=_spread([s.precision for s in scores if s.precision is not None]),
        category_agreement=agreeing / hits if hits else None,
        bug_hits={bug.id: sum(bug.id in s.bugs_hit for s in scores) for bug in key.bugs},
        decoy_hits={d.id: sum(d.id in s.decoys_hit for s in scores) for d in key.decoys},
        extra_hits={e.id: sum(e.id in s.extras_hit for s in scores) for e in key.extras},
        outcomes={o: outcomes[o] for o in Outcome},
        statuses=dict(sorted(Counter(str(r.status) for r in results).items())),
        invented_dropped=sum(s.invented_dropped for s in scores),
        usage=TokenUsage(
            input_tokens=sum(r.usage.input_tokens for r in results),
            output_tokens=sum(r.usage.output_tokens for r in results),
            cache_read_tokens=sum(r.usage.cache_read_tokens for r in results),
            cache_write_tokens=sum(r.usage.cache_write_tokens for r in results),
        ),
        estimated_cost_usd=sum(costs) if costs else None,
        mean_duration_s=sum(r.duration_s for r in results) / len(results) if results else None,
    )


def _by_difficulty(
    key: AnswerKey, scores: Sequence[RunScore]
) -> dict[Difficulty, DifficultyRecall]:
    groups: dict[Difficulty, DifficultyRecall] = {}
    for difficulty in key.difficulties:
        ids = tuple(bug.id for bug in key.bugs if bug.difficulty is difficulty)
        per_run = [sum(i in s.bugs_hit for i in ids) / len(ids) for s in scores]
        groups[difficulty] = DifficultyRecall(bugs=ids, recall=_spread(per_run))
    return groups


def _spread(values: Sequence[float]) -> Spread:
    if not values:
        return Spread(mean=None, low=None, high=None)
    return Spread(mean=sum(values) / len(values), low=min(values), high=max(values))
