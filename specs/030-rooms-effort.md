# 030: Both models at high effort on rooms
Status: Built (2026-12-18). Approved (2026-12-18). Q1–Q2: recommendations accepted (both models in one batch; 3 runs each). The live batch approved: about $0.50–0.80 expected, $3.75 at most.

## Goal
Close the effort question that 028 and 029 left open, on the sample where the rules are only implied. On invoicing, whose rules are written in a README, `high` effort took Sonnet 5.5 from 0.77 to 1.00 recall (028) but moved Haiku 5.5 only from 0.93 to 0.97 (029). Rooms is where both models have the most room to gain. At `medium` with feedback, Haiku scored 0.67 and Sonnet 0.87. Neither found B10 (search tests that never exercise the overlap check) in any run, and Haiku found B03 (an exception rethrown without its inner exception) in 0 of 3, and B04 and B07 (two off-by-one comparisons against intent implied elsewhere in the code) in 1 of 3 each.

## Scope
1. **The runs:** 3 live runs each of Haiku 5.5 and Sonnet 5.5 at `high` effort on rooms, with checker feedback on. The caps per run are $0.25 for Haiku (as in 029) and $1.00 for Sonnet (as in 028). The runs are recorded into `tests/recordings/rooms/`.
2. **The results:** `docs/results/030-rooms-effort.md`, made by `auditor compare` from four eval folders, all with feedback:
   - Haiku `medium` and Sonnet `medium`, replayed from the existing recordings (free);
   - Haiku `high` and Sonnet `high`, from the live runs.
3. Docs: the report's findings, README "Results so far" and "Which model?" if the answer changes the advice, PLAN (backlog), and the journal.

## Out of scope
- Loans (textbook bugs only), other efforts, and runs without feedback.
- Any change to the code, the prompts, the tools, the checker, the schema or an answer key. That includes the known capacity hole in `Waitlist` (a PLAN backlog item): if a run reports it, it's an unlisted finding, not a key change. No existing recording goes stale.
- Changing Auditor's default model or effort. That's a separate decision, based on this result.

## Design
No code changes. Both models accept `high`. It's Sonnet's API default, and Haiku runs at `medium` by default.

### The live runs (after approval, in the background, one after the other)
```
uv run auditor eval rooms --live --runs 3 --record --model haiku --effort high --max-budget 0.25
uv run auditor eval rooms --live --runs 3 --record --model sonnet --effort high --max-budget 1.00
```
- They run on your Claude Code login: the SDK's estimates, not a charge, but they use your allowance.
- They run as one background command, Haiku first. If the Sonnet batch hits a usage limit, the Haiku runs and any finished Sonnet runs are kept.
- Before committing, the 6 recordings are checked for secrets and personal data: the pre-commit gitleaks hook, a grep for home-folder paths, the key name and personal details, and the public-readiness test.
- Then `UPDATE_SNAPSHOTS=1 uv run pytest tests/test_committed_recordings.py`. I'll predict the diff first: six new entries in `recordings.scores.json`, and nothing else moving.

### The comparison
```
uv run auditor eval rooms --model haiku --effort medium --out <scratch>/haiku-medium
uv run auditor eval rooms --model sonnet --effort medium --out <scratch>/sonnet-medium
uv run auditor compare <the four eval folders> --out docs/results/030-rooms-effort.md
```
First, the two replays are checked against their committed numbers (Haiku `medium`: 0.67, $0.0361; Sonnet `medium`: 0.87, $0.3312, both from `docs/results/015-rescored.md`), as in 028 and 029.

The report gives the cost per bug found for each cell, and reads the four cells together with 028 and 029. Does `high` help each model more where rules are implied than where they're written down? It says whether each per-bug change is bigger than 3 runs can show: 0 of 3 to 3 of 3 is a signal, and 1 of 3 to 2 of 3 isn't.

## New dependencies needing approval
None.

| Package | Version | Licence | Why |
|---|---|---|---|
| (none) | | | |

## Live API use and cost
**3 Haiku 5.5 and 3 Sonnet 5.5 runs at `high` effort on rooms**, on your Claude Code login (SDK estimates; no charge on a subscription, but it uses your allowance):
- The baselines, with feedback at `medium`, 3 runs each: Haiku $0.0361 (22 turns a run), Sonnet $0.3312 (16 turns a run).
- At `high`, the cost rose by about 1.2× for Haiku on invoicing (029) and 1.5× for Sonnet (028). Expected here: Haiku **$0.04–0.09**, Sonnet **$0.45–0.70**, so **about $0.50–0.80 in all**.
- At most: **$3.75** (3 × $0.25 + 3 × $1.00).
- Time: about 6–10 minutes, in the background.
- Nothing else in this spec calls a model.

## Acceptance criteria
- [ ] 3 Haiku `high` and 3 Sonnet `high` recordings of rooms, with feedback, are committed. Each was checked for secrets and personal data, and each replays to its live score (`test_committed_recordings`, the pinned snapshot).
- [ ] The two replayed baselines reproduce their committed numbers before they're used.
- [ ] `docs/results/030-rooms-effort.md` compares all four cells, per bug.
- [ ] The report answers, for each model, whether `high` helps on rooms, and how that compares with invoicing. It gives the cost per bug found for each cell and says how far 3 runs can support the answers.
- [ ] Every live run's tokens and estimated cost are in the report. The total stays under $3.75.
- [ ] ruff, ruff format, pyright strict and the full pytest run pass; no existing recording goes stale.

## Test plan
- The new recordings are pinned by `test_committed_recordings` and `recordings.scores.json`.
- No code changes, so no new unit tests. A deliberate break: change one new recording's pinned recall in `recordings.scores.json`, and the snapshot test fails.

## Risks and open questions
- **Q1: one spec for both models, or Haiku first and then decide on Sonnet?** (a) Both in one batch, as above; (b) Haiku only first (about $0.05), then Sonnet only if Haiku moves. **Recommend (a).** The question is about both models, and Sonnet's result matters whichever way Haiku goes.
- **Q2: how many runs?** (a) 3 a model, matching the other cells; (b) 5. **Recommend (a).** More runs can be added to either cell later if a result is borderline.
- **Risk: `high` runs hit the turn cap (40).** Haiku used about 22 turns a run on rooms at `medium`. A capped run still counts, and the report says if any were.
- **Risk: Haiku's long-prompt price.** Haiku costs 5× more per input token above 100K tokens in one request. Rooms requests have stayed well below that. The $0.25 cap bounds it anyway.
- **Risk: usage limits.** If the allowance runs out mid-batch, completed runs are kept and recorded, and the rest can be run later.
- **Risk: one noisy cell.** Three runs can only show a large effect. The report will say so plainly rather than overclaim.
