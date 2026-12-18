# Report 032: High effort by default
Spec: `specs/032-default-high.md` · Branch: `spec/032-default-high` · Built 2026-12-18

## Summary
**Auditor now runs Haiku at `high` effort by default,** for `scan`, `eval` and the Action (ADR-027). The change itself is one line: `ScanSettings.effort = "high"`. The CLI reads its default from there, and the Action passes no effort.

To keep a plain `auditor eval` working, loans got 3 live Haiku `high` recordings with feedback. Invoicing (029) and rooms (030) already had theirs, and a new test proves a plain `eval` replays all three samples with no problem. On loans, `high` scored **0.90** recall against 0.87 at `medium`, with precision 0.97, for **$0.0198 estimated** (against $0.0187). That's within noise, like invoicing: on textbook bugs, Haiku was already close to its ceiling.

929 passed, 10 skipped. 3 recordings added and checked, none stale.

## Added
- 3 recordings: `tests/recordings/loans/claude-haiku-5-5-fb-20261218-1041-1.json`, `-1041-2` and `-1042-1` (meta: `claude-haiku-5-5`, `high`, feedback on), and their 3 entries in `recordings.scores.json`.
- `test_a_plain_eval_replays_every_sample` (`tests/test_feedback_default.py`): `auditor eval` with no options exits 0, at `high` with feedback, and all three samples have 3 runs each and no problem.
- ADR-027: Haiku at high effort is the default.

## Changed
- `src/auditor/agent/options.py`: `ScanSettings.effort` defaults to `"high"`.
- The 9 tests that pinned `medium` as the default now expect `high`:
  - `test_default_settings`, `test_progress_goes_to_stderr` and `test_the_start_line_shows_the_caps`;
  - two header lines in `test_eval.py`, and its "no recordings" wording;
  - in `test_feedback_default.py`: the `[default]` replay now replays loans' new recordings, the `[off]` replay passes `--effort medium` (Q1), and the "no recordings" problem names `high`.
- Docs:
  - README: the scan defaults, the options table, the advice on effort under "Which model?", and the replay paragraph (a plain `eval` is Haiku at `high`; no-feedback recordings need `--effort medium`);
  - architecture: the CLI defaults;
  - PLAN: 032's row and two backlog updates;
  - the spec status.
- **README's rooms entry said "4 known extras".** 031 missed it; it now says 7.

## Deviations from spec
1. **Break 2 moved all three loans `high` recordings aside, not one.** The spec said moving one would make the plain-eval test report loans' "no recordings" problem. Moving one only leaves 2 runs, which the test also catches (it checks 3 runs a sample), but that doesn't raise the problem the spec named. Moving all three does, and that's what the break shows.
2. **README's rooms entry fixed** (above). It's a stale line from 031, outside this spec's list of files.

## Acceptance criteria
| Criterion | Proved by |
|---|---|
| `ScanSettings().effort == "high"`; `scan` and `eval` print `high` by default | `test_default_settings`; `test_progress_goes_to_stderr`, `test_the_start_line_shows_the_caps`, `test_eval.py`'s header tests; break 1 |
| 3 loans Haiku `high` recordings committed, checked, each replaying to its live score | the checks below; `test_committed_recordings` (3 new cases) |
| A plain `auditor eval` replays all three samples with no problem | `test_a_plain_eval_replays_every_sample`; break 2 |
| The 9 tests expect `high`; the `[off]` case passes `--effort medium` | the tests above; `test_a_plain_eval_replays_the_committed_recordings_of_its_mode[off]` |
| README, architecture and ADR-027 state the new default; no doc still says `medium` is the default | a grep of README, architecture, `action.yml` and CLAUDE.md for `medium`: only the effort choices and historical results remain |
| Every live run's tokens and cost reported; total under $0.75 | the runs table: $0.0198 |
| ruff, format, pyright strict, full pytest | 929 passed, 10 skipped; clean |

## Findings

### Loans at `high`
| Loans, Haiku with feedback, 3 runs | `medium` (replayed; matches its committed numbers) | `high` (032) |
|---|---|---|
| Recall | 0.87 (0.80–0.90) | 0.90 (0.90–0.90) |
| Precision | 1.00 | 0.97 |
| Turns a run (mean) | 12.7 | 14.0 |
| Tokens in / out, 3 runs | 156,814 / 17,514 | 131,535 / 19,154 |
| Est. cost, 3 runs | $0.0187 | $0.0198 |

- **Within noise, like invoicing.** Loans' bugs are textbook, and Haiku at `medium` already found most of them. The extra cost was only 1.06×.
- **B01 is Haiku's blind spot at every effort.** Every run found the other nine bugs, and none found B01, the fine's off-by-one at `lending.py:81`. No Haiku cell has ever found it there (0 of 3 in both earlier Haiku cells, with and without feedback). Run 2 did report the same inconsistency from the other side: "Overdue listing and fine calculation disagree on the first late day" at `lending.py:90`, the `overdue_loans` query. It's true, and it's arguably B01, but it's cited where B01's key has no place, so it scored as unlisted. Making line 90 an `also` place for B01 would change recall, so it's a decision below, not part of this spec.

