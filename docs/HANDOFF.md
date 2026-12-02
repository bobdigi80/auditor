# Handoff
Updated: 2026-12-02 22:10

## Just completed
- **Specs 001 (skeleton) and 002 (repo tools): built and merged** (PRs #1 and #2). Their decisions are answered and recorded in the reports.
- **Spec 003 (findings schema and checker): built, PR #3 open, not merged.** CI is green: run 46980890277, 128 passed, 1 skipped. On that branch:
  - `findings.py` (`Finding`, `CheckResult` and the rest);
  - `checker.py` (`check`, `verify`, `parse_findings`);
  - `tools.load_text_lines`, shared with `read_file`;
  - `auditor verify` and the demo in `examples/verify-demo/`;
  - ADR-008 (the checker's matching rules), the report, and a journal entry.

## Current state
- `main` has the skeleton and the tools. Everything from spec 003 lives on `spec/003-findings-checker` until I merge PR #3.
- Locally: 124 passed and 5 skipped (symlink tests need Developer Mode on Windows; they run in CI on Linux).
- Nothing is uncommitted or unpushed in either branch.
- No API key yet, and no live calls made. The Console spend cap must be set before the first live call (spec 005).

## Next step
1. I review and merge PR #3, and answer the two decisions in `reports/003-findings-checker-report.md`. The recommendations: accept the four deviations, and keep ADR-008.
2. Record the answers (on the next spec's branch, as before), then **write spec 004: the first planted-bug sample repo and answer key** (PLAN §5):
   - A small Python sample repo under `samples/` (already excluded from ruff) with 8–10 planted bugs across the six categories.
   - An answer key (YAML or JSON; to be decided in the spec) holding an id, file, line range, category and description for each bug.
   - The answer key must not be visible to the agent's tools when it scans the sample, so keep it outside the scanned root or in an ignored location. That's a question for the spec.
   - Written from scratch for this project; never employer code (CLAUDE.md).

## Open questions / awaiting approval
- The PR #3 decisions above.
- From the spec 003 risks, for spec 005: how `read_file` output is shown to the model. Line-number prefixes must stay visibly separate from the code, or the model copies them into quotes. Lines over 1,000 characters are shown cut with `…`.

## Gotchas discovered
- **uv isn't on PATH in the Claude Code bash shell.** Prefix commands with `export PATH="$(ls -d "$LOCALAPPDATA"/Microsoft/WinGet/Packages/astral-sh.uv_*):$PATH"`. A new terminal is fine.
- **`python` is the Windows Store stub.** Always use `uv run python`.
- **Windows needs Developer Mode for symlinks,** so those tests skip locally. Junctions need no privilege, and a Windows-only junction test covers that escape.
- **Windows `Path` comparisons ignore case,** so sorting `Path` objects gives a different order than on Linux. Sort by the repo-relative string.
- **Prove tests by breaking the code:** a test that reads the same constant as the code can't catch a change to it. Spec 003's first round of deliberate breaks found two gaps this way.
- **Shell edits of Python strings containing `\n` are fragile** (sed, awk `-v` and `python -c` all mangled them). Use the Edit tool, or a script file in the scratchpad.
- **The CRLF warnings on commit are harmless:** the repo stores LF, and CI runs on Linux.
- **The schema snapshot** regenerates with `UPDATE_SNAPSHOTS=1` (see `tests/test_findings.py`). Only do that inside a spec that changes the schema.
