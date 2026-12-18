# Report 029: Haiku at high effort on invoicing
Spec: `specs/029-haiku-effort.md` · Branch: `spec/029-haiku-effort` · Built 2026-12-18

## Summary
**Haiku gains little from `high` effort, and it's still the better buy.** At `high`, Haiku 5.5 with checker feedback found 0.97 of invoicing's planted bugs (1.00, 1.00 and 0.90), against 0.93 at `medium`. The only planted bug that moved was B10, the test that can't fail, which went from 1 of 3 runs to 2 of 3. Three runs can't tell that apart from noise. Precision went from 0.88 to 0.91, with no decoys and nothing invented.

The batch cost **$0.0439 estimated** for 3 runs, against $0.0373 at `medium`. That's just under the spec's expected $0.05–0.10, far under the $0.75 ceiling, and on Ian's subscription, so not charged. That works out at about $0.0015 per bug found, against $0.0209 for Sonnet at `high`: still about **14× cheaper**, for 0.03 less recall. Sonnet at `high` remains the only configuration that found every bug in every run.

No code changed. 909 passed, 10 skipped. 3 recordings added and checked, none stale.

## Added
- 3 recordings: `tests/recordings/invoicing/claude-haiku-5-5-fb-20261218-0930-1.json`, `-0931-1` and `-0932-1` (meta: `claude-haiku-5-5`, `high`, feedback on).
- `recordings.scores.json`: their three entries (recall 1.0, 1.0 and 0.9; precision 0.9091, 0.9091 and 0.9).
- `docs/results/029-haiku-effort.md`: Haiku `medium` and Sonnet `high` (both replayed, free) against Haiku `high` (live), bug by bug.

## Changed
- Docs:
  - README "Results so far" gains a Haiku-effort bullet, and "Which model?" says Haiku's default effort stays at `medium`;
  - PLAN: 029's row, and the Haiku-at-`high` backlog item marked done for invoicing (rooms still open);
  - the spec status.
- The architecture is unchanged: this spec added recordings and docs only, and the 3 new tests are the existing replay test's new cases.

## Deviations from spec
None. The live cost ($0.0439) came in just under the expected range ($0.05–0.10). That's an estimate that was slightly high, not a change to the plan.

## Acceptance criteria
| Criterion | Proved by |
|---|---|
| 3 Haiku `high` recordings committed, checked, each replaying to its live score | the checks below; `test_committed_recordings` (3 new cases), `recordings.scores.json` |
| The two replayed baselines reproduce their committed numbers | Haiku `medium`: 0.93, 381,395 / 31,859 tokens, $0.0373; Sonnet `high`: 1.00, 347,901 / 26,967, $0.6260. Both exact |
| `docs/results/029-haiku-effort.md` compares the three cells per bug | the file |
| The report answers both questions and says how far 3 runs support them | Findings, below |
| Every live run's tokens and cost reported; total under $0.75 | the runs table below: $0.0439 |
| ruff, format, pyright strict, full pytest; no existing recording stale | 909 passed, 10 skipped; clean; the snapshot only gained entries |

## Findings
| | Haiku `medium` + feedback | Haiku `high` + feedback (029) | Sonnet `high` + feedback (028) |
|---|---|---|---|
| Recall | 0.93 (0.90–1.00) | **0.97 (0.90–1.00)** | 1.00 (1.00–1.00) |
| Subtle bugs | 0.87 | 0.93 | 1.00 |
| Textbook bugs | 1.00 | 1.00 | 1.00 |
| Precision | 0.88 | 0.91 | 0.88 |
| B10 found | 1 of 3 | 2 of 3 | 3 of 3 |
| Extras found (E01 / E02) | 1 / 0 of 3 | 2 / 2 of 3 | 3 / 0 of 3 |
| Turns a run (mean) | 20.0 | 20.7 | 19.7 |
| Tokens in / out, 3 runs | 381,395 / 31,859 | 310,765 / 42,727 | 347,901 / 26,967 |
| Est. cost, 3 runs | $0.0373 | $0.0439 | $0.6260 |
| Bugs found, 3 runs | 28 of 30 | 29 of 30 | 30 of 30 |
| Est. cost per bug found | $0.0013 | $0.0015 | $0.0209 |

