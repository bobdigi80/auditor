# Report 030: Both models at high effort on rooms
Spec: `specs/030-rooms-effort.md` · Branch: `spec/030-rooms-effort` · Built 2026-12-18

## Summary
**Where the rules are only implied, `high` effort helps both models, and it costs them precision.** On rooms, with checker feedback:
- **Haiku 5.5:** recall rose from 0.67 to **0.83**. B04 and B07, the two off-by-one comparisons whose intent is implied elsewhere in the code, went from 1 of 3 runs to 3 of 3. It's now close to Sonnet at `medium` (0.87) at about a sixth of the cost.
- **Sonnet 5.5:** recall rose from 0.87 to **0.97**. It found B10, the search tests that never exercise the overlap check, in 2 of 3 runs. No configuration had found B10 before.
- **Precision fell for both:** Haiku from 0.84 to 0.61, and Sonnet from 1.00 to 0.73. At `high`, both models report more. Most of the extra findings are test gaps, the sample's deliberate kind. A handful look like real defects that aren't in the key (see Findings), and Haiku's two "decoy hits" are a real dead-code finding that the scorer matched to a decoy by location.

So 029's "Haiku gains little" was about invoicing, where Haiku had nothing left to find. Here it had room, and `high` used it.

The batch cost **$0.6358 estimated**: Haiku $0.0557 and Sonnet $0.5801. That's inside the spec's expected $0.50–0.80, far under the $3.75 ceiling, and on Ian's subscription, so not charged. No code changed. 915 passed, 10 skipped. 6 recordings added and checked, none stale.

## Added
- 6 recordings in `tests/recordings/rooms/`:
  - `claude-haiku-5-5-fb-20261218-0947-1.json`, `-0948-1` and `-0949-1` (meta: `claude-haiku-5-5`, `high`, feedback on);
  - `claude-sonnet-5-5-fb-20261218-0950-1.json`, `-0951-1` and `-0952-1` (meta: `claude-sonnet-5-5`, `high`, feedback on).
- `recordings.scores.json`: their six entries.
- `docs/results/030-rooms-effort.md`: all four cells (each model at `medium`, replayed, and at `high`, live), bug by bug and extra by extra.

## Changed
- Docs:
  - README "Results so far" gains a rooms-effort bullet, and "Which model?" is updated;
  - PLAN: 030's row, and the two effort backlog items marked done for rooms (loans still open). The `Waitlist` capacity item notes that Sonnet `high` reported it, and a new item covers triaging 030's unlisted findings;
  - the spec status.
- The architecture is unchanged: this spec added recordings and docs only.

## Deviations from spec
None.

## Acceptance criteria
| Criterion | Proved by |
|---|---|
| 3 Haiku `high` and 3 Sonnet `high` recordings committed, checked, each replaying to its live score | the checks below; `test_committed_recordings` (6 new cases), `recordings.scores.json` |
| The two replayed baselines reproduce their committed numbers | Haiku `medium`: 0.67, 440,331 / 33,875 tokens, $0.0361; Sonnet `medium`: 0.87, 165,163 / 13,357, $0.3312. Both exact |
| `docs/results/030-rooms-effort.md` compares all four cells per bug | the file |
| The report answers, for each model, whether `high` helps on rooms and how that compares with invoicing, with the cost per bug found and the limits of 3 runs | Findings, below |
| Every live run's tokens and cost reported; total under $3.75 | the runs table below: $0.6358 |
| ruff, format, pyright strict, full pytest; no existing recording stale | 915 passed, 10 skipped; clean; the snapshot only gained entries |

## Findings
| Rooms, feedback on, 3 runs each | Haiku `medium` | **Haiku `high`** | Sonnet `medium` | **Sonnet `high`** |
|---|---|---|---|---|
| Recall | 0.67 (0.60–0.80) | **0.83 (0.80–0.90)** | 0.87 (0.80–0.90) | **0.97 (0.90–1.00)** |
| Textbook / subtle | 0.67 / 0.67 | 0.78 / 0.86 | 0.89 / 0.86 | 1.00 / 0.95 |
| Precision | 0.84 | 0.61 | 1.00 | 0.73 |
| Decoys hit | 0 | 2 | 0 | 0 |
| B03 / B04 / B07 / B10 found | 0 / 1 / 1 / 0 of 3 | 1 / **3** / **3** / 0 of 3 | 2 / 3 / 3 / 0 of 3 | 3 / 3 / 3 / **2** of 3 |
| Turns a run (mean) | 22.0 | 28.0 | 16.0 | 21.7 |
| Tokens in / out, 3 runs | 440,331 / 33,875 | 474,988 / 57,462 | 165,163 / 13,357 | 306,180 / 24,486 |
| Est. cost, 3 runs | $0.0361 | $0.0557 | $0.3312 | $0.5801 |
| Bugs found, 3 runs | 20 of 30 | 25 of 30 | 26 of 30 | 29 of 30 |
| Est. cost per bug found | $0.0018 | $0.0022 | $0.0127 | $0.0200 |