### What the default costs
From 029, 030 and 032, Haiku at `high` cost 1.06× (loans), 1.18× (invoicing) and 1.54× (rooms) its `medium` cost: $0.0066, $0.0146 and $0.0186 a run estimated. An Action run on a labelled pull request is one such scan.

### The live runs
Each run used Haiku 5.5 at `high` effort, feedback on, the $0.25 cap per run and the 40-turn cap. None was capped.

| Run | Status | Turns | Time | Tokens (input / cache read / cache write / output) | Est. cost | Fed back | Kept | Recall / precision |
|---|---|---|---|---|---|---|---|---|
| 1 | completed | 12 | 29 s | 8 / 20,180 / 14,748 / 6,352 | $0.0065 | no | 9 | 0.90 / 1.00 |
| 2 | completed | 15 | 32 s | 10 / 31,631 / 15,309 / 6,672 | $0.0068 | no | 10 | 0.90 / 0.90 |
| 3 | completed | 15 | 28 s | 10 / 34,862 / 14,777 / 6,130 | $0.0065 | no | 9 | 0.90 / 1.00 |
| **Total** | | | about 1.5 min | | **$0.0198** | | | |

## Review findings (REVIEW_CHECKLIST.md)
- **S7 and P6 (recordings):**
  - a grep of each recording for home-folder paths, user folders, key names, `sk-ant`, and Ian's name and email found 0 matches;
  - gitleaks (commit hook) found no leaks;
  - the public-readiness test passes;
  - the recordings hold only the loans sample, which was written for this project.
- **P2:** tests replay the recordings; CI has no key.
- **P4:** every run reported tokens and cost, and stayed under its caps.
- **Snapshot prediction:** three new entries (81 lines added), nothing else moved, as predicted.
- **Finding what depends on the default:** before writing the spec, the default was flipped temporarily and the suite run (then restored). Exactly the 9 tests above failed, and no other code holds the default.
- **The code change waited for the live batch.** `options.py` was edited only after the loans batch had finished, so the recording run used the code as committed.
- **Deliberate breaks** (`breaks.py` in the session scratchpad, each undone):
  - (1) the default back to `medium`: `test_default_settings` and `test_a_plain_eval_replays_every_sample` fail;
  - (2) loans' three `high` recordings moved aside: the plain-eval test fails on "loans PROBLEM: No recordings of loans with claude-haiku-5-5 at effort high with checker feedback".
- **The replay check:** loans' `medium` baseline reproduced its committed numbers exactly (0.87, 156,814 / 17,514 tokens, $0.0187).

## Risks and concerns
- **Default scans cost a little more and say a little more.** That's expected, and the README says so. `--effort medium` gives the old behaviour.
- **Older results are at `medium`.** README's "Results so far" and the 008–018 tables were measured at `medium`. They say so, and ADR-027 notes it.
- **The installed tool still has the old default** until `uv tool upgrade auditor`.

## Decisions needing approval
**Answered 2026-12-18 (PR #37 merged):**
1. Deviations 1–2 are accepted.
2. Yes: an `also` for loans B01 at `lending.py:90`, with 031's `Waitlist.cs:39`, as one key spec (033).
3. Next: (a), that spec.

1. **Accept deviations 1–2?** **Recommend yes.** 1 corrects the spec's description of a break, and 2 fixes a stale count.
2. **An `also` for loans B01 at `lending.py:90`?** It would credit Haiku run 2 with B01 and raise one recording's recall. **Recommend yes, together with 031's `Waitlist.cs:39` `also`, as one small key spec.** Both are the same defect cited from the other side, and both change scores, so they belong together and in the open.
3. **Next.** (a) That `also` spec (no live runs); (b) Sonnet at `high` on loans, the last effort cell (about $0.35); (c) category-aware decoy matching; (d) a pause and handoff. **Recommend (a),** then (d).

## How to see it working
```
uv run auditor eval                     # free: Haiku at high with feedback, all three samples
uv run auditor eval loans --effort medium
uv run auditor eval --no-checker-feedback --effort medium
uv run pytest tests/test_feedback_default.py
```
The first prints `high` in each sample's header and replays 3 runs per sample. `uv run auditor scan samples/loans/repo` would print `(effort high; ...)` in its start line, but it's a live run, so it's not needed to check this.

## Python notes
- **Dataclass field defaults:** `effort: Effort = "high"` on a `@dataclass(frozen=True)` is the single source of the default, and the CLI's typer options read `DEFAULTS.effort` from an instance. It's like a C# record's default parameter value that other code reads back instead of repeating. `frozen=True` makes instances immutable, like an `init`-only record.
- **`Literal["low", "medium", "high"]`** as the field's type: pyright rejects any other string at type-check time. It's the nearest Python gets to a C# enum without a class, and pydantic and typer validate it at run time too.
- **`pytest.mark.parametrize` with an extra column:** adding `effort` to the parameter tuple let one test body check both modes with different expectations. That's xUnit's `[Theory]` with `[InlineData]`, where each row is a test case with its own id (`[default]`, `[off]`).
- **`shutil.move` in a `try`/`finally`:** the break script moved recordings out and always moved them back. It's `File.Move` in .NET. The `finally` and the existence check after it are what make the break safe to run.
