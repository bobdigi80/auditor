# 018: `also` locations on known extras — report
Spec: `specs/018-extra-also.md` (approved 2026-12-14; Q1–Q4 recommendations accepted). Branch: `spec/018-extra-also`.

## Summary
- Known extras can now list `also` places, as planted bugs already could, and any `also` item can name another file. Every lookup that used an entry's file now uses each place's own file: matching, near misses, the key's no-overlap rule and the sample integrity tests.
- Invoicing E02, the lost update, now has an `also` at `PaymentService.cs:10`, the stale read.
- **The snapshot diff is exactly what the spec predicted.** Only `invoicing/claude-haiku-5-5-20261209-1545-1.json` moves: near miss 1 → 0, extras E01 → E01 and E02, precision 0.90 → 1.00. Recall and bugs hit are unchanged in every recording.
- **Re-scored:** in `docs/results/018-rescored.md`, the only differences from `015-rescored.md` are Haiku invoicing without feedback (precision 0.83 → 0.87, extras 2 → 3) and E02's row (1 of 3 → 2 of 3 runs). The case study's figures are the with-feedback configuration and don't change.
- No live runs and no re-recording. ADR-020 added.
- **Checks:** 677 tests (16 new). Locally 668 passed and 9 skipped (the usual Windows skips). ruff, ruff format and pyright strict are clean.

## Added
- In `evals/answer_key.py`:
  - `_Range`: the lines and anchor rules, split out of `Location`;
  - `Place`: a place with its file always set, which is what `locations` now returns;
  - `_Relocatable`: the shared base for `PlantedBug` and `Extra`, holding `also`, `locations` and the own-places validator;
  - `RepoPath`: the repo-relative path rule as an annotated type, used by entries and by `also` items;
  - `_Entry.overlap_file`.
- **ADR-020.**
- **E02's `also`** in `samples/invoicing/answer_key.toml`, with `found_in` updated.
- **`docs/results/018-rescored.md`**, from four replay evals and `auditor compare`.
- **Tests:**
  - `tests/test_answer_key.py`, 10 net new:
    - an extra with `also`;
    - an `also` in another file, for an extra and for a bug;
    - an extra's `also` overlapping its own range, overlapping a bug, and naming its own file while overlapping a bug;
    - `also` with a file on a decoy;
    - four bad `also` paths (`..`, backslash, absolute, drive).
    The old "also on an extra is rejected" case is gone.
  - `tests/test_score.py`, 4:
    - a cross-file extra `also` scores `extra`;
    - the same line numbers in the entry's own file don't match;
    - a bug's cross-file `also` is a hit there;
    - near misses use each place's file.
  - `tests/test_samples.py`: 2 more parametrised cases, `invoicing-E02-also1`, for the anchor and the checker.

## Changed
- `Location` now has an optional `file`. `PlantedBug` inherits `_Relocatable` instead of declaring `also` itself, and `Extra` inherits it too.
- `score._entry_at` and `score._nearest_bug` filter by each place's file, not the entry's. `_overlap` takes a `Place`.
- `tests/test_samples.py` reads each place in `place.file`.
- `tests/snapshots/recordings.scores.json`: the one recording above.
- Docs: architecture (status line, module list, the AnswerKey model, matching), README (samples paragraph), PLAN (spec 018 row, backlog item done), the spec's status, journal and handoff.

## Deviations from spec
1. **`locations` returns a new `Place` type**, not `Location`s with the file filled in. `Location.file` is optional, because the key may leave it out. Returning `Location` would have made every caller handle `None`, and pyright strict would have required it. `Place` has the same fields with `file` required, so the "always filled in" promise is in the type.
2. **No validator for `file` on the main range.** The spec's test plan listed "`file` on the main range rejected". In the model, an entry's own `file` *is* its main range's file, and `also` items are a different type (`Location`), so there's nothing separate to reject. That test was dropped.
3. **`overlaps` became `overlap_file`.** It returns the file where two entries overlap, so the error names that file. With cross-file `also`, that isn't always the first entry's own file.
4. **`ruff format .` reformatted the Python sketch inside the spec's Markdown** (two comment spacings and a blank line). It's cosmetic, and it's included with the docs commit.
5. **One extra test:** `also` with a `file` on a decoy is still rejected. It's slightly beyond the spec, but it pins Q2 against the new field.

