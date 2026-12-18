# 028: A Sonnet effort sweep on invoicing
Status: Built (2026-12-17); the deviation accepted (see the report). Approved (2026-12-17). Q1–Q2: recommendations accepted (the effort always in the label; 3 runs). The live batch approved: about $0.60–1.20 expected, $3.00 at most.

## Goal
Answer an open question from the 008 report: at `high` effort (its default), does Sonnet 5.5 find invoicing's subtle, written-rule bugs that it missed at `medium`, or are those misses the model's? In 008, Sonnet with checker feedback found B07 in 0 of 3 runs and B10 in 0 of 3, both of which Haiku found far more often.

## Scope
1. **The run:** 3 live runs of Sonnet 5.5 at `high` effort on invoicing, with checker feedback on (the default since 013) and a $1.00 cap per run. The runs are recorded into `tests/recordings/invoicing/`.
2. **Effort in the comparison label:** `config_label` gains the effort, so `high` and `medium` cells can't share a label.
3. **The results:** `docs/results/028-sonnet-effort.md`, made by `auditor compare` from two eval folders:
   - Sonnet `medium` with feedback, replayed from the existing recordings (free);
   - Sonnet `high` with feedback, from the live run.
4. Docs: the report's findings, README "Results so far" if the answer changes the story, PLAN, architecture (the label), and the journal.

## Out of scope
- Other samples, other models, `low` effort, and runs without feedback. One cell answers the question; more can follow if it's interesting.
- Any change to the prompts, the tools, the checker, the schema or an answer key. No existing recording goes stale.
- Changing Auditor's default effort. That would be a separate decision, based on this result.

## Design

### Effort in the label
`config_label(result)` becomes `"<model> <effort>" + (" + feedback" if ...)`, for example `sonnet-5-5 high + feedback` and `haiku-5-5 medium`. The effort is always shown, even the default, so no label is ambiguous (Q1). `EvalResult` already carries `effort`.

Committed results files (`docs/results/008-…`, `015-…`, `018-…`) are historical and aren't regenerated, so they keep their old labels. `test_config_labels` changes to the new form.

### The live run (after approval, in the background)
```
uv run auditor eval invoicing --live --runs 3 --record --model sonnet --effort high --max-budget 1.00
```
- It runs on your Claude Code login: the SDK's estimates, not a charge, but it uses your Sonnet allowance.
- It runs with `run_in_background`, with a Monitor watching for `runs/<stamp>-eval/eval.json`.
- Before committing, the 3 recordings are checked for secrets and personal data: the pre-commit gitleaks hook, a grep for home-folder paths and the key name, and the public-readiness test.
- Then `UPDATE_SNAPSHOTS=1 uv run pytest tests/test_committed_recordings.py`. I'll predict the diff first: three new entries in `recordings.scores.json`, and nothing else moving.

### The comparison
```
uv run auditor eval invoicing --model sonnet --effort medium --out <scratch>/medium
uv run auditor compare <scratch>/medium runs/<stamp>-eval --out docs/results/028-sonnet-effort.md
```
The per-bug table shows B06, B07 and B10 for each effort. The report says whether the difference is bigger than 3 runs can show: a 0 of 3 to 3 of 3 change is a signal, and 1 of 3 to 2 of 3 isn't.

## New dependencies needing approval
None.

| Package | Version | Licence | Why |
|---|---|---|---|
| (none) | | | |

## Live API use and cost
**3 Sonnet 5.5 runs at `high` effort on invoicing**, on your Claude Code login (SDK estimates; no charge on a subscription, but it uses your Sonnet allowance):
- The baseline: Sonnet `medium` with feedback cost $0.43 estimated for 3 runs (about $0.14 a run), at about 16 turns and 16k output tokens a run.
- Expected at `high`: **$0.60–1.20 for the 3 runs** ($0.20–0.40 a run).
- At most: **$3.00** (3 runs at the $1.00 cap each).
- Time: about 15–20 minutes, in the background.
- Nothing else in this spec calls a model.

## Acceptance criteria
- [ ] `config_label` includes the effort (`sonnet-5-5 high + feedback`), and `compare` gives `medium` and `high` cells different labels.
- [ ] 3 Sonnet `high` with-feedback recordings of invoicing are committed. Each was checked for secrets and personal data, and each replays to its live score (`test_committed_recordings`, the pinned snapshot).
- [ ] `docs/results/028-sonnet-effort.md` compares the `medium` and `high` cells, per bug.
- [ ] The report answers the question (effort or model?) with the numbers, and says how far 3 runs can support the answer.
- [ ] Every live run's tokens and estimated cost are in the report. The total stays under $3.00.
- [ ] ruff, ruff format, pyright strict and the full pytest run pass; no existing recording goes stale.

## Test plan
- `test_config_labels` is updated, and a new test checks that two results differing only in effort get different labels.
- The new recordings are pinned by `test_committed_recordings` and `recordings.scores.json`.
- A deliberate break: drop the effort from the label, and the label tests fail.

## Risks and open questions
- **Q1: show the effort always, or only when it isn't `medium`?** **Recommend always.** It's one word, and a label that omits the default invites exactly the confusion this spec exists to fix.
- **Q2: how many runs?** (a) 3, matching the existing cell; (b) 5, steadier, at about 5/3 the cost. **Recommend (a).** If the answer is borderline, 2 more runs can be added later without changing anything else.
- **Risk: `high` runs hit the turn cap (40) or the $1.00 cap.** A capped run still counts and is reported as capped. The report will say if any were.
- **Risk: one noisy cell.** Three runs can only show a large effect. The report will say so plainly rather than overclaim.
- **Risk: usage limits.** If the Sonnet allowance runs out mid-batch, the batch stops. Completed runs are kept and recorded, and the rest can be run later.
