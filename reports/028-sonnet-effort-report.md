# Report 028: A Sonnet effort sweep on invoicing
Spec: `specs/028-sonnet-effort.md` · Branch: `spec/028-sonnet-effort` · Built 2026-12-17

## Summary
**The answer is effort.** At `high` effort, its default, Sonnet 5.5 with checker feedback found all 10 of invoicing's planted bugs in all 3 runs (recall 1.00). At `medium` it found 0.77. The two written-rule misses from 008 went from 0 of 3 to 3 of 3:
- B07: `Math.Round`'s banker's rounding against the README's halves-away-from-zero rule;
- B10: a test that can't fail.

B06 went from 2 of 3 to 3 of 3. Precision stayed at 0.88, with no decoys and no invented findings. The batch cost **$0.6260 estimated** for 3 runs, against $0.4256 at `medium`. That was inside the spec's expected $0.60–1.20, far under the $3.00 ceiling, and on Ian's subscription, so not charged.

One small code change went with it: the comparison label now always shows the effort. 906 passed, 10 skipped. 3 recordings added and checked, none stale.

## Added
- 3 recordings: `tests/recordings/invoicing/claude-sonnet-5-5-fb-20261217-1654-1.json`, `-1655-1` and `-1656-1` (meta: `claude-sonnet-5-5`, `high`, feedback on).
- `recordings.scores.json`: their three entries (recall 1.0; precision 0.9091, 0.8333 and 0.9091).
- `docs/results/028-sonnet-effort.md`: `medium` (replayed from the 008 recordings, free) against `high` (live), bug by bug.
- `test_results_differing_only_in_effort_get_different_labels`.

## Changed
- `evals/compare.config_label`: `sonnet-5-5 high + feedback`. The effort is always shown (Q1). Three compare tests that pinned the old labels now pin the new ones. Committed results files from 008, 015 and 018 keep their old labels (all were at `medium`).
- Docs:
  - README "Results so far" gains an effort bullet;
  - the architecture's `compare` entry;
  - PLAN: 028's row, the backlog item marked done, and two new items: Haiku at `high`, and Sonnet at `high` on rooms and loans;
  - the spec status.

## Deviations from spec
1. **The spec's baseline token figure was wrong.** It said Sonnet at `medium` averaged "16k output tokens a run". The table's token column is a total over the cell's 3 runs, so it was about 5.4k a run. The cost figures ($0.43 a cell, about $0.14 a run) were right, and so was the estimate built on them.

## Acceptance criteria
| Criterion | Proved by |
|---|---|
| `config_label` includes the effort, and `medium` and `high` get different labels | `test_config_labels`, `test_results_differing_only_in_effort_get_different_labels` |
| 3 Sonnet `high` recordings committed, checked, each replaying to its live score | the check below; `test_committed_recordings` (3 new cases), `recordings.scores.json` |
| `docs/results/028-sonnet-effort.md` compares the cells per bug | the file |
| The report answers the question and says how far 3 runs support it | Findings, below |
| Every live run's tokens and cost reported; total under $3.00 | the runs table below: $0.6260 |
| ruff, format, pyright strict, full pytest; no existing recording stale | 906 passed, 10 skipped; clean; the snapshot only gained entries |

## Findings
| | `medium` + feedback (008) | `high` + feedback (028) |
|---|---|---|
| Recall | 0.77 (0.70–0.80) | **1.00 (1.00–1.00)** |
| Subtle bugs | 0.53 | **1.00** |
| Textbook bugs | 1.00 | 1.00 |
| Precision | 0.88 | 0.88 |
| B06 / B07 / B10 found | 2 / 0 / 0 of 3 | **3 / 3 / 3 of 3** |
| Turns a run (mean) | 15.7 | 19.7 |
| Output tokens, 3 runs | 16,142 | 26,967 |
| Est. cost, 3 runs | $0.4256 | $0.6260 |

- **How strong is it with 3 runs?** Strong for B07 and B10. Going from 0 of 3 to 3 of 3, in both directions consistently, is the largest change 3 runs can show, and both are the bugs the question was about. It's weak for B06 (2 to 3 of 3), which is within noise. It's one sample (invoicing), where the rules are written in a README. Whether `high` helps where rules are only implied (rooms) is untested.
- **What `high` bought:** about 4 more turns and 1.7× the output tokens a run, for 1.5× the cost.
- **It changes how to read 008.** "The smaller model won two samples out of three" compared both models at `medium`, below Sonnet's default. Haiku at `medium` with feedback still scores 0.93 on invoicing for $0.0373, about $0.0013 a bug found against Sonnet `high`'s $0.0209. That's about 16× cheaper per bug, for 0.07 less recall. But "Haiku beat Sonnet on invoicing" no longer holds at Sonnet's own default. Haiku at `high` is unmeasured. Both are now backlog items.

