# Handoff
Updated: 2026-12-03

## Just completed
- **Spec 003 decisions recorded** (both recommendations accepted) in `reports/003-findings-checker-report.md`.
- **Spec 004 (first planted-bug sample repo and answer key): built, PR #4 open, not merged.** CI is green: run 47201328360, 184 passed, 1 skipped. On `spec/004-planted-bug-sample`:
  - `samples/loans/repo/`: a lending-library service, 10 planted bugs (all six categories) and 3 decoys; its own 14 tests pass;
  - `samples/loans/answer_key.toml`, beside the repo so the sandbox hides it;
  - `src/auditor/evals/answer_key.py`: the validated loader;
  - integrity tests, ADR-009, the report and a journal entry.

## Current state
- `main` has specs 001–003. Spec 004 lives on its branch until I merge the PR.
- Locally: 180 passed, 5 skipped (the symlink tests need Developer Mode on Windows).
- No API key yet and no live calls made. The Console spend cap must be set before the first live call (spec 005).

## Next step
1. I review and merge the 004 PR, and answer the two decisions in `reports/004-planted-bug-sample-report.md`. The recommendations: accept the five deviations, and keep B06's range as it is until 006 gives near-miss numbers.
2. Record the answers on the next spec's branch, then **write spec 005: the agent loop** (PLAN §5). It needs:
   - current Claude model IDs and prices, confirmed when the spec is written, not assumed (ADR-002);
   - a hand-written Messages API tool-use loop with caps on turns, tokens and cost;
   - a `report_findings` tool built from `Finding.model_json_schema()`;
   - a `read_file` output format that keeps line numbers visibly separate from the code (risk carried from 003);
   - a prompt that says nothing about planted bugs (spec 004, Q4);
   - a fake client for tests, plus my approval and a cost estimate before the first live `auditor scan` of `samples/loans/repo`.

## Open questions / awaiting approval
- The 004 PR decisions above.
- Before 005's first live call: an Anthropic API key in `.env`, and the monthly spend limit set in the Claude Console.

## Gotchas discovered
- **uv isn't on PATH in the Claude Code bash shell.** Prefix commands with `export PATH="$(ls -d "$LOCALAPPDATA"/Microsoft/WinGet/Packages/astral-sh.uv_*):$PATH"`. A new terminal is fine.
- **`python` is the Windows Store stub.** Always use `uv run python`.
- **Windows needs Developer Mode for symlinks,** so those tests skip locally. Junctions need no privilege, and a Windows-only junction test covers that escape.
- **Windows `Path` comparisons ignore case,** so sorting `Path` objects gives a different order than on Linux. Sort by the repo-relative string.
- **Prove tests by breaking the code.** It found gaps in both 003 and 004. A test that reads the same constant as the code can't catch a change to it. An "anywhere in the range" check can't catch a one-line shift.
- **Shell edits of Python strings containing `\n` are fragile** (sed, awk `-v` and `python -c` all mangled them). Use the Edit tool, or a script file in the scratchpad. A `sed '2i\'` that was meant to insert a line silently did nothing in 004.
- **The CRLF warnings on commit are harmless:** the repo stores LF, and CI runs on Linux.
- **The schema snapshot** regenerates with `UPDATE_SNAPSHOTS=1` (see `tests/test_findings.py`). Only do that inside a spec that changes the schema.
- **Running the sample's tests by hand** (`uv run --project ../../.. python -m pytest` from `samples/loans/repo`) leaves `__pycache__` folders. They're gitignored and the tools skip them, but delete them anyway. The test suite runs the sample with `PYTHONDONTWRITEBYTECODE=1` and no cache, so it leaves nothing behind.
- **A sample needs its own `pyproject.toml`.** Otherwise pytest inside it picks up auditor's config.
