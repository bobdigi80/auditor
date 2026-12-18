# 031: Triage 030's unlisted rooms findings into known extras
Status: Built (2026-12-18); the deviation accepted (see the report). Approved (2026-12-18). Q1–Q3: recommendations accepted (leave D01 and backlog category-aware decoys; E07 `low`; E05 one extra with `also`). The key change to rooms is approved.

## Goal
Make rooms' precision fair again. In 030, at `high` effort, both models reported real defects that aren't in rooms' answer key. Each one counted as a false positive, so precision fell to 0.61 for Haiku and 0.73 for Sonnet. Following spec 015's rules (ADR-017), add the proven ones as known extras, then re-score every rooms recording for free and publish the corrected table.

## Scope
1. **Three new extras in `samples/rooms/answer_key.toml`,** each with a proof in `samples/rooms/proofs/ExtraProofs.cs`:

   | Id | Where | Category, severity | The defect | Found in 030 |
   |---|---|---|---|---|
   | E05 | `Waitlist.cs` 32–33 (`PromoteInto` creates the booking), `also` 6–10 (`Join`) | bug, medium | Promotion books the waiting entry directly, skipping every check `Book` makes, and `Join` checks nothing either. A 30-person request is promoted into an 8-seat room, and a non-UTC or back-to-front entry is booked as it is. | Sonnet `high`, 2 of 3 (`Waitlist.cs:32-34`); Haiku `high`, 1 of 3 (`Waitlist.cs:8`) |
   | E06 | `ReminderJob.cs` 20–23 (`await notifier.NotifyAsync(...)`) | error_handling, medium | The reminder loop has no error handling, so one failed notification aborts the run: every later organiser in that hour gets no reminder, and the scheduler won't retry them. | Haiku `high`, 3 of 3 |
   | E07 | `BookingService.cs` 7–9 (`Book`'s signature and `CheckSlot`), `also` 3 (the class declaration) | bug, low | `Book` never consults `Closures`, so a room can be booked on a day the building is shut, although `RoomSearch` won't offer it. | Haiku `high`, 1 of 3 (`BookingService.cs:3`) |

2. **Proofs:** `E05_...`, `E06_...` and `E07_...` in `ExtraProofs.cs`. Each asserts the wrong behaviour, as the existing proofs do, so it passes while the defect is there.
3. **Re-scoring (free):**
   - regenerate `recordings.scores.json`;
   - publish `docs/results/031-rooms-rescored.md`, all six rooms configurations replayed: Haiku and Sonnet at `medium` with and without feedback, and both at `high` with feedback.
4. Docs: README "Results so far" (rooms' precision), the architecture's samples entry (extras count), PLAN, the report and the journal.

## Out of scope
- **The sample's code.** Nothing in `samples/rooms/repo/` changes, so no recording goes stale and nothing is re-recorded.
- **Test-gap findings** (18 in 030, such as "the series test checks `Series.Includes`, not `BookSeries`"). They name tests that let a planted bug through: the sample's deliberate gaps. Spec 015 kept those out of extras, and so does this spec.
- **`also` places on planted bugs, and new planted bugs.** Either would change recall.
- **The scorer's rules,** including how decoys match (see Q1).
- **Haiku's default effort.** That's decided after this spec, on the corrected numbers.

## Design

### Why each is an extra
Each meets spec 015's three tests: it's a real defect, it's proven, and it isn't a planted bug's consequence.
- **E05.** B09 (`Waitlist.cs` 24–26) is about which entry is promoted, and E05 is about what promotion does with it. They don't overlap. The capacity hole was noted in PLAN at 015 but left out of the key, because no run had reported it. 030's runs have.
- **E06.** B06 (`ReminderJob.cs` 15–16) is about the time passed to the query. E06 is the loop below it.
- **E07.** Rooms' intent is implied, not written: `RoomSearch.FindFree` refuses closed days, and `Closures` is documented as "days the building is shut". Booking a shut building is the same intent, broken. It's `low` severity because the main path (search, then book) is safe. E07 doesn't overlap E02 (`BookingService.cs` 17–23) or B08 (36–43).

### Proofs (`samples/rooms/proofs/ExtraProofs.cs`)
- **E05:** an 8-seat room. Ben books 09:00–10:00, and Amira joins the waitlist for the same slot with 30 attendees. Ben cancels. `CancellationResult.PromotedFromWaitlist` is a booking for 30 in the 8-seat room.
- **E06:** a fake `TimeProvider` with a UTC local zone (so B06 doesn't get in the way), two bookings starting within the hour, and a notifier that throws for the first organiser. `RunAsync` throws, and the second organiser was never notified.
- **E07:** `Closures` shuts 25 December. `RoomSearch.FindFree` returns nothing for that day, but `BookingService.Book` for the same slot succeeds.

The proofs build and run in pytest, as the existing ones do, with `--artifacts-path` outside the repo. The shared integrity tests (`tests/test_samples.py`) already cover new extras: anchors on their first line, kept by the checker, out of the tools' reach, and exactly one proof each.

### Re-scoring
- Before regenerating, I'll predict which recordings change. Those are the ones whose unlisted findings overlap E05, E06 or E07. Their `extras_hit`, outcome counts and precision move. Nothing else changes, and every `recall` and `bugs_hit` stays the same (`test_known_extras_never_change_recall`).
- `docs/results/031-rooms-rescored.md` is built with `auditor compare` from six replays (free). The committed results files (008, 015, 030) are historical and stay as they are.

## New dependencies needing approval
None.

| Package | Version | Licence | Why |
|---|---|---|---|
| (none) | | | |

## Live API use and cost
None. Re-scoring replays the committed recordings.

## Acceptance criteria
- [ ] E05, E06 and E07 are in rooms' key, each with an anchor on its first line, kept by the checker, and with no overlap with any other entry.
- [ ] Each has exactly one proof in `ExtraProofs.cs` that passes against the sample as it is.
- [ ] `recordings.scores.json` is regenerated. Only rooms entries change, only in precision, outcome counts and `extras_hit`, as predicted, and no recording's recall or `bugs_hit` changes.
- [ ] `docs/results/031-rooms-rescored.md` shows all six rooms configurations on the new key.
- [ ] The report lists each changed recording's precision before and after.
- [ ] ruff, ruff format, pyright strict and the full pytest run pass, including the C# proofs.

## Test plan
- The existing integrity tests pick up the new extras and proofs.
- Deliberate breaks:
  - (1) move E06's anchor off its first line: the anchor test fails;
  - (2) delete E07's proof: the one-proof-per-extra test fails;
  - (3) make E05's proof assert the right behaviour (capacity respected): the proof fails, showing it really observes the defect.

## Risks and open questions
- **Q1: `Closures.Covering`, the dead code that counts as a decoy hit.** Haiku said twice that `Covering` is never called, and it isn't. The finding sits inside D01's lines (8–11), and decoys match by location, so it scored as a decoy hit.
  - (a) Leave the key as it is: the two hits stay false positives, and the report says why. Add a backlog item for category-aware decoy matching.
  - (b) Narrow D01 to line 8 and add a dead-code extra at 10–11. The catch: `Covering` has the same closed interval as `IsClosed`, so a wrong "off by one" finding at line 11 would then score as a neutral extra instead of a decoy hit. That weakens the decoy.
  - (c) Make decoy matching category-aware now. It's a scorer change with an ADR, and it touches every sample's scores.

  **Recommend (a).** Two findings don't justify weakening a decoy or changing the scorer inside a triage spec. The backlog item keeps the idea.
- **Q2: E07's severity.** `low`, because search already hides closed days, or `medium`, like the other `Book` defects? **Recommend `low`.**
- **Q3: E05 as one extra with an `also`, or two (promotion and join)?** **Recommend one.** It's one hole: `Join` accepts what `Book` would refuse, and `PromoteInto` books it. Either location alone is harmless, and `also` (018) exists for exactly this.
- **Risk: broad extras absorb unrelated findings.** E07's lines include `CheckSlot`'s call, so a finding about something else at lines 7–9 would count as neutral. The lines are kept tight for that reason, and the re-scoring diff will show anything it absorbs.
- **Note: two empty `TestResults/` folders** sit in `samples/rooms/repo/` and `samples/rooms/proofs/`. They're untracked, git doesn't track empty folders, and CI's replays pass, so they've had no effect. I'll find out what creates them during the build and report it. I won't delete anything without asking.
