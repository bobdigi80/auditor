# Report 034: Sonnet at high effort on loans
Spec: `specs/034-sonnet-loans-effort.md` · Branch: `spec/034-sonnet-loans-effort` · Built 2026-12-20

## Summary
**At `high` effort, Sonnet 5.5 went from 0.67 to 0.93 recall on loans, the textbook sample, with precision still 1.00.** It found the two bugs it missed in every `medium` run (B02, the shared mutable default, and B10, the test check that can't fail) in 3 of 3 runs. It now matches Haiku at `high` (0.93), at about **18× Haiku's estimated cost per bug found** ($0.0130 against $0.0007).

That fills the last cell of the effort study: both models at both efforts on all three samples. Sonnet gained on every sample at `high`, and the gain was biggest here, where it had done worst.

The 3 live runs cost **$0.3636 estimated**, inside the expected $0.30–0.50 and well under the $1.50 cap. 936 passed, 10 skipped. 3 recordings added and checked, none stale.

## Added
- 3 recordings: `tests/recordings/loans/claude-sonnet-5-5-fb-20261220-0853-1.json`, `-0854-1` and `-0855-1` (meta: `claude-sonnet-5-5`, `high`, feedback on), and their 3 entries in `recordings.scores.json`.
- `docs/results/034-loans-effort.md`: Sonnet `medium`, Sonnet `high` and Haiku `high` on loans, all with feedback, per bug.
- This report.

## Changed
- README: a "Results so far" bullet for loans at `high`, and one sentence in "Which model?".
- PLAN: 034's row, and the backlog item "Sonnet at `high` on rooms and loans" marked done.
- The journal; the spec status.
- No code, prompt, tool, checker, schema or answer-key change.

## Deviations from spec
None.

## Acceptance criteria
| Criterion | Proved by |
|---|---|
| 3 Sonnet `high` recordings committed, checked, each replaying to its live score | the checks under Review findings; `test_committed_recordings` (3 new cases) |
| The two replayed baselines reproduce their numbers before use | both replays: Sonnet `medium` 0.67 / 1.00 / $0.2005; Haiku `high` 0.93 / 1.00 / $0.0198, exactly |
| `docs/results/034-loans-effort.md` compares the three cells per bug | the file |
| The report answers both questions with numbers and says how far 3 runs support them | Findings below |
| Every live run's tokens and cost reported; total under $1.50 | the runs table: $0.3636 |
| ruff, format, pyright strict, full pytest; no recording stale | 936 passed, 10 skipped; clean; the snapshot diff adds only the 3 new entries |

## Findings

### Loans, with feedback, 3 runs per cell
| | Sonnet `medium` (008, replayed) | Sonnet `high` (034) | Haiku `high` (032/033, replayed) |
|---|---|---|---|
| Recall | 0.67 (0.60–0.80) | **0.93** (0.80–1.00) | 0.93 (0.90–1.00) |
| Precision | 1.00 | 1.00 | 1.00 |
| Turns a run (mean) | 9.0 | 13.0 | 14.0 |
| Tokens in / out, 3 runs | 101,496 / 8,753 | 146,935 / 17,515 | 131,535 / 19,154 |
| Est. cost, 3 runs | $0.2005 | $0.3636 | $0.0198 |
| Bugs found, 3 runs | 20 | 28 | 28 |
| Est. cost per bug found | $0.0100 | $0.0130 | $0.0007 |

**Does Sonnet gain at `high` on textbook bugs? Yes, clearly.**
- B02 (mutable default) and B10 (`is not None` on a list) went from **0 of 3 to 3 of 3**. That's the size of change 3 runs can show.
- B07 (file opened without `with`) and B09 (the test that asserts nothing) went from 1 of 3 to 3 of 3. That's suggestive, not proven.
- B01 (3 → 2 of 3) and B05 (3 → 2 of 3) dipped, both in run 3. That's within noise.
- At `medium`, Sonnet stopped after 9 turns. At `high` it took 13 in every run and wrote twice the output. That's the same pattern as invoicing (028): `medium` reads less and stops sooner.

**How does it compare with Haiku at `high`? The same recall, for about 18× the cost per bug found.**
- Both cells found 28 of 30 bug-chances, and neither kept a wrong finding.
- They miss different things. Sonnet found B01, the fine's off-by-one, in 2 of 3 runs. Haiku has never found it at line 81, and its one credit is the 033 `also` at line 90. Haiku found B05, the bare `except`, in every run.
- So on textbook code Sonnet buys nothing Haiku doesn't, except B01. The README's advice doesn't change: Haiku by default, and Sonnet at `high` where the rules are written down or only implied.

### The effort study, complete (recall, with feedback, 3 runs per cell)
| Sample | Haiku `medium` | Haiku `high` | Sonnet `medium` | Sonnet `high` |
|---|---|---|---|---|
| loans (textbook) | 0.87 | 0.93 | 0.67 | 0.93 |
| invoicing (written rules) | 0.93 | 0.97 | 0.77 | 1.00 |
| rooms (implied rules) | 0.67 | 0.83 | 0.87 | 0.97 |

All from committed recordings, on the current keys. Loans Haiku `high` is 0.93 since 033's `also`; the other cells are as in 028–033. Sonnet's `medium` weakness on loans and invoicing was effort, not the model. At `high`, Sonnet is at or above Haiku on every sample.

### No new findings to triage
Every kept finding in the 3 runs was a planted bug: no decoys, near misses, unlisted findings or extras. So Q2's case didn't arise, and there's nothing to add to the backlog.

### The live runs
Each run used Sonnet 5.5 at `high` effort, feedback on, the $0.50 cap per run and the 40-turn cap. None was capped.

| Run | Status | Turns | Time | Tokens (input / cache read / cache write / output) | Est. cost | Fed back | Kept | Recall / precision |
|---|---|---|---|---|---|---|---|---|
| 1 | completed | 13 | 40 s | 10 / 32,811 / 17,593 / 6,611 | $0.1399 | 2 | 11 | 1.00 / 1.00 |
| 2 | completed | 13 | 32 s | 10 / 34,707 / 13,304 / 5,263 | $0.1095 | 2 | 10 | 1.00 / 1.00 |
| 3 | completed | 13 | 35 s | 10 / 34,948 / 13,542 / 5,641 | $0.1142 | 1 | 8 | 0.80 / 1.00 |
| **Total** | | | about 2 min | | **$0.3636** | 5 | | |

Run 1's 11th kept finding was a duplicate of a bug it had already reported, so it counts neither way.

## Review findings (REVIEW_CHECKLIST.md)
- **S7 and P6 (recordings):**
  - a grep of each recording for the key name, `sk-ant`, home-folder and user-folder paths, and Ian's name and email found 0 matches;
  - gitleaks (commit hook) found no leaks;
  - the public-readiness test passes with the recordings staged;
  - the recordings hold only the loans sample, which was written for this project.
- **P2:** tests replay the recordings; CI has no key.
- **P4:** every run reported tokens and cost, and stayed under its caps.
- **Snapshot prediction:** three new entries (82 lines added), nothing else moved, as predicted.
- **No `src/` edits during the batch.** The branch had only the spec and PLAN changes while the runs were live.
- **Deliberate break:** one new recording's pinned recall changed to 0.5 in `recordings.scores.json`: `test_committed_recordings` fails ("Replayed scores changed"), 1 failed and 55 passed. The original bytes were copied back, and the diff returned to the 82 added lines.
- **Replay check:** both baselines reproduced their numbers exactly, at drafting time and again before the comparison.
- **A test that mentions loans and Sonnet** (`test_a_replay_only_uses_recordings_of_that_model`) still passes. It builds its own recordings in a temp folder, so the committed Sonnet recordings don't reach it.

## Risks and concerns
- **Three runs per cell.** Only the 0-of-3 to 3-of-3 changes are firm. The two 3 → 2 dips are noise until shown otherwise.
- **Loans is small and its bugs are textbook ones,** so this cell says least about real code. It mainly shows that Sonnet's `medium` misses here, as on invoicing, were about effort.
- **Older README numbers are at `medium`.** The "Results so far" table is still 008's. The new bullet and this report's grid give the `high` picture.

## Decisions needing approval
1. **Next.** (a) Draft the batch of specs that can run unattended, as discussed before this build: SARIF rule names, an HTML `eval.md`, rebuilding `report.html` for older runs, a re-anchor helper and a per-repo config file (maybe category-aware decoys too); (b) category-aware decoy matching on its own; (c) a pause and handoff. **Recommend (a).** You approve them together, and a goal run builds them.
2. **Replace README's 008 results table with the full `high` grid?** The grid now covers every cell. **Recommend yes, as a small docs-only change inside the next spec,** keeping 008's table as history in `docs/results/008-comparison.md`.

## How to see it working
```
uv run auditor eval loans --model sonnet          # free: replays the 3 new recordings (high is the default)
uv run auditor eval loans --model sonnet --effort medium
uv run pytest tests/test_committed_recordings.py
```
The first prints recall 0.93 and $0.3636, the same as the live run.

## Python notes
- **`json.load` and walking nested dicts:** to find the per-run token counts, a short script walked `eval.json` with a recursive function over `dict` and `list`. In C#, you'd deserialise into `JsonNode` and walk it. Python's JSON maps straight onto built-in `dict`, `list`, `str` and `float`, so there's no DOM type in between.
- **`pytest.mark.parametrize` over files on disk:** `test_committed_recordings` makes one test case per recording it finds, so the 3 new recordings became 3 new tests without any code change. It's xUnit's `[MemberData]` with a method that enumerates a folder.
- **Snapshot tests with an environment switch:** `UPDATE_SNAPSHOTS=1` makes the test rewrite its expected file instead of comparing. It's the same idea as Verify's or ApprovalTests' "accept received" in .NET, done with one `os.environ` check.