### The live runs
Each run used Sonnet 5.5 at `high` effort with feedback on, the $1.00 cap per run and the 40-turn cap. None was capped.

| Run | Status | Turns | Time | Tokens (input / cache read / cache write / output) | Est. cost | Fed back | Kept |
|---|---|---|---|---|---|---|---|
| 1 | completed | 19 | 51 s | 12 / 70,035 / 29,087 / 8,614 | $0.2096 | yes (2 would have dropped) | 12 |
| 2 | completed | 20 | 57 s | 14 / 97,196 / 27,373 / 9,359 | $0.2130 | yes (1) | 13 |
| 3 | completed | 20 | 56 s | 14 / 98,287 / 25,883 / 8,994 | $0.2035 | yes (1) | 12 |
| **Total** | | | about 3 min | | **$0.6260** | | |

## Review findings (REVIEW_CHECKLIST.md)
- **S7 and P6 (recordings):**
  - a grep of each recording for home-folder paths, the scratchpad, key names, `sk-ant` and email domains found 0 matches;
  - gitleaks (commit hook) found no leaks;
  - the public-readiness test passes;
  - the recordings hold only the invoicing sample, which was written for this project.
- **P2:** tests replay the recordings; CI has no key.
- **P4:** every run reported tokens and cost, and stayed under its turn and cost caps.
- **Snapshot prediction:** three new entries of 30 lines (90 added), nothing else moved, as predicted.
- **Deliberate break:** dropping the effort from `config_label` fails `test_config_labels`, the new effort test and the three table tests.
- **The replay check:** replaying Sonnet `medium` with feedback from its recordings gave exactly the committed 018 numbers (0.77, 0.53, $0.4256), so the comparison's baseline is the recorded one.

## Risks and concerns
- **One sample.** The gain is shown on README-written rules only.
- **Usage:** each Sonnet `high` run costs about $0.21 estimated. Fine for an eval, but worth knowing before making `high` a default for daily scans.
- **The old results files** carry labels without the effort. Readers comparing them with 028's table should know they were all `medium`; README and PLAN say so.

## Decisions needing approval
**Answered 2026-12-18 (PR #33 merged):**
1. The deviation is accepted.
2. No change to the defaults; a line of advice in the README's scan section.
3. Next: (a), Haiku at `high` on invoicing (spec 029).

1. **Accept the deviation?** **Recommend yes.** It's a correction to the spec's description of the baseline, and doesn't affect the result.
2. **Should Auditor's default change?** Today `scan` uses Haiku at `medium`. Nothing in 028 argues for Sonnet by default: Haiku is about 16× cheaper per bug found here. But the result does make `--model sonnet --effort high` the right advice for code whose rules are written down. **Recommend:** no change to the defaults, and a line of advice in the README's scan section.
3. **Next.** (a) Haiku at `high` on invoicing (3 runs, roughly $0.05–0.10 estimated); (b) Sonnet at `high` on rooms (about $0.65); (c) a pause. **Recommend (a).** It's the cheap, fair counterpart, and it decides whether "Haiku is the better buy" survives equal effort at each model's best.

## How to see it working
Free, from the clone:
```
uv run auditor eval invoicing --model sonnet --effort high
uv run auditor eval invoicing --model sonnet --effort medium
uv run pytest tests/test_compare.py tests/test_committed_recordings.py
```
The first two replay the recordings and print 1.00 and 0.77 recall. `docs/results/028-sonnet-effort.md` holds the table.

## Python notes
- **f-strings for labels** (`f"{model} {result.effort}" + (...)`): an f-string plus a conditional expression is the idiomatic one-liner. It's C#'s `$"{model} {effort}" + (feedback ? " + feedback" : "")`. Python's conditional reads value-first: `a if cond else b`.
- **`model_copy(update={...})` in tests:** pydantic models are usually treated as immutable, so a variant for a test is a copy with fields replaced, like C#'s `record with { Effort = "high" }`. Note that `model_copy` skips validation, so it's for tests and trusted data.
- **`str.removeprefix`** (3.9+) strips a prefix only if it's there. The older `lstrip("claude-")` would strip any of those characters, a classic Python trap. It's `s.StartsWith(p) ? s[p.Length..] : s`.
