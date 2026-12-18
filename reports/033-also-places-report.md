# Report 033: Two `also` places: loans B01 and rooms E05
Spec: `specs/033-also-places.md` · Branch: `spec/033-also-places` · Built 2026-12-18

## Summary
Two findings that named a known defect from its other side are now credited:
- **Loans B01** (the fine's off-by-one, `lending.py:81`) gains an `also` place at `lending.py:90`, the overdue query that counts the first late day.
- **Rooms E05** (the waitlist promotion hole) gains one at `Waitlist.cs:39`, `WaitingFor`'s filter, which picks the entry by time alone.

Re-scoring every recording (free) changed exactly the two recordings predicted, by exactly the predicted amounts. No live runs, no sample code changed, nothing stale. 933 passed, 10 skipped.

## Added
- `samples/loans/answer_key.toml`, B01: `also = [{ lines = [90, 90], anchor = "WHERE returned_on IS NULL AND due_on < ?" }]`, with a comment naming the spec.
- `samples/rooms/answer_key.toml`, E05: a second `also` at `[39, 39]`, anchored on the `ListWaitlist(...).Where(...)` line.

## Changed
- `tests/snapshots/recordings.scores.json`: 2 entries re-scored (below).
- Docs: PLAN (033's row, and both backlog items marked done) and the spec status. README unchanged: none of its quoted numbers moved.

## Deviations from spec
1. **Break 2 used lines 24–26, not 24–39.** As written, 24–39 also covers E05's own range (32–33). The key loader refused it on that rule ("E05's `also` ranges overlap each other or its own range") before reaching the check the break was meant to show. 24–26 overlaps B09 only, and the loader refused it with "B09 and E05 overlap in src/Rooms/Waitlist.cs; a finding must match at most one entry". Both refusals are reported below.

## Acceptance criteria
| Criterion | Proved by |
|---|---|
| Both places in the keys, anchored, kept by the checker, no overlaps | `tests/test_samples.py` (134 passed, 4 new place cases); the keys load; breaks 1 and 2 |
| `recordings.scores.json` changes exactly as predicted | the table below, against the spec's prediction |
| Both findings quoted; each affected cell before and after | Findings, below |
| ruff, format, pyright strict, full pytest | 933 passed, 10 skipped; clean |

## Findings
| Recording | The finding | Recall | Precision |
|---|---|---|---|
| `loans/claude-haiku-5-5-fb-20261218-1041-2` (032) | `lending.py:90`, bug: "Overdue listing and fine calculation disagree on the first late day" | 0.90 → **1.00** (B01) | 0.90 → **1.00** |
| `rooms/claude-sonnet-5-5-20261209-1743-1` (008) | `Waitlist.cs:39`, bug: "Promotion ignores the entry's attendees and conflicts" | 0.80 (same) | 0.8889 → **1.00** (E05) |

The affected cells:
- **Loans, Haiku `high` with feedback:** recall 0.90 → **0.93**, precision 0.97 → **1.00**. 032's report and ADR-027 quote 0.90, which was right on the key at the time.
- **Rooms, Sonnet `medium` without feedback:** precision 0.93 → **0.97**, recall unchanged at 0.83. The committed results tables (015, 030, 031) keep their historical numbers.

The B01 credit raises a recording's recall, the more sensitive direction for a key change (015's extras and 018's `also` on extras never moved recall). It's one run and one bug, and it can be checked against the quote above. Haiku still hasn't found B01 at line 81 in any run.

## Review findings (REVIEW_CHECKLIST.md)
- **Key change approved:** spec 033's approval covers both keys (CLAUDE.md, "ask me before changing the answer key").
- **Prediction before regeneration:** the spec named the two recordings and their numbers. The regenerated snapshot matched them, and no other entry moved.
- **Deliberate breaks** (`breaks.py` in the session scratchpad, each restoring the original bytes):
  - (1) B01's new place moved to line 91: the anchor test fails ("anchor ... isn't on line 91 of loans/lending.py");
  - (2) E05's new place at 24–26: the key loader refuses the overlap with B09. At 24–39, it refuses on the overlap with E05's own range first (deviation 1).
- **P2:** no model calls.

## Risks and concerns
- **A wrong finding at either line would now count as a hit or an extra.** For example, "the overdue query should use `<=`" would credit B01. That's the general cost of an `also`, and each place is a single line.

## Decisions needing approval
**Answered 2026-12-18 (PR #38 open):**
1. Deviation 1 is accepted.
2. Next: (a), a pause and handoff.

1. **Accept deviation 1?** **Recommend yes.** It tests the overlap the spec meant to test.
2. **Next.** (a) Pause and hand off (recommended: a full day, six specs). (b) Sonnet at `high` on loans (about $0.35), the last effort cell. (c) Category-aware decoy matching.

## How to see it working
```
uv run auditor eval loans --model haiku --effort high
uv run auditor eval rooms --model sonnet --effort medium --no-checker-feedback
uv run pytest tests/test_samples.py tests/test_committed_recordings.py
```
The replays print 0.93 recall and 1.00 precision, and 0.97 precision. Each lists the credited finding as a hit or an extra, not under "For review".

## Python notes
- **TOML arrays of inline tables over several lines:** `also = [ {...}, {...}, ]` with a comment inside. TOML 1.0 allows newlines and comments inside arrays, but not inside an inline table, so each `{ ... }` stays on one line. Python's `tomllib` reads it as a list of dicts. The nearest .NET equivalent is a JSON array of objects in `appsettings.json`.
- **`bytes.count(old) == 1` before `replace`** in the break script guards against a break that silently changes nothing, or several things. It's the same idea as the "each old string occurs exactly once" rule the Edit tool uses.
- **Pydantic `model_validator` errors as the safety net:** the overlap rules live in the `AnswerKey` model's validators, so a bad key fails as soon as it loads. That gives one place for the rules, like validation in a C# record's constructor rather than in every caller.