- **Does Haiku gain at `high`?** Not measurably. B10 going from 1 of 3 to 2 of 3 is the smallest change 3 runs can show, and Haiku without feedback at `medium` already scored 0.97 in 008. Haiku was close to its ceiling on this sample at `medium`. Contrast Sonnet in 028, where two bugs went from 0 of 3 to 3 of 3.
- **Is it still the better buy?** Yes, on invoicing. Per bug found, Haiku at `high` costs about a fourteenth of Sonnet at `high`, and Haiku at `medium` a sixteenth. What Sonnet `high` buys is reliability on the hardest bug: it's the only cell with B10 in every run.
- **What `high` cost Haiku:** about 1.3× the output tokens and 1.2× the estimated cost, for slightly fewer input tokens. Turns barely moved.
- **One interesting extra:** Haiku at `high` found E02, the lost update on concurrent payments, in 2 of 3 runs. No other cell here found it at all. It's a known extra, so it counts neither way, but it's the only sign that `high` made Haiku look somewhere new.
- **How strong is it?** One sample, with written rules, and 3 runs. The answer "little gain" is solid as far as it goes: a large gain wasn't available to find (0.93 to 1.00 at most). Whether `high` helps Haiku where rules are only implied (rooms, 0.67 at `medium`), where there's much more room, is untested.

### The live runs
Each run used Haiku 5.5 at `high` effort with feedback on, the $0.25 cap per run and the 40-turn cap. None was capped.

| Run | Status | Turns | Time | Tokens (input / cache read / cache write / output) | Est. cost | Fed back | Kept |
|---|---|---|---|---|---|---|---|
| 1 | completed | 22 | 67 s | 12 / 78,002 / 36,215 / 15,258 | $0.0158 | no | 13 |
| 2 | completed | 20 | 56 s | 10 / 50,272 / 30,894 / 12,653 | $0.0131 | no | 11 |
| 3 | completed | 20 | 59 s | 12 / 82,424 / 32,924 / 14,816 | $0.0149 | yes (1 would have dropped) | 12 |
| **Total** | | | about 3 min | | **$0.0439** | | |

Each run had one unlisted finding, all of them `test_gap`s: twice "the discount test checks only the net, so the VAT-before-discount bug passes" (`PricingTests.cs:41`), and once "no test covers a second payment that clears the balance". They're the deliberate kind of gap that most unlisted findings have been since 015.

## Review findings (REVIEW_CHECKLIST.md)
- **S7 and P6 (recordings):**
  - a grep of each recording for home-folder paths, user folders, key names, `sk-ant`, and Ian's name and email found 0 matches;
  - gitleaks (commit hook) found no leaks;
  - the public-readiness test passes;
  - the recordings hold only the invoicing sample, which was written for this project.
- **P2:** tests replay the recordings; CI has no key.
- **P4:** every run reported tokens and cost, and stayed under its turn and cost caps.
- **Snapshot prediction:** three new entries (89 lines added), nothing else moved, as predicted.
- **Deliberate break:** changing the pinned recall of run 3 (`-0932-1`) from 0.9 to 1.0 failed `test_committed_recordings` (1 failed, 43 passed). The original file was restored byte for byte.
- **The replay check:** both baselines reproduced their committed numbers exactly before the comparison used them.

## Risks and concerns
- **One sample.** The "little gain" result is on README-written rules, where Haiku had little room left.
- **The cost estimate ran slightly high.** $0.0439 against an expected $0.05–0.10. Haiku's cost rose by 1.2× from `medium` to `high`, not the 1.5–2.5× allowed for.

## Decisions needing approval
**Answered 2026-12-18 (PR #34 merged):**
1. Haiku's default effort stays `medium`.
2. Next: (a), both models at `high` on rooms (spec 030).

1. **Should Haiku's default effort change?** **Recommend no.** `high` cost about 18% more for a gain 3 runs can't distinguish from noise. The README now says the default stays at `medium`.
2. **Next.** (a) Rooms at `high` for both models: 3 Haiku and 3 Sonnet runs (about $0.70 estimated, $3.75 at most at 028's $1.00 and 029's $0.25 caps per run). It answers the question both effort specs left open, on the sample where the rules are only implied and both models have most room to gain. (b) A non-live backlog item, for example scanning `main` for the Security tab, SARIF rule names, or an HTML `eval.md`. (c) A pause. **Recommend (a).** It closes the effort thread in one go.

## How to see it working
Free, from the clone:
```
uv run auditor eval invoicing --model haiku --effort high
uv run auditor eval invoicing --model haiku --effort medium
uv run pytest tests/test_committed_recordings.py
```
The first two replay the recordings and print 0.97 and 0.93 recall. `docs/results/029-haiku-effort.md` holds the table.

## Python notes
No code was written for this spec, so the notes are about the tools used to check it:
- **`json.load` into plain dicts** to read `eval.json`: Python's standard-library JSON gives back `dict` and `list`, not typed objects, like `JsonDocument` or `JObject` in .NET rather than `JsonSerializer.Deserialize<T>`. Auditor itself loads the same file into pydantic models when it needs types. A quick script can just index the dicts.
- **`UPDATE_SNAPSHOTS=1` as an environment switch** for the snapshot test: the Python way of a test with a "record" mode, read with `os.environ.get`. It's the same idea as Verify's `AutoVerify` in .NET snapshot testing.
- **`pytest -k public`** picks tests by a substring of their names, like `dotnet test --filter "FullyQualifiedName~Public"`.
