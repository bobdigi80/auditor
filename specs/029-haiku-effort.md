# 029: Haiku at high effort on invoicing
Status: Built (2026-12-18). Approved (2026-12-18). Q1–Q2: recommendations accepted (invoicing only; 3 runs). The live batch approved: about $0.05–0.10 expected, $0.75 at most.

## Goal
Spec 028's fair counterpart. At `high` effort, Sonnet 5.5 found all 10 invoicing bugs in every run, so the 008 comparison, held at `medium`, undersold it. Does Haiku 5.5 gain too at `high`, and is it still the better buy per bug found when both models run at `high`? At `medium` with feedback, Haiku scored 0.93 for $0.0373 for 3 runs. Its one weak spot was B10, the test that can't fail, found in 1 of 3 runs.

## Scope
1. **The run:** 3 live runs of Haiku 5.5 at `high` effort on invoicing, with checker feedback on and a $0.25 cap per run. They're recorded into `tests/recordings/invoicing/`.
2. **The results:** `docs/results/029-haiku-effort.md`, made by `auditor compare` from three eval folders:
   - Haiku `medium` with feedback, replayed from the existing recordings (free);
   - Haiku `high` with feedback, from the live run;
   - Sonnet `high` with feedback, replayed from 028's recordings (free), as the reference.
3. Docs: the report's findings, README "Results so far" and "Which model?" if the answer changes the advice, PLAN (backlog), and the journal.

## Out of scope
- Other samples (rooms, loans), other efforts, and runs without feedback (see Q1).
- Any change to the code, the prompts, the tools, the checker, the schema or an answer key. 028 already put the effort in the comparison label, so this spec adds recordings and docs only. No existing recording goes stale.
- Changing Auditor's default model or effort. That's a separate decision, based on this result.

## Design
No code changes. Haiku 5.5 accepts `low` to `max` effort, and its API default is `medium`, which is also Auditor's default.

### The live run (after approval, in the background)
```
uv run auditor eval invoicing --live --runs 3 --record --model haiku --effort high --max-budget 0.25
```
- It runs on your Claude Code login: the SDK's estimates, not a charge, but it uses your allowance.
- It runs with `run_in_background`, with a Monitor watching for `runs/<stamp>-eval/eval.json`.
- Before committing, the 3 recordings are checked for secrets and personal data: the pre-commit gitleaks hook, a grep for home-folder paths and the key name, and the public-readiness test.
- Then `UPDATE_SNAPSHOTS=1 uv run pytest tests/test_committed_recordings.py`. I'll predict the diff first: three new entries in `recordings.scores.json`, and nothing else moving.

### The comparison
```
uv run auditor eval invoicing --model haiku --effort medium --out <scratch>/haiku-medium
uv run auditor eval invoicing --model sonnet --effort high --out <scratch>/sonnet-high
uv run auditor compare <scratch>/haiku-medium runs/<stamp>-eval <scratch>/sonnet-high --out docs/results/029-haiku-effort.md
```
First, the two replays are checked against their committed numbers (0.93 and $0.0373 for Haiku `medium`; 1.00 and $0.6260 for Sonnet `high`), as in 028.

The report states the cost per bug found for each cell. It says whether any per-bug change is bigger than 3 runs can show: 0 of 3 to 3 of 3 is a signal, 1 of 3 to 2 of 3 isn't.

## New dependencies needing approval
None.

| Package | Version | Licence | Why |
|---|---|---|---|
| (none) | | | |

## Live API use and cost
**3 Haiku 5.5 runs at `high` effort on invoicing**, on your Claude Code login (SDK estimates; no charge on a subscription, but it uses your allowance):
- The baseline: Haiku `medium` with feedback cost $0.0373 estimated for 3 runs (about $0.012 a run), at about 20 turns and 10.6k output tokens a run.
- Expected at `high`: **$0.05–0.10 for the 3 runs**. Sonnet's cost rose by about 1.5× from `medium` to `high`; this allows for Haiku rising by up to about 2.5×.
- At most: **$0.75** (3 runs at the $0.25 cap each).
- Time: about 3–5 minutes, in the background.
- Nothing else in this spec calls a model.

## Acceptance criteria
- [ ] 3 Haiku `high` recordings of invoicing, with feedback, are committed. Each was checked for secrets and personal data, and each replays to its live score (`test_committed_recordings`, the pinned snapshot).
- [ ] The two replayed baselines reproduce their committed numbers before they're used.
- [ ] `docs/results/029-haiku-effort.md` compares Haiku `medium`, Haiku `high` and Sonnet `high`, all with feedback, per bug.
- [ ] The report answers both questions (does Haiku gain at `high`? is it still the better buy per bug found?) with the numbers, and says how far 3 runs can support the answers.
- [ ] Every live run's tokens and estimated cost are in the report. The total stays under $0.75.
- [ ] ruff, ruff format, pyright strict and the full pytest run pass; no existing recording goes stale.

## Test plan
- The new recordings are pinned by `test_committed_recordings` and `recordings.scores.json`.
- No code changes, so no new unit tests. A deliberate break: change one new recording's pinned recall in `recordings.scores.json`, and the snapshot test fails.

## Risks and open questions
- **Q1: invoicing only, or rooms too?** (a) Invoicing only, as decided in 028 (about $0.05–0.10); (b) also 3 runs on rooms, where the rules are only implied and Haiku scored 0.67 at `medium` (about another $0.05–0.10, at most $0.75 more). **Recommend (a).** It answers the question 028 raised. Rooms belongs with the Sonnet-on-rooms backlog item, so both models get compared there in one go.
- **Q2: how many runs?** (a) 3, matching the other cells; (b) 5. **Recommend (a).** Haiku is cheap enough to add 2 more runs later if the result is borderline.
- **Risk: `high` runs hit the turn cap (40).** Haiku used about 20 turns a run at `medium`. A capped run still counts, and the report says if any were.
- **Risk: Haiku's long-prompt price.** Haiku costs 5× more per input token above 100K tokens in one request. Invoicing requests have stayed well below that, but if a `high` run reads much more, the cost estimate could jump. The $0.25 cap bounds it.
- **Risk: one noisy cell.** Three runs can only show a large effect. The report will say so plainly rather than overclaim.
