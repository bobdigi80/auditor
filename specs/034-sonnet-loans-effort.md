# 034: Sonnet at high effort on loans
Status: Built (2026-12-20). Approved (2026-12-20). Q1 (a): $0.50 cap a run, $1.50 at most. Q2 (a): new unlisted findings are listed in the report, with a backlog item for a triage spec. The live batch approved.

## Goal
Fill the last empty cell of the effort study. Sonnet 5.5 has been run at `high` on invoicing (028: 0.77 → 1.00) and rooms (030: 0.87 → 0.97), but not on loans, the textbook sample. Loans is also the one sample where Sonnet at `medium` did worst and Haiku best: Sonnet scored 0.67 recall against Haiku's 0.87. Does `high` close that gap on textbook bugs, and what does it cost per bug found against Haiku `high` (0.93 for $0.0198 for 3 runs)?

## Scope
1. **The run:** 3 live runs of Sonnet 5.5 at `high` effort on loans, with checker feedback on and a $0.50 cap per run. They're recorded into `tests/recordings/loans/`.
2. **The results:** `docs/results/034-loans-effort.md`, made by `auditor compare` from three eval folders:
   - Sonnet `medium` with feedback, replayed from 008's recordings (free);
   - Sonnet `high` with feedback, from the live run;
   - Haiku `high` with feedback, replayed from 032's recordings as re-scored by 033 (free), as the reference.
3. Docs: the report's findings, README "Results so far" and "Which model?" if the answer changes the advice, PLAN (backlog and spec table), the architecture's recordings count if it's stated, and the journal.

## Out of scope
- Haiku: it already has `medium` and `high` on loans (032).
- Runs without feedback, other efforts (`max`), and other samples.
- Any change to the code, the prompts, the tools, the checker, the schema or an answer key. This spec adds recordings and docs only, so no existing recording goes stale.
- Triage of any new unlisted findings into known extras. If the runs report real, unplanted defects, the report lists them and a follow-up spec can add them, as 031 did after 030 (see Q2).
- Changing Auditor's default model or effort.

## Design
No code changes. Sonnet 5.5's API default effort is `high`; Auditor's default has been `high` since 032, so `--effort high` is stated only to be explicit.

### What `medium` missed
From the free replay of 008's Sonnet `medium` + feedback recordings (3 runs, $0.2005, 9.0 turns a run):

| Bug | What it is | Sonnet `medium` | Haiku `high` |
|---|---|---|---|
| B02 | mutable default argument shared between members | 0 of 3 | 3 of 3 |
| B10 | `search()` always returns a list, so `is not None` can't fail | 0 of 3 | 3 of 3 |
| B07 | CSV file opened without `with` | 1 of 3 | 3 of 3 |
| B09 | the late-return test asserts nothing | 1 of 3 | 3 of 3 |
| B01 | off-by-one in the fine | 3 of 3 | 1 of 3 |

Every other bug was found in 3 of 3 by both. Sonnet `medium` stopped early (9 turns, against Haiku's 14 at `high`), which is the pattern `high` fixed on invoicing.

### The live run (after approval, in the background)
```
uv run auditor eval loans --live --runs 3 --record --model sonnet --effort high --max-budget 0.50
```
- It runs on your Claude Code login: the SDK's estimates, not a charge, but it uses your allowance.
- It runs with `run_in_background`, with a Monitor watching for `runs/<stamp>-eval/eval.json`. No `src/` edits while it runs.
- Before committing, the 3 recordings are checked for secrets and personal data: the pre-commit gitleaks hook, a grep for home-folder paths and the key name, and the public-readiness test.
- Then `UPDATE_SNAPSHOTS=1 uv run pytest tests/test_committed_recordings.py`. I'll predict the diff first: three new entries in `recordings.scores.json`, and nothing else moving.

### The comparison
```
uv run auditor eval loans --model sonnet --effort medium --out <scratch>/sonnet-medium
uv run auditor eval loans --model haiku --effort high --out <scratch>/haiku-high
uv run auditor compare <scratch>/sonnet-medium/<stamp>-eval runs/<stamp>-eval <scratch>/haiku-high/<stamp>-eval --out docs/results/034-loans-effort.md
```
The two replays were checked while drafting this spec, and are checked again before use: Sonnet `medium` 0.67 recall, 1.00 precision, $0.2005; Haiku `high` 0.93 recall, 1.00 precision, $0.0198.

The report states the cost per bug found for each cell, and says which per-bug changes are bigger than 3 runs can show: 0 of 3 to 3 of 3 is a signal, 1 of 3 to 2 of 3 isn't. It also updates the effort story across all three samples in one small table (recall at `medium` and `high` per model and sample), all from committed recordings.

## New dependencies needing approval
None.

| Package | Version | Licence | Why |
|---|---|---|---|
| (none) | | | |

## Live API use and cost
**3 Sonnet 5.5 runs at `high` effort on loans**, on your Claude Code login (SDK estimates; no charge on a subscription, but it uses your allowance):
- The baseline: Sonnet `medium` with feedback cost $0.2005 estimated for 3 runs (about $0.067 a run), at 9 turns and about 2.9k output tokens a run.
- At `high`, Sonnet's cost rose by about 1.5× on invoicing (028) and 1.75× on rooms (030). Loans' `medium` runs stopped unusually early, so the rise could be larger here. Expected: **$0.30–0.50 for the 3 runs**.
- At most: **$1.50** (3 runs at the $0.50 cap each, about 7× a `medium` run).
- Time: about 3–5 minutes, in the background.
- Nothing else in this spec calls a model.

## Acceptance criteria
- [ ] 3 Sonnet `high` recordings of loans, with feedback, are committed. Each was checked for secrets and personal data, and each replays to its live score (`test_committed_recordings`, the pinned snapshot).
- [ ] The two replayed baselines reproduce the numbers above before they're used.
- [ ] `docs/results/034-loans-effort.md` compares Sonnet `medium`, Sonnet `high` and Haiku `high`, all with feedback, per bug.
- [ ] The report answers both questions (does Sonnet gain at `high` on textbook bugs? how does it compare per bug found with Haiku `high`?) with the numbers, and says how far 3 runs can support the answers.
- [ ] Every live run's tokens and estimated cost are in the report. The total stays under $1.50.
- [ ] ruff, ruff format, pyright strict and the full pytest run pass; no existing recording goes stale.

## Test plan
- The new recordings are pinned by `test_committed_recordings` and `recordings.scores.json`.
- No code changes, so no new unit tests. A deliberate break: change one new recording's pinned recall in `recordings.scores.json`, and the snapshot test fails.

## Risks and open questions
- **Q1: the per-run cap.** (a) $0.50, about 7× a `medium` run, at most $1.50; (b) $1.00, as in 028 and 030, at most $3.00. **Recommend (a).** Loans is the smallest sample; Sonnet's `high` runs so far averaged about $0.21 on invoicing and $0.19 on rooms. A capped run still counts and the report says so.
- **Q2: new unlisted findings.** If Sonnet at `high` reports real defects nobody planted (as on rooms in 030), (a) list them in the report and leave the key alone, with a backlog item for a triage spec; or (b) triage them in this spec. **Recommend (a).** A key change needs its own approval (CLAUDE.md), and 030/031 showed the split works.
- **Risk: precision falls,** as it did for both models on rooms at `high`. Loans' tests are thin, so test-gap findings are likely. The report will separate real defects from noise rather than quote one number.
- **Risk: one noisy cell.** Three runs can only show a large effect. The report will say so plainly rather than overclaim.