### Does `high` help each model on rooms?
- **Haiku: yes.** B04 and B07 going from 1 of 3 to 3 of 3, both in the same direction, is about as strong as 3 runs get short of 0 to 3. Recall's ranges barely overlap (0.60–0.80 against 0.80–0.90). B03 (1 of 3) is within noise. It cost 1.5× as much and took 6 more turns a run.
- **Sonnet: yes, more modestly.** B10 going from 0 of 3 to 2 of 3 is a real signal: every one of the 15 other runs on rooms (the 12 at `medium` and Haiku's 3 at `high`) missed it. B03 (2 to 3 of 3) is within noise. It cost 1.75× as much.

### How it compares with invoicing (028, 029)
| Recall, `medium` → `high` | Invoicing (rules written down) | Rooms (rules implied) |
|---|---|---|
| Haiku | 0.93 → 0.97 (within noise) | 0.67 → **0.83** |
| Sonnet | 0.77 → **1.00** | 0.87 → **0.97** |

Each model gains most from `high` where it was weakest at `medium`: Sonnet on invoicing's written rules, and Haiku on rooms' implied ones. At `high`, Sonnet is the strongest configuration on both samples (1.00 and 0.97).

### Is Haiku still the better buy?
Per bug found, Haiku at `high` costs about a ninth of Sonnet at `high` on rooms ($0.0022 against $0.0200), and about a fourteenth on invoicing. It also comes close to Sonnet at `medium` on rooms (0.83 against 0.87) for about a sixth of the cost. Sonnet at `high` buys the last bugs: 29 of 30 here, and the only runs that found B10.

### The precision drop
At `high`, both models report more findings, and the extra ones are mostly outside the key. Over the 3 runs, Haiku reported 14 unlisted findings and 2 decoy "hits", and Sonnet reported 11 unlisted findings:
- **Test gaps: 9 of Haiku's and 9 of Sonnet's.** Each names a test that lets a planted bug through. Examples: the series test checks `Series.Includes`, not `BookSeries`; the cancellation tests never give more than 48 hours' notice; the reminder tests run only in UTC. They're true, and they're the sample's deliberate gaps, like most unlisted findings since 015.
- **Haiku's two decoy hits are a real finding.** Both say `Closures.Covering` is never called, and it isn't (only `IsClosed` is used). The scorer matches decoys by location, so a dead-code finding inside D01's lines (a closed interval that's correct) counts as a decoy hit.
- **Real-looking defects not in the key** (checked against the code, not yet triaged into the key):
  - *`Waitlist` promotion skips the capacity and overlap checks* (Sonnet, 2 of 3). This is the PLAN backlog's known capacity hole.
  - *`ReminderJob.RunAsync`: one failed notification aborts the rest of the run* (Haiku, 3 of 3). `NotifyAsync` is awaited in the loop with no `try`, so an exception for one organiser stops the reminders for every later booking.
  - *`BookingService.Book` ignores closures* (Haiku, 1 of 3). Only `RoomSearch` checks `Closures`, so a closed day can be booked directly.
  - *`Waitlist.Join` validates nothing* (Haiku, 1 of 3). Times aren't checked to be UTC or ordered, unlike `Book`.

If those were triaged into known extras, as in 015, most of the drop would go: they'd count neither way. The test gaps would still count against precision. Changing the key needs your approval, so it's a decision below.

### How strong is it?
Haiku's gain is the clearest result of the three effort specs after Sonnet's on invoicing. Sonnet's gain is smaller, but B10 is new. It's still 3 runs a cell and one sample with implied rules. The precision figures will move if the key gains extras.

### The live runs
Each run used checker feedback, the 40-turn cap and its model's cost cap ($0.25 Haiku, $1.00 Sonnet). None was capped.

