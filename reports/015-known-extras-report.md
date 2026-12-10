# 015: Known extras in answer keys — report
Spec: `specs/015-known-extras.md` (approved 2026-12-10; Q1–Q4 recommendations accepted). Branch: `spec/015-known-extras`.

## Summary
- Answer keys gain a third kind of entry, `[[extra]]` (`E01`…): a real defect nobody planted, with a proof that it's real. A finding at one counts neither for nor against precision, and never towards recall (ADR-017).
- **All 67 false positives** in the 36 committed recordings were triaged:
  - **38 are 7 real defects,** now known extras;
  - 23 are deliberate test gaps;
  - 5 are wrong;
  - 1 is a real defect reported where its extra isn't, so it stays a near miss.
- **D03 retired** (Q1 a): invoicing's third decoy is now extra E01. No sample code changed, so nothing was re-recorded.
- **Recall is unchanged in all 36 recordings.** A new test pins this: each recording is scored with and without its key's extras.
- With feedback, precision is now Haiku 1.00 / 0.88 / 0.84 and Sonnet 1.00 / 0.88 / 1.00 (loans / invoicing / rooms). Under 008 it was 1.00 / 0.85 / 0.64 and 0.95 / 0.79 / 0.84.
- **No live runs, no usage.** Everything was re-scored from replays.
- **Checks:** 561 tests pass. 6 are skipped: the 5 symlink tests this machine can't run, and the loans E01 race proof, which is skipped by design. ruff, ruff format and pyright strict are clean.

## Added
- `Extra` in `evals/answer_key.py`: `id` (`^E\d{2}$`), `file`, `lines`, `anchor`, `description`, `category`, `severity` and `found_in`. `AnswerKey.extras` maps to `[[extra]]` in TOML. Overlap and unique-id rules apply across bugs, decoys and extras.
- `Outcome.EXTRA`, `RunScore.extras_hit` and `SampleSummary.extra_hits` (k of N). Both new fields default to empty, so `eval.json` files from before 015 still load.
- Output:
  - `eval.md` gets an Extra column in the runs table on every key, plus an "Extra | Found" table when the key has extras.
  - The CLI summary gets an "extras found" line when the key has extras.
  - `auditor compare` gets an Extras column, plus a "known extras found in k of N runs" grid for samples whose key has extras.
- Proofs:
  - `samples/invoicing/proofs/ExtraProofs.cs`: E01 runs; E02 is skipped (`n/a:`, a race).
  - `samples/rooms/proofs/ExtraProofs.cs`: E01, E03 and E04 run; E02 is skipped (a race).
  - `tests/test_extras_loans.py`: E01 is skipped (a race).
- Keys: invoicing E01–E02 (D03 removed), rooms E01–E04, loans E01.
- `tests/test_committed_recordings.py::test_known_extras_never_change_recall`.
- `docs/results/015-rescored.md`, written by `auditor compare` from replays of all four configurations.
- ADR-017.

## Changed
- `score_run` matches extras alongside bugs and decoys, with the same largest-overlap rule (ADR-011). Near misses stay defined against planted bugs only.
- `tests/test_samples.py` checks extras the same way as other entries:
  - anchors, the checker and out-of-reach checks cover extras;
  - the proofs check counts bug and extra ids;
  - a new check requires one `test_Enn_` per extra in a Python sample, with `n/a:` skip reasons.
- The sample shape tests pin the new entries: invoicing D01–D02 and E01–E02, rooms E01–E04, loans E01.
- `tests/snapshots/recordings.scores.json` gains an `extras_hit` field and an `extra` outcome count, and is re-scored. Precision rises in 23 recordings; recall and `bugs_hit` don't change in any.
- `tests/test_eval.py`: the loans summary has one more line, "extras found 0".
- Docs: README ("Results so far" re-scored, as Q4 decided; how the eval scores; the samples and their proofs), architecture, PLAN, journal and handoff.

## Triage of all 67 false positives
Grouped by the problem each finding reports. H and S count findings from Haiku and Sonnet, across both feedback modes.