## Acceptance criteria
| Criterion | Proved by |
|---|---|
| An extra with `also` loads; `locations` gives its own range then each `also`, files filled in | `test_an_extra_may_have_also_locations`, `test_an_also_may_be_in_another_file` |
| `also` with `file` loads; without it, the entry's own file, so existing keys are unchanged | `test_an_also_may_be_in_another_file`, `test_a_bugs_also_may_be_in_another_file`; every existing key loads (`tests/test_samples.py`), and the snapshot is unchanged for 35 of 36 recordings |
| A bad `also` file is rejected | `test_invalid_keys_are_rejected[also file ...]` ×4 |
| Overlap is per file | `[extra's also overlapping a bug]`, `[... naming its own file, overlapping a bug]`, `[extra's also overlapping its own range]`; `test_an_also_may_be_in_another_file` (B01's lines in another file are accepted) |
| A decoy with `also` is still rejected; bugs' `also` tests unchanged | `[also on a decoy]` (existing, untouched), `[also with a file on a decoy]`; `test_a_bug_may_have_also_locations` untouched |
| A finding at a cross-file extra `also` is `extra`, never recall or precision; the same lines in the main file don't match | `test_a_finding_at_an_extras_also_in_another_file_is_an_extra`, `test_an_alsos_lines_in_the_entrys_own_file_dont_match` |
| Near misses use each place's file | `test_a_near_miss_uses_the_file_of_each_location` |
| E02's `also` is covered by the sample integrity tests | `test_each_anchor_is_on_the_first_line_of_its_range[invoicing-E02-also1]`, `test_the_checker_keeps_a_finding_quoting_each_anchor[invoicing-E02-also1]`; the out-of-reach tests are unchanged and pass |
| Snapshot diff only in that recording, with the predicted changes; recall unchanged | `git diff tests/snapshots/` (+5 −4, one recording); `test_known_extras_never_change_recall` |
| `018-rescored.md` differs from 015's only in Haiku invoicing without feedback | `diff docs/results/015-rescored.md docs/results/018-rescored.md`: the summary row (precision 0.83 → 0.87, extras 2 → 3) and E02 in the extras table (1 of 3 → 2 of 3) |
| ADR-020 and docs | ADR-020; architecture, README, PLAN, journal, handoff |
| pytest, ruff, pyright | 668 passed, 9 skipped; ruff and format clean; pyright 0 errors |

**Tests first:** before the change, 10 of the new key tests failed. The 4 bad-path cases first passed for the wrong reason: any validation error mentioned "file". They now expect the path rule's own message. The new score tests couldn't import, because their key couldn't be built.

**Deliberate breaks** (made by script, with the original bytes written back afterwards):
| Break | Failed |
|---|---|
| `_entry_at` compares `entry.file` again | 4: three cross-file score tests and the snapshot |
| `_nearest_bug` compares `bug.file` again | 2: the near-miss test, and the same-file-lines test (which checks line 70's unlisted outcome) |
| `Extra.locations` drops its `also` | 7: five key tests, the score test and the snapshot |
| Overlap ignores the file | Collection errors in `test_score.py` and `test_samples.py`: the real invoicing key and the test key no longer load, because E02's `also` "overlaps" lines 10 in other files |

## Review findings (REVIEW_CHECKLIST.md)
- **D1:** `locations` returns typed `Place` models. `overlap_file` returns `str | None`, not a bare tuple.
- **P2:** no test calls a model. The results come from replays, and the score tests use hand-built keys.
- **P3:** unchanged. The checker still verifies every finding before scoring.
- **P6:** the key change only points at code already in the sample. Nothing new is copied in.
- **S6 / P1:** an `also` `file` goes through the same repo-relative rule as an entry's `file` (`RepoPath`). Keys are read by the eval, outside the agent's sandbox, and are never given to the agent. The sample tests still prove the key is out of the tools' reach.
- **CLAUDE.md "Changing the answer key of a sample repo after its spec is built":** this changes invoicing's key, and the change is approved through this spec (Q3).
- **ADR-011:** the matching rules are unchanged. Only which file a range belongs to is now read per range, and the existing tie test (`test_a_span_over_a_bug_and_an_extra_follows_the_overlap_rule`) passes untouched.

## Risks
- **A cross-file `also` is easy to over-use.** Every place it lists stops counting against precision. ADR-020 asks for the same evidence as the entry's, and `found_in` for each place. Reviewing the key diff is the check.
- **Ties at a cross-file `also`** follow the same rule as anywhere else (the earlier range wins), compared only within the finding's file. E02's single line keeps a gap before B09.
- **The case study** doesn't change, because its figures are the with-feedback configuration. If it ever shows the no-feedback Haiku row, the invoicing precision there would be 0.87.

## Decisions needing approval
**Answered 2026-12-14:** PR #18 merged; CI passed.
1. Deviations 1–5 are accepted.
2. Next: marker-based PR-comment lookup (spec 019).

1. **Accept deviations 1–5?** **Recommend yes.** 1–3 make the design type-safe and its errors accurate. 4 is cosmetic and 5 is an extra test.
2. **Next.** Options:
   - (a) **marker-based PR-comment lookup** (free; it can't be tried live without an API key);
   - (b) **the Sonnet effort sweep** (live use of your Pro allowance; I'd estimate it first);
   - (c) **the rooms capacity hole** (it needs a run to report it before it can be an extra);
   - (d) publish one of the post drafts.

   **Recommend (a).** It's the last free backlog item, it's small, and it closes a real way to clobber another workflow's comment.

## How to see it working
```
uv run pytest tests/test_answer_key.py tests/test_score.py -k "also" -v
uv run auditor eval --model haiku --no-checker-feedback invoicing   # replay: precision 0.87, extras found 3
diff docs/results/015-rescored.md docs/results/018-rescored.md
```

## Python notes
- **`Annotated[str, Field(...), AfterValidator(fn)]` as a reusable type (`RepoPath`).** pydantic reads the metadata wherever the alias is used, so `Location.file` and `_Entry.file` share one rule without a `@field_validator` on each class. The nearest C# is a custom `ValidationAttribute` applied to a property, except here the rule travels with the type alias itself.
- **`next((x for ... if ...), None)`** takes the first match from a generator, or a default. It's LINQ's `FirstOrDefault(predicate)`, and it's lazy: it stops at the first overlap.
- **The walrus operator `:=`** (`if (shared := first.overlap_file(second)) is not None:`) assigns inside an expression. It's like C#'s `is` pattern with a declaration (`if (x.OverlapFile(y) is { } shared)`).
- **`*super().locations` inside a tuple display** unpacks the base class's tuple into the new one. The C# equivalent is `base.Locations.Concat(...)`. A `@property` override calling `super()` works as it does for a method.
- **Overriding a field's type in a subclass.** `_Entry` and `Location` both inherit `_Range` instead of `_Entry` inheriting `Location`. Narrowing `file` from `str | None` to `str` in a subclass is an incompatible override, which pyright strict flags, as C# would refuse to change an inherited property's type. A shared base without the field avoids it.
- **`model_dump(by_alias=True, exclude_none=True)`** in the score tests rebuilds a key's TOML-shaped input from a model. `exclude_none` drops `file: None`, so the dumped data looks like what a key file would say.
