# Report 031: Triage 030's unlisted rooms findings into known extras
Spec: `specs/031-rooms-triage.md` · Branch: `spec/031-rooms-triage` · Built 2026-12-18

## Summary
Rooms' answer key gains three known extras, each a real defect proved by a C# test:
- **E05:** waitlist promotion skips every check `Book` makes;
- **E06:** one failed reminder aborts the rest;
- **E07:** `Book` ignores building closures.

Re-scoring every recording (free) changed exactly the 5 recordings I predicted. All of them are 030 `high` runs. Only precision, the outcome counts and `extras_hit` moved, and no recording's recall or bugs hit changed.

Rooms' precision at `high` is now **0.70 for Haiku** (was 0.61) and **0.76 for Sonnet** (was 0.73). The `medium` cells don't move, because no `medium` run found these defects. **Every false positive left in the two `high` cells is either a true test gap (9 for each model) or Haiku's correct "`Closures.Covering` is never called" (2), which lands on decoy D01's lines.** None of them is wrong about the code.

No live runs. No change to the sample's code, so nothing went stale. 925 passed, 10 skipped.

## Added
- `samples/rooms/answer_key.toml`:
  - **E05** `Waitlist.cs` 32–33, `also` 6–10 (`Join`); bug, medium.
  - **E06** `ReminderJob.cs` 20–23; error_handling, medium.
  - **E07** `BookingService.cs` 7–9, `also` 3; bug, low.
- `samples/rooms/proofs/ExtraProofs.cs`: three proofs, plus a fixed `Clock` and a `FailsFor` notifier.
  - `E05_a_waitlist_entry_too_big_for_the_room_is_promoted_into_it`: 30 attendees are promoted into an 8-seat room.
  - `E06_one_failed_reminder_stops_the_reminders_after_it`: the run throws, and Ben is never reminded.
  - `E07_a_room_can_be_booked_on_a_day_the_building_is_shut`: search offers nothing on Christmas Day, yet `Book` succeeds.
- `docs/results/031-rooms-rescored.md`: all six rooms configurations on the new key.

## Changed
- `tests/snapshots/recordings.scores.json`: 5 entries re-scored (below).
- `tests/test_sample_rooms.py`: the pinned list of extra ids now runs to E07.
- Docs:
  - README "Results so far": rooms' precision and what remains;
  - architecture: rooms' entry now has 7 known extras;
  - PLAN: 031's row, the triage item marked done, and two new items (category-aware decoy matching, and a possible `also` for E05 at `Waitlist.cs:39`);
  - the spec status.

## Deviations from spec
1. **`tests/test_sample_rooms.py` changed.** The spec didn't list it, but it pins rooms' extra ids, so adding extras has to update it, as 015 did when it wrote the test. It's a correction to the spec's list of files, not a change of plan.

## Acceptance criteria
| Criterion | Proved by |
|---|---|
| E05–E07 in the key: anchors on their first line, kept by the checker, no overlaps | `tests/test_samples.py` (anchor and checker checks over every entry, `also` places included); the key loader refuses overlapping places (`answer_key.py`), and the key loads; break 1 |
| Each has exactly one proof that passes against the sample as it is | `dotnet test` on the proofs: 17 total, 15 passed, 2 skipped (`n/a:`, as before); `test_samples.py`'s one-proof-per-entry check; breaks 2 and 3 |
| Snapshot regenerated; only rooms entries, only precision, outcomes and `extras_hit`, as predicted; no recall or `bugs_hit` change | the diff below, compared with the prediction; `test_known_extras_never_change_recall` |
| `docs/results/031-rooms-rescored.md` shows all six configurations | the file |
| Each changed recording's precision before and after | the table below |
| ruff, format, pyright strict, full pytest including the C# proofs | 925 passed, 10 skipped; clean |

## Findings

### The re-score
Predicted before regenerating, from the six replays' unlisted findings on the old key: Haiku `high` runs 1–3 and Sonnet `high` runs 1–2, with the precisions below. The regenerated snapshot matched to the fourth decimal.

| Recording | Precision before → after | Extras before → after | Unlisted before → after |
|---|---|---|---|
| `claude-haiku-5-5-fb-20261218-0947-1` | 0.6154 → 0.7273 | E01–E04 → + E05, E06 | 4 → 2 |
| `claude-haiku-5-5-fb-20261218-0948-1` | 0.5714 → 0.6667 | E01–E03 → + E06, E07 | 6 → 4 |
| `claude-haiku-5-5-fb-20261218-0949-1` | 0.6429 → 0.6923 | E01–E03 → + E06 | 4 → 3 |
| `claude-sonnet-5-5-fb-20261218-0950-1` | 0.7143 → 0.7692 | E01, E02 → + E05 | 4 → 3 |
| `claude-sonnet-5-5-fb-20261218-0951-1` | 0.7143 → 0.7692 | E01, E03, E04 → + E05 | 4 → 3 |

### Rooms on the new key (`docs/results/031-rooms-rescored.md`)
| Configuration | Recall | Precision (was) | E05 / E06 / E07 found |
|---|---|---|---|
| Haiku `medium` | 0.60 | 0.82 | 0 / 0 / 0 of 3 |
| Haiku `medium` + feedback | 0.67 | 0.84 | 0 / 0 / 0 of 3 |
| Haiku `high` + feedback | 0.83 | **0.70** (0.61) | 1 / **3** / 1 of 3 |
| Sonnet `medium` | 0.83 | 0.93 | 0 / 0 / 0 of 3 |
| Sonnet `medium` + feedback | 0.87 | 1.00 | 0 / 0 / 0 of 3 |
| Sonnet `high` + feedback | 0.97 | **0.76** (0.73) | **2** / 0 / 0 of 3 |