| # | Sample | Problem reported | Where | Findings | Judgement | Now |
|---|---|---|---|---|---|---|
| 1 | invoicing | A `NET` code too big for an `int` throws `OverflowException`, which the `FormatException` catch misses. The README says unreadable codes mean net 30. | `PaymentTerms.cs:24` (5), D03 at `:27` (3) | 8 (H2, S6) | **Real defect** | **E01** (`E01_a_terms_code_too_big_for_an_int_throws_instead_of_meaning_net_30`) |
| 2 | invoicing | Lost update: the balance is read outside the transaction, and `SaveReceipt` writes an absolute `amount_paid`. | `InvoiceRepository.cs:136` (1) | 1 (H1) | **Real defect** (a race) | **E02** (skipped, `n/a:`) |
| 3 | invoicing | The same lost update, reported where the stale read happens. | `PaymentService.cs:10-12` | 1 (H1) | Real defect, at another place | Stays a near miss of B09. Extras have no `also` (decision 2). |
| 4 | invoicing | The balance sort casts money text to `REAL`, so it "can misorder near-equal balances". | `InvoiceRepository.cs:85` | 2 (S2) | Wrong. A double holds two-decimal amounts exactly enough that distinct balances can't swap order. | Unlisted |
| 5 | invoicing | `Terms.EndOfFollowingMonth` "may not" match the switch. | `PaymentTerms.cs:15` | 1 (S1) | Wrong. It's `(EndOfMonth, 0)`, and the model itself said "verify". | Unlisted |
| 6 | invoicing | `IsOverdue` operator precedence is "unclear". | `PaymentTerms.cs:42` | 1 (S1) | Wrong (style). It parses as intended, and the model said "this probably works". | Unlisted |
| 7 | invoicing | No test of paying an invoice off in parts (B09's gap). | `PaymentServiceTests.cs:31-49` | 5 (H3, S2) | Test gap (by design) | Unlisted |
| 8 | invoicing | The payment tests don't cover injection, and general coverage gaps. | `PaymentServiceTests.cs:72` | 2 (S2) | Test gap (by design) | Unlisted |
| 9 | invoicing | The end-of-month tests omit December (B08's gap). | `PaymentTermsTests.cs:36` | 3 (H2, S1) | Test gap (by design) | Unlisted |
| 10 | invoicing | The discount test checks only the net (B06's gap). | `PricingTests.cs:37-41` | 4 (H4) | Test gap (by design) | 2 near misses of B10, 2 unlisted |
| 11 | loans | `borrow` checks the copies available and then inserts, with no transaction. | `lending.py:23` | 2 (S2) | **Real defect** (a race) | **E01** (skipped, `n/a:`) |
| 12 | rooms | The 20 MB limit is skipped for a stream that can't seek. | `Attachments.cs:12` | 10 (H5, S5) | **Real defect** | **E01** (`E01_a_file_over_the_limit_is_saved_when_the_stream_cannot_seek`) |
| 13 | rooms | The overlap check and the insert aren't atomic, so a room can be double-booked. | `BookingService.cs:17-20` | 5 (H2, S3) | **Real defect** (a race) | **E02** (skipped, `n/a:`) |
| 14 | rooms | `BookSeries` isn't atomic: a conflict partway through leaves the earlier weeks booked. | `BookingService.cs:29-31` | 8 (H5, S3) | **Real defect** | **E03** (`E03_a_series_that_fails_partway_leaves_its_earlier_meetings_booked`) |
| 15 | rooms | Free-room search misses a booking just after midnight. | `RoomSearch.cs:13-14` | 4 (H3, S1) | **Real defect** | **E04** (`E04_a_room_booked_just_after_midnight_is_offered_for_a_slot_running_past_it`) |
| 16 | rooms | Waitlist promotion "ignores conflicts and attendees". | `Waitlist.cs:39` | 1 (S1) | Wrong. A promoted entry lies inside the freed slot, which had no other bookings. (The capacity hole is real, but the finding doesn't argue it; see the backlog.) | Unlisted |
| 17 | rooms | Test gaps: free cancellation, waitlist order, and a last-date test (the B05, B09 and B07 gaps). | `CancellationTests.cs:12, 24, 36`, `BookingTests.cs:75` | 9 (H8, S1) | Test gap (by design) | Unlisted |

Totals:

| Judgement | Groups | Findings |
|---|---|---|
| Real defect, now an extra (invoicing 2, rooms 4, loans 1) | 7 | 38 |
| The same defect as E02, reported elsewhere: stays a near miss | 1 | 1 |
| Test gap (by design) | 5 | 23 |
| Wrong | 4 | 5 |
| **Total** | 17 | **67** |

None of the findings were duplicate wordings: the checker and scoring already handle repeats within a run.

**Every extra was checked by breaking it on purpose.** I fixed each runnable defect for a moment and watched its proof fail:
- invoicing E01: catch `OverflowException` too;
- rooms E01: reject streams that can't seek;
- rooms E04: search to the end of the slot's last day.

Each fix was undone with a reverse edit, and `git status` showed the samples clean afterwards. A fix for rooms E03 would leave no booking behind, so `Assert.Single` fails; I checked that by reading the proof, not by running it.

## Precision before and after
Scored from the committed recordings. Recall is the same in every row (checked against `main`'s snapshot: 36 of 36 unchanged).

| Recording | Recall | Precision before | Precision after | Extras found | Decoys before | Decoys after |
|---|---|---|---|---|---|---|
| `invoicing/claude-haiku-5-5-20261209-1545-1.json` | 0.90 | 0.82 | 0.90 | E01 | - | - |
| `invoicing/claude-haiku-5-5-20261209-1546-1.json` | 1.00 | 0.83 | 0.83 | - | - | - |
| `invoicing/claude-haiku-5-5-20261209-1547-1.json` | 1.00 | 0.71 | 0.77 | E02 | - | - |
| `invoicing/claude-haiku-5-5-fb-20261209-1721-1.json` | 0.90 | 0.82 | 0.90 | E01 | - | - |
| `invoicing/claude-haiku-5-5-fb-20261209-1722-1.json` | 1.00 | 0.91 | 0.91 | - | - | - |
| `invoicing/claude-haiku-5-5-fb-20261209-1723-1.json` | 0.90 | 0.82 | 0.82 | - | - | - |
| `invoicing/claude-sonnet-5-5-20261209-1739-1.json` | 0.90 | 0.82 | 0.90 | E01 | D03 | - |
| `invoicing/claude-sonnet-5-5-20261209-1740-1.json` | 0.70 | 0.64 | 0.70 | E01 | - | - |
| `invoicing/claude-sonnet-5-5-20261209-1740-2.json` | 0.60 | 0.67 | 0.75 | E01 | - | - |
| `invoicing/claude-sonnet-5-5-fb-20261209-1746-1.json` | 0.70 | 0.78 | 0.88 | E01 | D03 | - |
| `invoicing/claude-sonnet-5-5-fb-20261209-1747-1.json` | 0.80 | 0.80 | 0.89 | E01 | D03 | - |
| `invoicing/claude-sonnet-5-5-fb-20261209-1747-2.json` | 0.80 | 0.80 | 0.89 | E01 | - | - |
| `loans/claude-haiku-5-5-20261208-2214-1.json` | 0.80 | 1.00 | 1.00 | - | - | - |
| `loans/claude-haiku-5-5-20261208-2215-1.json` | 0.80 | 1.00 | 1.00 | - | - | - |
| `loans/claude-haiku-5-5-20261208-2215-2.json` | 0.90 | 1.00 | 1.00 | - | - | - |
| `loans/claude-haiku-5-5-fb-20261209-1724-1.json` | 0.80 | 1.00 | 1.00 | - | - | - |
| `loans/claude-haiku-5-5-fb-20261209-1724-2.json` | 0.90 | 1.00 | 1.00 | - | - | - |
| `loans/claude-haiku-5-5-fb-20261209-1725-1.json` | 0.90 | 1.00 | 1.00 | - | - | - |
| `loans/claude-sonnet-5-5-20261209-1741-1.json` | 0.60 | 0.86 | 1.00 | E01 | - | - |
| `loans/claude-sonnet-5-5-20261209-1741-2.json` | 0.70 | 1.00 | 1.00 | - | - | - |
| `loans/claude-sonnet-5-5-20261209-1741-3.json` | 0.60 | 1.00 | 1.00 | - | - | - |
| `loans/claude-sonnet-5-5-fb-20261209-1748-1.json` | 0.60 | 1.00 | 1.00 | - | - | - |
| `loans/claude-sonnet-5-5-fb-20261209-1748-2.json` | 0.60 | 0.86 | 1.00 | E01 | - | - |
| `loans/claude-sonnet-5-5-fb-20261209-1748-3.json` | 0.80 | 1.00 | 1.00 | - | - | - |
| `rooms/claude-haiku-5-5-20261209-1616-1.json` | 0.70 | 0.70 | 0.88 | E01, E03 | - | - |
| `rooms/claude-haiku-5-5-20261209-1617-1.json` | 0.60 | 0.60 | 0.75 | E03, E04 | - | - |
| `rooms/claude-haiku-5-5-20261209-1617-2.json` | 0.50 | 0.56 | 0.83 | E01, E03, E04 | - | - |
| `rooms/claude-haiku-5-5-fb-20261209-1726-1.json` | 0.80 | 0.62 | 0.80 | E01, E02, E03 | - | - |
| `rooms/claude-haiku-5-5-fb-20261209-1726-2.json` | 0.60 | 0.75 | 0.86 | E01 | - | - |
| `rooms/claude-haiku-5-5-fb-20261209-1727-1.json` | 0.60 | 0.55 | 0.86 | E01, E02, E03, E04 | - | - |
| `rooms/claude-sonnet-5-5-20261209-1742-1.json` | 0.90 | 0.69 | 0.90 | E01, E02, E03 | - | - |
| `rooms/claude-sonnet-5-5-20261209-1743-1.json` | 0.80 | 0.67 | 0.89 | E01, E02, E04 | - | - |
| `rooms/claude-sonnet-5-5-20261209-1743-2.json` | 0.80 | 0.89 | 1.00 | E03 | - | - |
| `rooms/claude-sonnet-5-5-fb-20261209-1749-1.json` | 0.80 | 0.80 | 1.00 | E01, E02 | - | - |
| `rooms/claude-sonnet-5-5-fb-20261209-1749-2.json` | 0.90 | 0.90 | 1.00 | E01 | - | - |
| `rooms/claude-sonnet-5-5-fb-20261209-1750-1.json` | 0.90 | 0.82 | 1.00 | E01, E03 | - | - |

Mean precision per configuration (from `docs/results/015-rescored.md`, against `docs/results/008-comparison.md`):

| Configuration | loans | invoicing | rooms |
|---|---|---|---|
| haiku | 1.00 → 1.00 | 0.79 → 0.83 | 0.62 → 0.82 |
| haiku + feedback | 1.00 → 1.00 | 0.85 → 0.88 | 0.64 → 0.84 |
| sonnet | 0.95 → 1.00 | 0.71 → 0.78 | 0.75 → 0.93 |
| sonnet + feedback | 0.95 → 1.00 | 0.79 → 0.88 | 0.84 → 1.00 |

**How to read it.** Rooms, the sample with no written rules, moved most, because both models kept finding real defects there that I hadn't planted. Sonnet with feedback lost no precision on rooms at all: every finding it kept that wasn't a planted bug was one of these. All 8 of Haiku's remaining rooms false positives say "no test covers X". The sample deliberately has those gaps, and they still count against it (Q2). Recall, cost and tokens are identical to 008's table, which confirms the re-scoring touched only precision.

## Deviations from spec
1. **The recall guard is a property test, not a comparison between snapshots.** `test_known_extras_never_change_recall` scores every committed recording twice, with and without its key's extras, and asserts the same recall, bugs hit and hit count. A comparison with a saved copy of the old snapshot would pin today's 36 recordings only; this keeps holding for every future recording and extra. I also compared the new snapshot with `main`'s by script, and it's unchanged in 36 of 36 recordings (the table above).
2. **Every finding at an extra is `extra`.** That matches decoys, not bugs, so a second finding at an extra isn't a `duplicate`. Both count neither way, so precision is the same either way. This is simpler, and `extras_hit` lists each extra once. (In chat before the build I said I'd use `duplicate`; I changed my mind while writing the scoring.)
3. **The snapshot gains an `extras_hit` field.** The spec didn't list it, but without it the snapshot couldn't show which extras a recording found.
4. **The Python integrity check also requires `n/a:` skip reasons,** to match the C# rule.
5. **Invoicing E02's location.** The lost update was reported once in `InvoiceRepository.cs`, at the absolute write, and once in `PaymentService.cs:10-12`, at the stale read. An extra has one location (no `also`, as the spec says), and a range in `PaymentService` would border B09. That would turn future near misses of B09 into extras, so I chose the repository. The `PaymentService` finding stays a near miss (decision 2).
6. **The loans proof is a skipped test,** because its one extra is a race. Q3's "import the sample in a subprocess" pattern is written into the test file's docstring for the next Python extra, but nothing exercises it yet.
7. **A miscount in a commit message.** The triage commit (`adff1e4`) says "8 known extras" but lists the 7 there are. I caught it while checking this report's numbers against the snapshot; it's corrected everywhere else.

## Acceptance criteria
| Criterion | Proved by |
|---|---|
| `[[extra]]` loads with the shared rules; keys without extras load unchanged | `test_answer_key.py`: `test_an_extra_loads`, `test_extras_are_optional`, and 8 new cases in `test_invalid_keys_are_rejected` (prefix, overlap with a bug and with a decoy, duplicate id, missing `found_in`/`severity`, `also` or `difficulty` on an extra) |
| `Outcome.EXTRA` is excluded from precision and recall, tested with a key that has a bug, a decoy and an extra | `test_score.py`: `test_a_finding_at_an_extra_counts_neither_for_nor_against_precision`, `test_only_extras_kept_has_no_precision`, `test_an_extra_no_finding_touches_changes_nothing`, `test_near_an_extra_is_unlisted_not_a_near_miss`, `test_a_span_over_a_bug_and_an_extra_follows_the_overlap_rule` (`EXTRA_KEY` has 3 bugs, 1 decoy and 1 extra) |
| The triage table covers all 67 false positives, with judgements and proof names | The triage section above: 67 findings in 17 groups |
| Every extra has a proof, and the proofs pass | `test_samples.py`: `test_every_planted_bug_and_extra_has_exactly_one_proof[invoicing/rooms]`, `test_every_extra_in_a_python_sample_has_exactly_one_proof[loans]`, `test_the_bug_proofs_pass[invoicing/rooms]` |
| D03 is handled as Q1 decided | `test_sample_invoicing.py::test_the_key_has_five_textbook_and_five_subtle_bugs_two_decoys_and_two_extras` |
| No recording's recall or bugs hit changes; precision listed before and after | `test_committed_recordings.py::test_known_extras_never_change_recall`, plus the table above |
| `eval.md`, the CLI summary and `compare` show extras; the results file is written by `compare` | `test_score.py::test_a_key_with_extras_reports_them`, `test_an_unmarked_key_reports_as_before`; `test_compare.py::test_extras_have_a_column_and_a_grid_when_the_key_has_them`, `test_without_extras_there_is_no_extras_grid`; `docs/results/015-rescored.md` |
| ADR-017; architecture, README, PLAN, journal and handoff updated | This branch |
| pytest, ruff and pyright pass; CI green | 561 passed, 6 skipped; ruff and pyright clean; CI on the PR |

**Deliberate breaks:**
- Counting `extra` as a false positive (adding it to `FALSE_POSITIVES`) failed 3 scoring tests.
- Renaming rooms' `E03_` proof failed `test_every_planted_bug_and_extra_has_exactly_one_proof[rooms]`.
- Fixing invoicing E01, rooms E01 and rooms E04 failed their proofs.

Each break was undone with a reverse edit and checked with `git status`.

## Review findings (REVIEW_CHECKLIST.md)
- **D1:** extras are typed fields (`RunScore.extras_hit`, `SampleSummary.extra_hits`, `Extra`), not dict keys bolted on.
- **P2:** no live calls. Every number comes from replaying the committed recordings, and the four replay evals went to the session scratchpad, not `runs/`.
- **P3:** unchanged. Extras only affect scoring of findings the checker already kept.
- **P6:** the new proofs and key text were written for this project.
- **S7:** nothing secret or personal was added; `test_public_ready.py` passed with the new files staged.
- **D7, S10:** no new dependencies.
- Nothing found needing a change.

## Risks
- **The triage is my judgement.** The proofs make the 4 runnable extras checkable. The 3 races (invoicing E02, rooms E02, loans E01) rest on reading the code: each is a check-then-write with no transaction or constraint. They're skipped `n/a:` tests, as ADR-013 allows for planted bugs, but they're the weakest evidence here (decision 1).
- **Precision went up after the fact.** That's the purpose, and the guards hold: recall is pinned by a test, every recording's before and after is listed above, and the 008 table is unchanged.
- **The case study on ianpotts.dev still shows 008's precision figures** until the portfolio PR (decision 3).
- **A future decoy may turn out real as well.** ADR-017 now covers that: retire it to an extra.

## Decisions needing approval
**Answered 2026-12-10: all recommendations accepted.**
1. The triage stands, with all 7 extras, including the 3 races with `n/a:` proofs.
2. `also` on extras stays in the backlog.
3. A portfolio PR updates the case study's precision figures once this PR is merged.
4. The `Waitlist.Join` capacity hole stays in the backlog only.

Next: draft spec 016, hardening the tools for untrusted repos.

1. **The triage, and the 7 extras in particular.** Do you agree with each judgement, especially the 3 races that have only `n/a:` proofs? If you want, I can drop the races and keep only the 4 runnable extras: precision would then sit between the two tables.
2. **`also` on extras** (backlog). It would let the one remaining lost-update finding at `PaymentService.cs:10-12` count as E02, as B06's `also` does for planted bugs. I recommend leaving it in the backlog until a second case appears.
3. **A portfolio PR for the case study's three precision figures** (Q4), with Haiku invoicing 0.85 → 0.88 and rooms 0.64 → 0.84, and Sonnet's figures 0.95 / 0.79 / 0.84 → 1.00 / 0.88 / 1.00. It would also fix that repo's handoff, which still names the old write-up branch. Recommend yes, in the next session, on your go-ahead.
4. **Backlog: `Waitlist.Join` never checks capacity** (spotted in triage, reported by no run). Recommend leaving it as it is. Adding it as an extra would be adding a defect no model found, and fixing the sample would re-record rooms.

## How to see it working
```
uv run pytest tests/test_score.py tests/test_answer_key.py tests/test_committed_recordings.py
uv run auditor eval rooms --model sonnet       # replay: rooms precision 1.00, "extras found 5"
uv run auditor eval invoicing                  # Haiku + feedback; eval.md lists E01 and E02
uv run auditor compare runs/<a>-eval runs/<b>-eval   # Extras column and grid
```
The proofs run inside `uv run pytest tests/test_samples.py -k proofs` (needs the .NET 10 SDK).

## Python notes
- **`type Entry = PlantedBug | Decoy | Extra`** (`score.py`) is a PEP 695 type alias, new in Python 3.12. It's the nearest thing to C# 12's `using Entry = ...;` alias for any type. It's only a name for the union, not a new type.
- **`isinstance(entry, PlantedBug | Extra)`** takes a union directly, like C#'s `entry is PlantedBug or Extra` pattern. The older Python way passed a tuple: `isinstance(entry, (PlantedBug, Extra))`.
- **Defaults for backward-compatible JSON.** `extras_hit: tuple[str, ...] = ()` and `extra_hits: dict[str, int] = {}` let pydantic load `eval.json` files written before 015, much as `System.Text.Json` leaves a missing member at its default. A `{}` default is safe here because pydantic copies it for each instance. The same `{}` as a plain function's default argument would be shared between calls: a classic Python trap with no C# equivalent.
- **`key.model_copy(update={"extras": ()})`** is pydantic's version of a C# record `with { Extras = [] }`. Unlike `model_validate`, it doesn't re-run validation, which is fine for removing entries but would let an invalid value through.
- **`@pytest.mark.skip(reason=...)`** is xUnit's `[Fact(Skip = "...")]`. The integrity tests read both with a regular expression to enforce the `n/a:` rule.
- **`re.MULTILINE`** makes `^` match at each line start, so `^def test_(E\d{2})_` finds top-level test functions only. It's like `RegexOptions.Multiline` in .NET.
