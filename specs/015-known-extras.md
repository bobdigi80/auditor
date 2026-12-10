# 015: Known extras in answer keys
Status: Built (2026-12-10). Approved 2026-12-10, as drafted: Q1–Q4 recommendations stand (D03 retired to an extra, no re-recording; deliberate test gaps aren't extras; Python extras proven by a pytest under `tests/`; README re-scored, portfolio PR as a follow-up decision).

## Goal
Stop the eval counting real problems against the agent. A **known extra** is a real defect in a sample that wasn't planted. It's recorded in the answer key with proof that it's real, and a finding at it counts **neither for nor against precision**, and not towards recall.

The rule is written so it can't be used to flatter a run: an extra needs a proof, extras are reported separately, and the key's planted bugs and recall never change.

## Scope
- **Schema:** a third kind of key entry, `[[extra]]` (ids `E01`…), beside `[[bug]]` and `[[decoy]]`.
- **Scoring:** a new outcome, `extra`. It's excluded from precision's denominator and from recall. "Extras found" is reported per run and per sample (k of N, like bugs).
- **Triage of every false positive** in the 36 committed recordings: 67 findings (invoicing 22 unlisted, 3 near misses, 3 at decoy D03; rooms 37 unlisted; loans 2 unlisted). Each is grouped by the problem it reports and judged: real defect, test gap, wrong, or duplicate wording. The triage table goes in the report, for review.
- **Extras added** for each problem judged a real defect *and* proven (see "What makes an extra"). That covers the five already named in PLAN and anything else the triage turns up.
- **D03,** the invoicing decoy that sits on a real `OverflowException` bug: handled as Q1 decides.
- **Re-scoring:** `tests/snapshots/recordings.scores.json` regenerated. The diff, recording by recording, goes in the report. A re-scored comparison table goes in `docs/results/015-rescored.md`; the 008 table stays as it was, as a dated result.
- **Docs:** ADR-017 (extends ADR-009 and ADR-011), architecture, README "Results so far" (Q4), PLAN, journal, handoff.

## Out of scope
- Changing any planted bug, its range, or what counts as a hit. Recall stays exactly as it is for every recording, and a test asserts that.
- Re-recording, unless Q1 chooses to fix the sample (option b).
- Changing the portfolio case study's numbers. If the README's numbers change, a small follow-up PR in the portfolio is listed as a decision, not done here.

## Design

### What makes an extra
An extra is added only if all three hold:
1. **It's a real defect,** not a style preference or a missing test the sample was designed without. The sample's deliberate test gaps (the "planted bugs are the kind tests miss" rule) are a judgement call, and the triage table flags them separately (Q2).
2. **It's proven.**
   - **C# samples:** a test in `proofs/` named `Ennn_...` that asserts the wrong behaviour, exactly like a planted bug's proof (ADR-013). It passes while the defect exists. A defect no test can honestly observe (a race, for example) gets a skipped test with an `n/a:` reason, as planted bugs do.
   - **Python (loans):** a test in `tests/` that imports the sample and asserts the behaviour (Q3).
3. **It's not a planted bug's consequence.** A finding at a planted bug's caller is the bug's `also` location, not an extra. Adding `also` locations stays out of scope: it would change recall.

**Why this isn't tuning the benchmark to the run.** An extra can't raise recall. It only removes a penalty, and only where the code is proven wrong. Extras are listed by id with their proofs, and every recording's score diff is in the report. And the same rule applies to every model and configuration at once, so it can't favour the run that found the problem.

### Answer key (`answer_key.py`)
- `Extra(_Entry)`: `id` (`^E\d{2}$`), `file`, `lines`, `anchor`, `description`, plus `category` and `severity` (as a planted bug has, so category agreement can be reported later) and `found_in` (a short provenance note, such as "spec 007 run, unlisted"). No `difficulty` and no `also`.
- `AnswerKey.extras: tuple[Extra, ...] = ()`. In TOML that's `[[extra]]`. The existing rules apply: unique ids, and no overlapping entries in the same file, across bugs, decoys and extras. A key without extras loads as before.
- The shared integrity tests (`tests/test_samples.py`) cover extras too: anchor on the first line, kept by the checker, unreachable through the tools. And every extra in a C# sample has exactly one proof test.

### Scoring (`score.py`)
- `Outcome.EXTRA`. `_entry_at` considers extras alongside bugs and decoys, with the same largest-overlap rule (ADR-011).
- **Precision** = hits / (hits + decoys + near misses + unlisted). Extras appear in neither the numerator nor the denominator, and duplicates stay excluded as today.
- **Near miss** stays defined against planted bugs only. A finding near an extra but not at it is unlisted.
- `RunScore.extras_hit: tuple[str, ...]`, and `SampleSummary.extra_hits: dict[str, int]` (k of N). `eval.md` and `auditor compare` gain an "Extras" column, and the per-sample grid lists extras below the bugs.
- Every recording's **recall is unchanged**, asserted by a test that compares the regenerated snapshot's `recall` and `bugs_hit` with the current ones.

### D03 (Q1)
D03's `catch (FormatException)` misses `OverflowException`. Three options:
- **(a) Retire D03 as a decoy and add the defect as an extra,** with a proof. The sample's code doesn't change, so no re-recording. The decoys go from 3 to 2 for invoicing.
- **(b) Fix the sample** so D03 really is correct (catch both). D03 stays a decoy. That's a code change, so all 12 invoicing recordings go stale and need re-recording: about $0.75 of estimated usage across 12 live runs, each batch approved at the time.
- **(c) Keep D03 as a decoy and add an overlapping extra.** That breaks the no-overlap rule, and a finding there would be both a trap and a credit.

**Recommend (a).** It keeps every recording, and the decoy count drop is honest: D03 was never a decoy.

## New dependencies needing approval
None.

## Live API use and cost
None with Q1 (a). With (b), 12 invoicing re-recordings, about $0.75 estimated, approved per batch.

## Acceptance criteria
- [ ] `[[extra]]` loads with the shared rules (unique ids, no overlaps, first-line anchors); keys without extras load unchanged.
- [ ] `Outcome.EXTRA` is excluded from precision and recall; tested with a key that has a bug, a decoy and an extra.
- [ ] The triage table covers all 67 false positives, each with a judgement and, for extras, the proof's name.
- [ ] Every extra has a proof (C#: `proofs/` `Ennn_` test passing; Python: a test under `tests/`), and the proof tests pass.
- [ ] D03 is handled as Q1 decides.
- [ ] The regenerated snapshot changes no recording's `recall` or `bugs_hit` (test); the report lists each recording's precision before and after.
- [ ] `eval.md`, the CLI summary and `auditor compare` show extras found; `docs/results/015-rescored.md` is written by `auditor compare` from replays.
- [ ] ADR-017; architecture, README, PLAN, journal and handoff updated.
- [ ] pytest, ruff and pyright pass; CI green.

## Test plan
- Unit tests first for the key schema (extras load, ids, overlaps across all three kinds) and scoring (an extra is neither hit nor false positive; precision unchanged by adding an extra no finding touches; a near-miss rule that ignores extras).
- The integrity tests extended to extras.
- Proof tests for each extra.
- The snapshot regenerated, with the recall-unchanged test.
- Deliberate breaks: count `extra` as a false positive, and drop an extra's proof test. Each must fail a test.

## Risks and open questions
- **Q1. D03.** See the Design section. **Recommend (a): retire it to an extra.**
- **Q2. The deliberate test gaps.** Some unlisted findings say "no test covers X". The samples were designed with gaps, so that their own suites pass with the bugs in. Options:
  - (a) not extras: they stay unlisted false positives, and the triage table marks them "test gap (by design)";
  - (b) extras when the gap hides a planted bug or an extra;
  - (c) all of them extras.

  **Recommend (a).** A missing test is a fair review comment, but it isn't a defect in the code. Counting it would blur what "extra" means. The triage table makes the number visible, so it can be revisited.
- **Q3. Proof for Python extras.** loans has no `proofs/` project. Options:
  - (a) a pytest under `tests/` that imports the sample in a subprocess, keeping it out of the agent's reach;
  - (b) a written argument in the key's description only.

  **Recommend (a).** "Every extra is proven" should hold for every language, and loans' 2 unlisted findings may not need it at all.
- **Q4. README "Results so far".** Options:
  - (a) update it to the re-scored precision, with a line saying extras are excluded since spec 015 and a link to both tables;
  - (b) keep 008's numbers.

  **Recommend (a),** plus a small portfolio PR afterwards to update the case study's three precision figures (listed as a decision in the report, not done in this spec).
- **Risk: the triage is my judgement.** Mitigation: the table, with one line of reasoning per group and the proofs. You review it before anything is merged, and the proofs make "real defect" checkable.
- **Risk: precision rises after the fact.** That's the purpose, and it's why recall is pinned unchanged and every change is listed per recording.
