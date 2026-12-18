# 032: High effort by default
Status: Built (2026-12-18); deviations 1–2 accepted (see the report). Approved (2026-12-18). Q1–Q2: recommendations accepted (no-feedback replays need `--effort medium`, documented; the Action follows the default). The live batch approved: about $0.02–0.04 expected, $0.75 at most.

## Goal
Make `high` the default effort for `scan`, `eval` and the Action, as decided after 031. Across specs 029–031, Haiku at `high` matched `medium` on invoicing (0.97 against 0.93, within noise). On rooms, where the rules are only implied, it rose from 0.67 to 0.83 recall. After 031's triage, every precision point it lost there was a true test gap or a correct finding. It costs under a cent more a scan. The model stays Haiku.

## Scope
1. **The default:** `ScanSettings.effort` becomes `"high"`. The CLI options already read their defaults from `ScanSettings`, so `scan` and `eval` follow. The Action passes no effort, so it follows too (Q2).
2. **Loans recordings at the new default:** 3 live Haiku runs at `high` with feedback on loans, recorded. Invoicing (029) and rooms (030) already have them, so a plain `auditor eval` replays all three samples again. The report compares them with loans' `medium` cell (3 runs is a small extra data point: textbook bugs).
3. **Tests:** the 9 tests that pin `medium` as the default change to `high` (listed below), and a new test checks that a plain `auditor eval` replays all three samples with no problem.
4. **Docs:**
   - README: the scan defaults, the options table, "Which model?", and a line on replaying without feedback (Q1);
   - architecture: the CLI defaults;
   - ADR-027;
   - PLAN, the report and the journal.

## Out of scope
- The default model (stays Haiku), the caps (`--max-turns 40`, `--max-budget 0.50`) and checker feedback (stays on).
- An `effort` input for the Action. The Action follows the CLI default, and an input can come later if anyone needs one.
- Recording Haiku `high` without feedback for any sample (Q1).
- 031's E05 `also` at `Waitlist.cs:39`, which waits for the next rooms key change. This spec doesn't touch a key.

## Design

### The default
`agent/options.py`: `effort: Effort = "high"`. Nothing else in `src/` holds the default: the CLI's `--effort` default is `DEFAULTS.effort`. With the default flipped, these 9 tests fail on the old value, and each changes to expect `high`:
- `tests/agent/test_options.py::test_default_settings`
- `tests/test_cli_scan.py::test_progress_goes_to_stderr`
- `tests/test_terminal_output.py::test_the_start_line_shows_the_caps`
- `tests/test_eval.py::test_the_summary_and_report` and `::test_checker_feedback_reaches_the_agent_and_the_report` (fake model; header text only)
- `tests/test_feedback_default.py`: `test_a_plain_eval_replays_the_committed_recordings_of_its_mode` and `test_the_no_recordings_problem_names_the_mode`, both cases of each

For the `[default]` case, `test_feedback_default.py`'s plain eval then replays loans' new Haiku `high` recordings. The `[off]` case is decided by Q1.

### The live runs (after approval, in the background)
```
uv run auditor eval loans --live --runs 3 --record --model haiku --effort high --max-budget 0.25
```
- They run on your Claude Code login: the SDK's estimates, not a charge.
- The usual checks before committing:
  - gitleaks;
  - a grep for home-folder paths, the key name and personal details;
  - the public-readiness test;
  - then `UPDATE_SNAPSHOTS=1`, predicted first as three new entries and nothing else moving.
- First, the `medium` baseline is replayed and checked against its committed numbers (0.87, $0.0187).

### ADR-027
High effort by default. The context is specs 028–031. The options considered: keep `medium`; switch Haiku to `high`; switch to Sonnet at `high` (best recall, about 9–14× the cost per bug found). The consequences: about 1.2–1.5× the cost a scan, more findings to read, and recordings for the default needed for every sample.

## New dependencies needing approval
None.

| Package | Version | Licence | Why |
|---|---|---|---|
| (none) | | | |

## Live API use and cost
**3 Haiku 5.5 runs at `high` on loans**, on your Claude Code login (SDK estimates; no charge on a subscription):
- The baseline: Haiku `medium` with feedback cost $0.0187 for 3 runs.
- Expected at `high`: **$0.02–0.04** (Haiku rose 1.2× on invoicing and 1.5× on rooms).
- At most: **$0.75** (3 × $0.25).
- Time: about 2–3 minutes.

**Afterwards:** every default scan, and every Action run on a labelled pull request, uses `high`. From 029–030, that's about $0.015–0.019 a scan estimated, against $0.012 at `medium`, on samples of this size.

## Acceptance criteria
- [ ] `ScanSettings().effort == "high"`, and `scan` and `eval` print `high` in their start lines by default.
- [ ] 3 Haiku `high` recordings of loans, with feedback, are committed and checked, each replaying to its live score.
- [ ] A plain `auditor eval` (no options) replays all three samples with no problem, proved by a test.
- [ ] The 9 tests above expect `high`, and the `[off]` case behaves as Q1 decides.
- [ ] README, architecture and ADR-027 state the new default. No doc still says `medium` is the default.
- [ ] Every live run's tokens and cost are in the report. The total stays under $0.75.
- [ ] ruff, ruff format, pyright strict and the full pytest run pass.

## Test plan
- The updated tests above, plus `test_a_plain_eval_replays_every_sample`: plain `auditor eval` exits 0, and every sample has runs and no problem.
- Deliberate breaks:
  - (1) set the default back to `medium`: the default-settings test and the new plain-eval test fail;
  - (2) move one loans `high` recording aside: the plain-eval test reports loans' "no recordings" problem.

## Risks and open questions
- **Q1: replaying without feedback.** No sample has Haiku `high` recordings without feedback, so `auditor eval --no-checker-feedback` would report "no recordings" for every sample unless given `--effort medium`.
  - (a) Accept that. The `[off]` test passes `--effort medium` explicitly, and the README says no-feedback recordings exist at `medium` only. It's a comparison mode, not daily use.
  - (b) Also record Haiku `high` without feedback on all three samples: 9 runs, about $0.10.

  **Recommend (a).**
- **Q2: the Action.** It passes no `--effort`, so it moves to `high` with the CLI. (a) Follow the default; (b) pin it at `medium` in `action.yml`. **Recommend (a).** The same reasoning applies to pull requests, and the cost stays about 2 cents a run.
- **Risk: more findings to read.** At `high`, Haiku kept 17–19 findings a run on rooms (030). The README will say that the extra ones are mostly test gaps.
- **Risk: loans at `high` could move precision too.** The report will triage any unlisted findings by hand, as in 030, but won't change loans' key. That would need its own approval.
