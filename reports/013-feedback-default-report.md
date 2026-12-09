# 013: Checker feedback on by default — report
Spec: `specs/013-feedback-default.md` (approved 2026-12-09; Q1–Q2 recommendations accepted). Branch: `spec/013-feedback-default`.

## Summary
- Checker feedback is now the default for `auditor scan` and `auditor eval`. `--no-checker-feedback` turns it off, and the old `--checker-feedback` spelling still works.
- `ScanSettings` holds the one default, and the CLI reads it from there.
- Internal functions must now state the mode. Scan and eval output always name it.
- No live runs and no re-recording. All 36 recordings replay unchanged, and `recordings.scores.json` has no diff.
- A plain `auditor eval` now replays the 9 Haiku feedback recordings.
- **Checks:** 497 tests pass. The 5 skipped are the symlink tests, which this machine can't run without the symlink privilege; CI runs them. ruff, ruff format and pyright strict are clean.

## Added
- `tests/test_feedback_default.py` (14 tests, counting parametrised cases). They cover:
  - the required keywords;
  - the data-model defaults for old files;
  - the CLI flag pair on `scan`;
  - the "checker feedback: off" summary line;
  - a plain and an off-mode `eval` replaying the right committed recordings, checked against the pinned scores;
  - the mode named in eval headers, `eval.md` and the "no recordings" problem.
- `reporting.feedback_label(on)`: "checker feedback" or "no checker feedback".
- `cli.FEEDBACK_DEFAULT = ScanSettings().checker_feedback`.
- ADR-015.

## Changed
- `ScanSettings.checker_feedback`: `False` → `True`.
- CLI: `--checker-feedback/--no-checker-feedback`, with the default `FEEDBACK_DEFAULT`.
- `AuditTools.checker_feedback` is now `field(kw_only=True)` with no default. `agent_hash` and `recordings_for` take `checker_feedback` as a required keyword.
- The `RecordingMeta`, `ScanResult` and `EvalResult` defaults stay `False`, each with a comment saying it describes files written before 008.
- Output:
  - the scan summary adds `checker feedback: off` when off;
  - eval headers and `eval.md` always name the mode;
  - the "no recordings" problem says "with" or "without checker feedback".
- Tests that mean "feedback off" now say so:
  - `SETTINGS` in `tests/agent/test_run.py` and `tests/test_recordings.py`;
  - the tool-output and report tests in `tests/agent/test_tools.py`;
  - `test_the_summary_and_report` in `tests/test_eval.py`;
  - every `agent_hash` and `recordings_for` call in `tests/test_recordings.py`.
- Tests that changed in other ways:
  - `test_options.py`'s give-away and no-path checks now cover the tool descriptions in both modes, so the feedback sentence is checked too;
  - `test_default_settings` asserts the new default;
  - `test_checker_feedback_reaches_the_agent_and_the_report` now checks that the off mode finds no feedback recordings and that a plain replay uses them.
