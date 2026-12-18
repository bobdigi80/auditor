# 033: Two `also` places: loans B01 and rooms E05
Status: Built (2026-12-18); deviation 1 accepted (see the report). Approved (2026-12-18). Q1: recommendation accepted (both `also` places, including the planted bug's). The key changes to loans and rooms are approved.

## Goal
Credit two findings that name a known defect from its other side. Spec 018 added `also` places for exactly this. Both were found during today's specs and approved in principle (031, decision 2; 032, decision 2).

## Scope
1. **Loans B01** (`lending.py:81`, the fine's off-by-one) gains `also` at **`lending.py:90`**, the `overdue_loans` query. A loan is overdue from the first day after its due date (`due_on < today`), but `overdue_fine` charges nothing for that day. A Haiku `high` run in 032 reported exactly that inconsistency at line 90: "Overdue listing and fine calculation disagree on the first late day".
2. **Rooms E05** (the waitlist promotion hole, `Waitlist.cs` 32–33, `also` 6–10) gains a second `also` at **`Waitlist.cs:39`**, `WaitingFor`'s filter, which picks entries by time alone. A Sonnet `medium` run without feedback (008) reported it there: "Promotion ignores the entry's attendees and conflicts".
3. **Re-scoring (free):** regenerate `recordings.scores.json`, predicted first.
4. Docs: README ("Results so far" if a quoted number moves), PLAN, the report and the journal.

## Out of scope
- Any other key change, the sample code, the scorer, and live runs.
- Regenerating committed results files. The 015, 030 and 031 tables are historical. Where a number in them moves, the report says by how much.

## Design

### The key entries
- `samples/loans/answer_key.toml`, B01: `also = [{ lines = [90, 90], anchor = "WHERE returned_on IS NULL AND due_on < ?" }]`. A substring anchor, as B06's `also` uses, because the line is a quoted SQL string.
- `samples/rooms/answer_key.toml`, E05: `also` gains `{ lines = [39, 39], anchor = "repo.ListWaitlist(roomId).Where(entry => entry.StartUtc >= startUtc && entry.EndUtc <= endUtc);" }`.
- Neither line overlaps another entry. Loans' other `lending.py` entries are B06 (47–48, `also` 64–65), B08 (104–105) and E01 (23–30). Rooms' other `Waitlist.cs` entries are B09 (24–26) and E05's own places.
- The shared integrity tests (`tests/test_samples.py`) already check every `also` place: the anchor is on its line, the checker keeps the quote, and the tools can't reach the key.

### Why these are `also`, not new entries
- Line 90 isn't a second bug. Fixing line 81 (`days_late = (returned_on - due_on).days`) makes the two agree. It's the same defect described from the other end, which is what `also` means for a planted bug.
- Line 39 is where promotion chooses its candidate without regard to the room. It's the same hole as E05. `PromoteInto` books whatever `WaitingFor` returns.

### The predicted re-score
From the replays of every loans and rooms configuration on the current keys, only two findings sit at the new lines:

| Recording | Change | Recall | Precision |
|---|---|---|---|
| `loans/claude-haiku-5-5-fb-20261218-1041-2` | unlisted → hit on B01 | 0.90 → **1.00** | 0.90 → **1.00** |
| `rooms/claude-sonnet-5-5-20261209-1743-1` | unlisted → extra E05 | 0.80 (same) | 0.8889 → **1.00** |

Nothing else should move. For the cells: loans Haiku `high` goes to 0.93 recall and 1.00 precision, and rooms Sonnet `medium` without feedback goes to 0.97 precision.

This is the first key change since 015 that raises recall. It's done in the open: one recording, one bug, with the finding's own words quoted above.

## New dependencies needing approval
None.

| Package | Version | Licence | Why |
|---|---|---|---|
| (none) | | | |

## Live API use and cost
None.

## Acceptance criteria
- [ ] B01 has `also` at `lending.py:90` and E05 has `also` at `Waitlist.cs:39`, each with an anchor on its line, kept by the checker, and with no overlaps.
- [ ] `recordings.scores.json` changes exactly as predicted: the two recordings above, nothing else.
- [ ] The report quotes both findings and gives each affected cell's numbers before and after.
- [ ] ruff, ruff format, pyright strict and the full pytest run pass.

## Test plan
- The existing integrity tests cover the new places.
- Deliberate breaks:
  - (1) move B01's new anchor to line 91: the anchor test fails;
  - (2) widen E05's new place to 24–39, overlapping B09: the key loader refuses it.

## Risks and open questions
- **Q1: do it at all for a planted bug?** `also` on a bug raises recall, so it's the more sensitive of the two. The safeguard is the same as in 018: the place is the same defect, it's quoted, and it applies to every model and every run at once. Here it credits one Haiku run. **Recommend yes,** as decided after 032.
- **Risk: a future wrong finding at line 90 would count as a B01 hit.** For example, "the overdue query should use `<=`". That's the general cost of any `also`, and the line is kept to one.
