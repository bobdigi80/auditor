# 018: `also` locations on known extras
Status: Built (2026-12-14). Approved (2026-12-14). Q1–Q4: recommendations accepted (an optional `file` on `also` locations; bugs and extras only; E02's `also` at line 10; a new `018-rescored.md`).

## Goal
Let a known extra list other places where reporting it is just as correct, as a planted bug's `also` already does (spec 006). The first use is invoicing E02, the lost update. It was reported once at the stale read in `PaymentService.cs`, and today that finding counts against precision as a near miss of B09.

**A gap found while writing this:** E02 sits in `InvoiceRepository.cs`, but its second place is in `PaymentService.cs`. Today `also` is same-file only (`Location` has no `file`), so this spec also has to let an `also` name another file (Q1).

## Scope
- **Schema:**
  - `Extra` gains `also: tuple[Location, ...] = ()`, under the same rules as `PlantedBug`'s.
  - `Location` gains an optional `file`, for `also` entries only. When it's absent, the place is in the entry's own file, so every existing key reads exactly as before.
- **File-aware lookups.** Every place that compares a finding or another entry with an entry's file uses each location's own file instead:
  - `_Entry.overlaps`, the key's no-overlap rule;
  - `score._entry_at`, matching;
  - `score._nearest_bug`, near misses;
  - the sample integrity tests (anchors, the checker keeping each anchor, out of the tools' reach).
- **Invoicing E02** gains `also = [{ file = "src/Invoicing/PaymentService.cs", lines = [10, 10], anchor = "var invoice = Payable(payment.InvoiceId, payment.Amount);" }]` (Q3). Its `found_in` is updated to say the near miss became an `also`.
- **ADR-020:** extras may have `also`, and any `also` may be in another file. It supersedes ADR-017's "no `also`" only. `difficulty` stays bug-only, and decoys stay single-range (Q2).
- **Snapshot:** `UPDATE_SNAPSHOTS=1` re-pins `recordings.scores.json`. The diff must touch only the one recording below.
- **Results:** a new `docs/results/018-rescored.md`, made with `auditor compare` from four replay evals in the scratchpad (free). `015-rescored.md` stays as it is, dated, as ADR-017 says (Q4).
- **Docs:** architecture (answer keys, eval matching), README (if it describes key fields), PLAN (backlog item done), journal and handoff.

## Out of scope
- `also` on decoys (Q2).
- Any change to matching rules (ADR-011): overlap, the largest-overlap rule, the tie-break and `WINDOW` all stay. Only *which file* a range belongs to is now read per range.
- Other extras' or bugs' locations. No other recorded finding is a known entry reported elsewhere (the spec 015 triage).
- The portfolio case study. Its figures are the default (feedback) configuration, which this doesn't move (see Design). Changing it is only on your word.
- Any live run or re-recording.

## Design

### Schema
```python
class Location(BaseModel):
    lines: tuple[LineNumber, LineNumber]
    anchor: str
    file: RepoPath | None = None  # new: only meaningful in `also`


class _Relocatable(_Entry):  # new shared base for PlantedBug and Extra
    also: tuple[Location, ...] = ()
    # locations: own range first, then each `also`, every one with its file filled in
    # validator: the entry's own places don't overlap each other (same file only)
```
- `_Entry.locations` returns `Location`s with `file` always set, filled with the entry's file when the key left it out. Callers then never need to fall back to the entry's file themselves.
- The repo-relative-path rule on `_Entry.file` (`/` only, no `..`, no drive) becomes a shared `RepoPath` type, which `Location.file` uses too.
- `file` on an entry's own `lines` isn't allowed: the entry's `file` is that range's file. A validator rejects a `file` on the main range. Only `also` items may carry one, and the main range is built internally, never read from TOML.
- `PlantedBug` and `Extra` inherit from `_Relocatable`. `Decoy` keeps inheriting `_Entry`, so `also` on a decoy is still rejected (`extra="forbid"`).

### File-aware lookups
| Where | Today | After |
|---|---|---|
| `_Entry.overlaps` | `self.file == other.file and` any ranges overlap | any pair of locations with the same file and overlapping ranges |
| `_Relocatable` own-overlap validator | ranges only (all in one file) | same file and overlapping ranges |
| `score._entry_at` | skip entries whose `file` differs; then each location | each location whose `file` is the finding's |
| `score._nearest_bug` | bugs whose `file` matches; then each location | each bug location whose `file` matches |
| `tests/test_samples.py` | reads each location in `entry.file` | reads each location in `location.file` |

For every existing key, each location's file is its entry's file, so all four give the same answers as today. The unchanged snapshot for every recording except one (below) proves it.

### Where E02's `also` goes, and why not 10–12
`RecordPayment` is lines 10–16 of `PaymentService.cs`. Line 10 reads the invoice outside any transaction (the stale read). Line 12 adds the payment to that stale value. B09 is line 13. Matching gives a finding the entry it overlaps most, and **a tie goes to the range that starts first**. With `also` at 10–12, a B09 report quoting lines 12–13 would overlap each entry by one line, and E02 (starting at 10) would win. That would take a hit away from B09 and change recall. With line 10 alone, lines 11–12 stay as a gap, and only a quote spanning 10–13 could tie.

### What moves
The only recorded finding at E02's new place is in `invoicing/claude-haiku-5-5-20261209-1545-1.json`. Its title is "Concurrent payments can be lost or overpay…". It cites line 12, and its quote starts at line 10, so it matches lines 10–12.

| Recording | Today | After |
|---|---|---|
| that run | 9 hits, 1 near miss, 1 extra (E01); precision 0.90 | 9 hits, 0 near misses, 2 extras (E01, E02); precision 1.00 |
| Haiku invoicing, no feedback (3 runs) | mean precision 0.83 | about 0.87 |
| every other recording | | unchanged |

Recall can't move: `test_known_extras_never_change_recall` scores every recording with and without extras. The B09 hits all quote line 13, so they don't touch line 10. The default configuration (Haiku with feedback, the case study's figures) has no finding at line 10, so it doesn't move either. The build checks both.

## New dependencies needing approval
None.

## Live API use and cost
None. Everything replays committed recordings.

## Acceptance criteria
- [ ] An extra with `also` loads. `locations` returns its own range, then each `also`, each with its file filled in.
- [ ] An `also` with a `file` loads. One without `file` is in the entry's own file, so every existing key loads with identical `locations`.
- [ ] An `also` with a bad `file` (backslash, `..`, absolute, drive) is rejected.
- [ ] Overlap is per file:
  - an `also` overlapping a range in the same file (its own entry or another) is rejected, with the ids named;
  - the same line numbers in a different file are accepted.
- [ ] A decoy with `also` is still rejected. Planted bugs' existing `also` tests pass untouched.
- [ ] A finding at an extra's `also` in another file scores `extra` and adds to `extras_hit`, never to recall or precision. A finding in the entry's main file at the `also`'s line numbers doesn't match it.
- [ ] A near miss is measured against a bug's `also` in the finding's file only.
- [ ] Invoicing E02 has the `also` at `PaymentService.cs:10`, and the sample integrity tests cover it: the anchor is on that file's line 10, a finding quoting it is kept by the checker, and it's out of the tools' reach.
- [ ] The snapshot diff changes only `invoicing/claude-haiku-5-5-20261209-1545-1.json`, with near_miss 1 → 0, extra 1 → 2, precision 0.90 → 1.00 and E02 added to `extras_hit`. Recall and bugs hit are unchanged everywhere.
- [ ] `docs/results/018-rescored.md` exists, and the only row that differs from `015-rescored.md` is Haiku invoicing without feedback (precision and extras).
- [ ] ADR-020 added; architecture, PLAN, journal and handoff updated.
- [ ] pytest, ruff (lint and format) and pyright pass.

## Test plan
Tests first:
- **`tests/test_answer_key.py`:**
  - flip "also on an extra" from rejected to accepted;
  - add cases for `also` with `file`: accepted, a bad path, the same lines in another file accepted, an overlap in the same file rejected;
  - add `file` on the main range rejected;
  - keep "also on a decoy" rejected.
- **`tests/test_score.py`:**
  - a finding at a cross-file `also` scores `extra`;
  - a finding in the main file at the same line numbers doesn't;
  - a near miss against a cross-file bug `also`;
  - a tie case pinning that the earlier range still wins.

The committed-recordings snapshot proves the one change, and the recall guard proves recall didn't move. For the review, two deliberate breaks:
- make `_entry_at` compare `entry.file` again. It must fail the cross-file score tests and the snapshot.
- drop `also` from `Extra`'s `locations`. It must fail the score test and the snapshot.

## Risks and open questions
- **Q1. How `also` reaches another file.** Options:
  - (a) an optional `file` on `Location`, used only by `also`, with the lookups made per location;
  - (b) a separate cross-file field for extras only (e.g. `elsewhere`), leaving `also` same-file;
  - (c) drop this spec: record that the one case is cross-file, and keep the near miss.

  **Recommend (a).** It's one optional field that defaults so every key reads as before, and one rule ("a location knows its file") instead of two kinds of extra place. It applies to bugs' `also` too, which the ADR says.
- **Q2. Which entries get `also`.** Options:
  - (a) bugs and extras, through a shared base;
  - (b) every entry, decoys included.

  **Recommend (a).** No decoy has needed a second place, and a decoy's `also` would widen what counts against precision. That's a judgement worth its own case when one appears.
- **Q3. E02's `also` range.** Options:
  - (a) line 10, the stale read;
  - (b) lines 10–12, the read through the stale sum.

  **Recommend (a).** (b) touches B09 at line 13, so a two-line B09 quote of 12–13 would tie, and the tie-break would give it to E02 (see Design). Both match the recorded finding.
- **Q4. Results file.** Options:
  - (a) a new `docs/results/018-rescored.md`;
  - (b) regenerate `015-rescored.md` in place.

  **Recommend (a).** ADR-017 keeps dated results as they were, and re-scored ones are new files.
- **Risk: a cross-file `also` is easy to over-use.** Every place it lists stops counting against precision. ADR-017's guard still holds: an extra (and its places) needs a proof, and `found_in` must name the run where each place came to light.