- **Only `high` runs found the new extras.** That fits 030's reading: at `high`, both models look further, into code the planted bugs don't touch.
- **What's left at `high` is defensible.** Haiku's remaining 9 unlisted findings and Sonnet's 9 are all test gaps that name a test letting a planted bug through. Examples: the series test checks `Series.Includes` rather than `BookSeries`; the cancellation tests never give more than 48 hours' notice; the reminder tests run only in UTC. Haiku's 2 decoy hits are the correct `Covering` finding (Q1). In both `high` cells, nothing kept is wrong about the code. Precision is counting deliberate gaps in the sample's tests, plus one scoring rule.
- **One more report of E05 sits outside its lines.** In a Sonnet `medium` run without feedback (008), the promotion hole was cited at `Waitlist.cs:39` (`WaitingFor`). As approved, E05 doesn't cover line 39, so the finding stays unlisted. It's a PLAN item and a decision below.

### The `TestResults/` folders
Both empty folders date from 2026-12-09, when spec 012's sample was built, and neither this build nor the pytest run recreated them. Git doesn't track empty folders, and with nothing in them, a scan has nothing to read there. They're leftovers, harmless, and I've left them alone. Deleting them is your call.

## Review findings (REVIEW_CHECKLIST.md)
- **Key change approved:** spec 031's approval covers rooms' key (CLAUDE.md, "ask me before changing the answer key"). The one finding outside the approved lines (line 39) was left out and raised below, not added.
- **Extras can't raise recall:** `test_known_extras_never_change_recall` passes, and the diff shows `bugs_hit` unchanged on all 5 recordings.
- **Proofs observe the defect:** break 3 shows E05's proof fails when it asserts the correct behaviour.
- **C# built outside the repo:** `dotnet test --artifacts-path <scratchpad>`, run from the proofs folder (its `global.json` selects Microsoft Testing Platform; running it from the repo root fails with the VSTest error). No `bin/` or `obj/` landed in the sample.
- **Deliberate breaks** (`breaks.py` in the session scratchpad, each restoring the original bytes):
  - (1) E06's anchor moved off its first line: the anchor test fails (1 failed, 129 passed);
  - (2) E07's proof deleted: the one-proof-per-entry test fails (1 failed, 129 passed);
  - (3) E05's proof asserting capacity is respected: the proof fails.
- **P2:** no model calls; the replays use committed recordings.

## Risks and concerns
- **Extras match by location, like decoys.** A wrong finding inside E05's, E06's or E07's lines would now score as a neutral extra. The lines are tight, and the re-score diff absorbed only the 8 findings predicted, but it's the same location-only rule that Q1 is about.
- **Precision still counts test gaps.** 015 decided they're deliberate and not extras. That's right for the key, but it means rooms' precision at `high` mostly measures how keen a model is to point out untested code.

## Decisions needing approval
**Answered 2026-12-18 (PR #36 merged):**
1. The deviation is accepted.
2. Yes: an `also` for E05 at `Waitlist.cs:39`, in the next key change.
3. Haiku's default effort switches to `high`, as its own spec.
4. Next: (a), the default-effort spec (032).

1. **Accept the deviation** (the rooms key-shape test changed)? **Recommend yes.**
2. **An `also` for E05 at `Waitlist.cs:39`?** It would turn one 008 finding from unlisted into an extra and change one recording's precision. **Recommend yes, but not alone:** fold it into the next key change rather than a spec of its own.
3. **Haiku's default effort (deferred from 029 and 030).** On the fair numbers: on rooms, `high` buys 0.16 recall (0.67 → 0.83) for 0.14 precision (0.84 → 0.70), where every lost point is a test gap or a correct finding, for about $0.0065 more a scan. On invoicing it bought nothing measurable. **Recommend switching the default to `high`.** Legacy code mostly has implied rules, the extra findings are true, and the cost is under a cent a scan. It's a small change to `ScanSettings` and the CLI defaults, as its own spec, with no recordings going stale. Recordings are keyed by their own effort, but each sample's default replay would then need `high` recordings. Invoicing and rooms have them; loans doesn't, which the spec would handle.
4. **Next.** (a) That default-effort spec (recommended if 3 is yes); (b) loans at `high` for both models (about $0.40), which would also give loans `high` recordings; (c) category-aware decoy matching; (d) a pause.

## How to see it working
Free, from the clone:
```
uv run auditor eval rooms --model haiku --effort high
uv run auditor eval rooms --model sonnet --effort high
cd samples/rooms/proofs && dotnet test --artifacts-path <a folder outside the repo>
```
The replays print precision 0.70 and 0.76, and list E05–E07 under the extras. The proofs run 17 tests, 15 passing and 2 skipped.

## Python notes
- **`subprocess.run([...], capture_output=True)` and `.stdout.decode("utf-8", errors="replace")`:** the break script runs pytest and `dotnet test` and reads their output, like `Process.Start` with redirected output in .NET. Decoding with `errors="replace"` stops a stray cp1252 byte in a Windows tool's output from crashing the script.
- **`try` / `finally` around a deliberate break:** it writes the original bytes back whatever happens, like C#'s `try`/`finally`. `Path.read_bytes()` and `write_bytes()` keep line endings exactly, which text mode on Windows wouldn't.
- **`git show HEAD:<path>` piped into `json.loads`** compared the old snapshot with the new one, entry by entry, without checking the old file out. A dict comprehension (`{k: (old[k], new[k]) for k in ... if ...}`) listed only what changed. It reads like LINQ's `Where` and `ToDictionary` in one expression.