- Docs: README (the scan examples, a "Checker feedback" paragraph, "Which model?", and the eval replay modes with a note that the plain eval's numbers changed), architecture, PLAN (backlog item done, plus two new items) and this report.

## Deviations from spec
1. **The CLI reads its default from `ScanSettings` (`FEEDBACK_DEFAULT`).** The spec said `ScanSettings` is "the one place the product default lives", but the first build set the typer default to a literal `True`.
   - The deliberate break caught it. With `ScanSettings` flipped back to `False`, only `test_default_settings` failed, because the CLI's literal kept every CLI test green.
   - After the fix, the same break fails 5 tests: the scan default, the scan summary, the eval default, the problem wording and the settings default.
   - The other CLI options (model, effort, turns, budget) still repeat their defaults as literals. That's now in the PLAN backlog, not changed here.
2. **`EvalResult.checker_feedback` also keeps its `False` default.** The spec's table listed `RecordingMeta` and `ScanResult`. `EvalResult` is in the same position (old `eval.json` files), so it gets the same treatment and comment.
3. **The give-away test now covers both modes.** That's slightly beyond the spec. Making the mode explicit at this call site showed the feedback sentence had never been checked for give-away words. It passes.

## Acceptance criteria
| Criterion | Proved by |
|---|---|
| Scan and eval use feedback unless `--no-checker-feedback`; `--checker-feedback` still accepted | `test_scan_uses_checker_feedback_unless_told_not_to[default/on/off]`, `test_a_plain_eval_replays_the_committed_recordings_of_its_mode[default/off]` |
| `checker_feedback` required keyword on `AuditTools`, `agent_hash`, `recordings_for`; pyright passes | `test_internal_functions_take_the_mode_as_a_required_keyword` ×3; pyright 0 errors |
| `RecordingMeta` and `ScanResult` read old files as `False` | `test_files_written_before_spec_008_still_read_as_no_feedback` ×3 (plus `EvalResult`); `test_recordings_from_before_spec_008_load_without_feedback` |
| Off-mode hash equals the pre-008 pin | `test_without_feedback_the_agent_hash_is_unchanged` (now explicit `checker_feedback=False`) |
| Plain eval replays the 9 Haiku `-fb` recordings; `--no-checker-feedback` the baseline; both match pinned scores | `test_a_plain_eval_replays_the_committed_recordings_of_its_mode` (loans through the CLI; recall and bugs hit compared to `recordings.scores.json`); all three samples through `test_committed_recordings.py` |
| All 36 recordings replay unchanged; no snapshot diff | `tests/test_committed_recordings.py`; `git status` shows no change to `tests/snapshots/` |
| Output names the mode either way | `test_a_scan_without_feedback_says_so`, the eval header and `eval.md` assertions, `test_the_no_recordings_problem_names_the_mode[default/off]`, `test_the_summary_and_report` |
| ADR-015 and docs updated | ADR-015; architecture, README, PLAN, journal, handoff |
| pytest, ruff, pyright pass | 497 passed, 5 skipped (symlink privilege); ruff and format clean; pyright 0 errors |

**Deliberate break:** I set `ScanSettings.checker_feedback` back to `False`. Five tests failed, and they passed again once I restored it (see deviation 1 for the first attempt). Running the new tests against the old source also failed 10 of them.

## Review findings (REVIEW_CHECKLIST.md)
- **D2:** no new setting. An existing one changed its default, on the evidence from spec 008.
- **D6:** the mode is passed in explicitly at every internal call. Nothing reads a global default below the CLI.
- **O1:** every scan and eval now says which feedback mode it used, including when it's off. Before, "off" was shown by leaving the line out.
- **P3:** unchanged. The checker verifies the final report in both modes.
- **P4:** at most one extra turn per run in the default mode (ADR-014's bound). Caps are unchanged.
- **P2:** no test calls a model. The new eval tests replay committed recordings with the agent replaced by a function that fails the test if called.
- **S7:** no recordings or run output were added. The absolute-path observation below affects gitignored `runs/` only.
- **Process (my own slip):** to undo the deliberate break I used `git checkout -- options.py`. That reverted my real change to that file as well, not just the break. I spotted it from the empty diff and reapplied the change before committing. Next time I'll undo a break the same way I made it.

## Risks
- **A plain `auditor eval` reports different numbers from before.** That's intended, and it's documented in the README and journal. Every header now names the mode.
- **`EvalRun.recording` holds an absolute path when `--recordings-dir` is absolute.** It's documented as repo-relative. This is existing behaviour, found while writing a test, and it only reaches gitignored `runs/`. It's in the backlog.
- **Future default-mode recordings depend on the feedback reply text.** Any change to that text makes them stale. This was already true of the `-fb` recordings.

## Decisions needing approval
**Answered 2026-12-09: all recommendations accepted.**
1. Deviations 1–3 are accepted.
2. The other CLI defaults (model, effort, turns, budget) will read from `ScanSettings`, in spec 011's tidy-up.
3. Next: draft spec 011 (make public).

1. **Deviations 1–3.** **Recommend accepting them all.** Deviation 1 makes the code match what the spec said; 2 and 3 are small extensions of it.
2. **Make the other CLI defaults read from `ScanSettings` too** (model, effort, turns, budget)? Options:
   - (a) yes, folded into spec 011's tidy-up before the repo goes public;
   - (b) leave it in the backlog.

   **Recommend (a).** It's a small change with no effect on behaviour, and it removes the drift that deviation 1 caught.
3. **Next: spec 011 (make public).** Its scope was already decided: MIT licence, README, a full-history secret and personal-data scan, tidying local paths, and the visibility flip only on your explicit go-ahead. **Recommend drafting it next.**

## How to see it working
```
uv run auditor eval                          # replays the Haiku feedback recordings; header says "checker feedback"
uv run auditor eval --no-checker-feedback    # replays the baseline; header says "no checker feedback"
uv run auditor scan --help                   # shows --checker-feedback / --no-checker-feedback
```

## Python notes
- **`typer.Option("--checker-feedback/--no-checker-feedback")`.** One slash-separated declaration gives a boolean flag pair, inherited from click. It's the Python CLI equivalent of `System.CommandLine`'s bool option with an explicit negation alias. The pair matters once the default is `True`, because a lone `--flag` can only ever set `True`.
- **`field(kw_only=True)` on a dataclass** (Python 3.10+) makes one field keyword-only in the generated `__init__`. With no default, it's also required. In C#, it's like a `required` init-only property on a record: callers must name it. Unlike a parameter after `*`, it can sit among fields that have defaults, because keyword-only fields are moved to the end of the signature.
- **`inspect.signature(f).parameters["x"]`** lets a test check a function's shape: its default (`Parameter.empty` means none) and its kind (`KEYWORD_ONLY`). The closest C# is reflection's `ParameterInfo.HasDefaultValue`. Here the test pins a design decision that pyright also enforces, but only for typed callers.
- **`pydantic.BaseModel.model_fields["x"].default`** reads a model field's default without building an instance. It's the pydantic version of reading a property's `[DefaultValue]` attribute.
- **A module-level constant taken from a dataclass instance** (`FEEDBACK_DEFAULT = ScanSettings().checker_feedback`) is evaluated once, at import time. Python evaluates default argument values when the function is defined, not when it's called, so the CLI's default is fixed as soon as `cli.py` is imported. That's fine for a frozen dataclass. It's the reason Python's well-known "mutable default argument" trap exists.