| Run | Model | Status | Turns | Time | Tokens (input / cache read / cache write / output) | Est. cost | Fed back | Kept | Recall / precision |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Haiku | completed | 26 | 78 s | 16 / 104,908 / 36,478 / 17,432 | $0.0172 | no | 18 | 0.80 / 0.62 |
| 2 | Haiku | completed | 31 | 88 s | 18 / 162,794 / 41,014 / 21,060 | $0.0205 | no | 17 | 0.80 / 0.57 |
| 3 | Haiku | completed | 27 | 83 s | 14 / 92,447 / 37,299 / 18,970 | $0.0180 | no | 19 | 0.90 / 0.64 |
| 1 | Sonnet | completed | 21 | 40 s | 12 / 57,003 / 26,197 / 5,853 | $0.1692 | no | 16 | 1.00 / 0.71 |
| 2 | Sonnet | completed | 21 | 42 s | 12 / 59,687 / 23,898 / 6,123 | $0.1629 | no | 17 | 1.00 / 0.71 |
| 3 | Sonnet | completed | 23 | 75 s | 16 / 111,455 / 27,900 / 12,510 | $0.2480 | yes (1 would have dropped) | 14 | 0.90 / 0.75 |
| **Total** | | | | about 7 min | | **$0.6358** | | | |

## Review findings (REVIEW_CHECKLIST.md)
- **S7 and P6 (recordings):**
  - a grep of each recording for home-folder paths, user folders, key names, `sk-ant`, and Ian's name and email found 0 matches;
  - gitleaks (commit hook) found no leaks;
  - the public-readiness test passes;
  - the recordings hold only the rooms sample, which was written for this project.
- **P2:** tests replay the recordings; CI has no key.
- **P4:** every run reported tokens and cost, and stayed under its turn and cost caps.
- **Snapshot prediction:** six new entries (189 lines added), nothing else moved, as predicted.
- **Deliberate break:** changing the pinned recall of Sonnet run 3 (`-0952-1`) from 0.9 to 0.5 failed `test_committed_recordings` (1 failed, 49 passed). The original file was restored byte for byte.
- **The replay check:** both baselines reproduced their committed numbers exactly before the comparison used them.
- **Unlisted findings checked by hand:** the four defects above and the `Covering` claim were each read against the sample's code before being called real.

## Risks and concerns
- **Precision is understated** until the unlisted findings are triaged. Anyone quoting 0.61 or 0.73 should say that.
- **The decoy match is by location only.** A correct finding of a different kind, inside a decoy's lines, counts as a false positive. It's happened once here. It's worth knowing, but changing the scorer's rules is a separate decision.
- **Haiku at `high` reads more:** 28 turns a run, up to 31. That's still well under the 40-turn cap.

## Decisions needing approval
**Answered 2026-12-18 (PR #35 merged; "continue", taken as the recommendations):**
1. Yes: triage the unlisted findings as spec 031. The key change itself waits for 031's approval.
2. Haiku's default effort is decided after 031.
3. Next: (a), 031.

1. **Triage 030's unlisted findings into rooms' key as known extras?** This would cover the four defects above, and how to handle the `Covering` finding that lands on D01 (a known extra at those lines, or an `also` place). It's a change to a built sample's answer key, so it needs your approval and its own spec (as 015 was). No live runs: re-scoring is free. **Recommend yes,** as spec 031, before quoting rooms' precision anywhere.
2. **Should Haiku's default effort change to `high`?** On rooms it bought 0.16 recall for about $0.006 more a run. On invoicing it bought nothing measurable. Precision fell, partly for scoring reasons. **Recommend deciding after 031**, when the precision figures are fair. If they hold up, `high` is a cheap default for legacy code.
3. **Next.** (a) 031, the triage (recommended); (b) loans at `high` for both models (textbook bugs; about $0.40 estimated, from loans' `medium` costs of $0.0187 and $0.2005 scaled as here); (c) a non-live backlog item; (d) a pause.

## How to see it working
Free, from the clone:
```
uv run auditor eval rooms --model haiku --effort high
uv run auditor eval rooms --model sonnet --effort high
uv run pytest tests/test_committed_recordings.py
```
The first two replay the recordings and print 0.83 and 0.97 recall, and list the unlisted findings under "For review". `docs/results/030-rooms-effort.md` holds the table.

## Python notes
No code was written for this spec. The checks used a few idioms worth knowing:
- **`tomllib`** (standard library since 3.11) to read the answer key in a one-off script: read-only TOML parsing, opened in binary mode (`open(path, "rb")`), because TOML must be UTF-8. .NET has no TOML in the box; you'd add Tomlyn.
- **`str.index` with a start position** (`t.index('"recall": ', i)`) to find the first match after another: like `string.IndexOf(value, startIndex)`. Unlike `find`, which returns -1, `index` raises `ValueError` when there's no match. That suits a break script that must fail loudly if its target has moved.
- **`open(..., newline="")`** keeps a file's line endings exactly as they are when reading and writing, so a CRLF file stays CRLF. It's the Python equivalent of reading and writing bytes, which is why the break restores byte for byte.
