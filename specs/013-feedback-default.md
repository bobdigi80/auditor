# 013: Checker feedback on by default
Status: Built (2026-12-09). Approved 2026-12-09. Q1–Q2: recommendations accepted (always name the feedback mode; `checker_feedback` a required keyword on `AuditTools`, `agent_hash` and `recordings_for`).

## Goal
Make checker feedback (spec 008, ADR-014) the default for `auditor scan` and `auditor eval`, with `--no-checker-feedback` to turn it off. Spec 008 showed it never hurt precision, costs at most one turn, and turned all 12 of Sonnet's misplaced-line drops into hits (008 report, decision 2).

## Scope
- `ScanSettings.checker_feedback` defaults to `True`.
- The CLI flag becomes a pair, `--checker-feedback/--no-checker-feedback`, defaulting to on, on both `scan` and `eval`. The old `--checker-feedback` spelling still works.
- `auditor eval` with no flags replays the Haiku feedback recordings (`*-fb-*`, 9 committed in 008). `--no-checker-feedback` replays the original 9 baseline recordings.
- A new ADR-015 that supersedes ADR-014's "opt-in, off by default". Its single-round mechanism is unchanged.
- Docs: README (run steps and "Which model?"), architecture (Configuration, Checker feedback), PLAN backlog item marked done, journal, handoff.

## Out of scope
- Any change to what feedback does: the reply text, the single round, the tool description, the checker's rules (ADR-008) or the scoring (ADR-011).
- The default model (stays Haiku, 008 decision 3) and the default budget (stays $0.50).
- Re-recording anything. All four configurations are already recorded.
- `auditor compare`. Its labels describe a configuration ("haiku", "haiku + feedback"), not the default, so they stay as they are.

## Design

### Defaults: where they flip and where they don't
| Place | Today | After | Why |
|---|---|---|---|
| `ScanSettings.checker_feedback` | `False` | `True` | The one place the product default lives. |
| CLI `--checker-feedback` (scan, eval) | flag, off | `--checker-feedback/--no-checker-feedback`, on | Follows `ScanSettings`. |
| `AuditTools(root, checker_feedback=...)` | keyword, default `False` | **required keyword, no default** | Internal. A silent default here is how a test or caller ends up in the wrong mode without noticing. |
| `agent_hash(root, checker_feedback=...)` | keyword, default `False` | **required keyword, no default** | Same reason. The hash picks which recordings are fresh, so the mode should always be explicit. |
| `recordings_for(..., checker_feedback=...)` | keyword, default `False` | **required keyword, no default** | Same reason. |
| `RecordingMeta.checker_feedback` | `False` | **stays `False`** | It describes files already committed. The 9 baseline recordings and every earlier one have no such field and were made without feedback. |
| `ScanResult.checker_feedback` | `False` | **stays `False`** | Same: it describes `result.json` files written before 008. |

The two `False` defaults that stay are about reading old data, not about what a new run does. Each gets a one-line comment saying so.

### What changes at run time
- **Nothing for any existing recording.** Replay builds its settings from each recording's meta (`tests/test_committed_recordings.py`), so all 36 still replay in their own mode with the same scores. `tests/snapshots/recordings.scores.json` doesn't change.
- **A plain `auditor eval`** replays 9 Haiku feedback recordings instead of 9 baseline ones. Its numbers change accordingly (from the 008 table: loans, invoicing and rooms with feedback). That's the intended effect, and the README says so.
- **A plain `auditor scan`** runs in feedback mode: one extra turn at most when the checker would drop something.

### Output wording
- **Scan summary:** unchanged. It already prints a "checker feedback:" line when on. When off, it gains one line, `checker feedback: off`, so a run's mode is always visible.
- **Eval header line:** today it adds ", checker feedback" when on. It will say which mode either way: `(replay, claude-haiku-5-5, medium, checker feedback)` or `(..., no checker feedback)` (Q1).
- **The "no recordings" problem message:** says "with checker feedback" or "without checker feedback", never neither, so it's clear which set was looked for.

### Tests
- The ADR-014 pin (`test_without_feedback_the_agent_hash_is_unchanged`) stays, now calling `agent_hash(ROOT, checker_feedback=False)` explicitly. The "off" agent is still byte-for-byte the pre-008 agent.
- **New:** `ScanSettings().checker_feedback is True`, and the CLI with no flag passes `True` to `run_scan`. `--no-checker-feedback` passes `False`. `--checker-feedback` still parses.
- **New:** `auditor eval` with no flags replays the committed `-fb` Haiku recordings; with `--no-checker-feedback`, the baseline ones. Both are free replays, checked against the pinned scores.
- **Existing tests that mean "feedback off"** (for example `SETTINGS` in `test_run.py` and `test_recordings.py`, and the `ScanSettings()` live-fake runs in `test_eval.py`) are updated to say `checker_feedback=False` where off-mode is what they test. Tests that don't care stay on the default. The build lists each changed test in the report.

## New dependencies needing approval
None.

## Live API use and cost
None. Every check replays committed recordings or uses the fake client.

## Acceptance criteria
- [ ] `auditor scan` and `auditor eval` run with checker feedback unless `--no-checker-feedback` is given; `--checker-feedback` is still accepted.
- [ ] `AuditTools`, `agent_hash` and `recordings_for` take `checker_feedback` as a required keyword; pyright strict passes.
- [ ] `RecordingMeta` and `ScanResult` still read files without the field as `checker_feedback = False`.
- [ ] The off-mode agent hash still equals the pinned pre-008 hash.
- [ ] A plain `auditor eval` replays the 9 Haiku `-fb` recordings, and `--no-checker-feedback` the 9 baseline ones, both matching their pinned scores.
- [ ] All 36 committed recordings replay unchanged; `recordings.scores.json` has no diff.
- [ ] Scan and eval output name the feedback mode either way.
- [ ] ADR-015 added, superseding ADR-014's default only; architecture, README, PLAN, journal and handoff updated.
- [ ] pytest, ruff (lint and format) and pyright pass.

## Test plan
Unit tests for the defaults and the CLI flag pair (typer's `CliRunner`, with `run_scan` and `run_eval` monkeypatched as today). Replay tests for the two `eval` defaults against committed recordings. The existing committed-recordings test proves nothing else moved. A deliberate break for the review: flip `ScanSettings`' default back to `False` and confirm the new default tests fail.

## Risks and open questions
- **Q1. Eval header wording when feedback is off.** Options:
  - (a) always name the mode: "checker feedback" or "no checker feedback";
  - (b) name it only when it differs from the default (so "no checker feedback" appears, "checker feedback" doesn't).

  **Recommend (a).** Saved `eval.md` files outlive defaults, and (b) would make two files that look alike mean different things depending on when they were made.
- **Q2. Required keywords on the internal functions.** Options:
  - (a) make `checker_feedback` required on `AuditTools`, `agent_hash` and `recordings_for`;
  - (b) flip their defaults to `True` to match `ScanSettings`;
  - (c) leave their defaults at `False`.

  **Recommend (a).** It's the change most likely to touch tests, and that's the point: every call site states its mode. (c) leaves the internals disagreeing with the product default, and (b) silently changes what existing tests check.
- **Risk: a plain `auditor eval` now reports different numbers.** Anyone comparing with an old `eval.md` will see a change that isn't a regression. Mitigation: the README and the journal say so, and the eval header names the mode (Q1).
- **Risk: `ScanResult.checker_feedback` defaults to `False` while the product defaults to `True`.** That's correct (old files had no feedback), but it reads oddly. Mitigation: a comment on the field.
