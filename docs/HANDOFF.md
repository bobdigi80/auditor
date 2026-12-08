# Handoff
Updated: 2026-12-08 (late)

## Just completed
- **Spec 005 merged** (PR #5), with all recommendations accepted.
- **Spec 006 built** on `spec/006-eval-runner`. PR #6 is open to `main` (not merged). Report: `reports/006-eval-runner-report.md`.
  - **`auditor eval`:**
    - scores kept findings against the answer key (ADR-011): span overlap, `also` locations, category recorded but not required;
    - reports recall, precision against the key, decoys, near misses, unlisted findings, invented drops, and per-bug "k of N";
    - replay is the default and free; `--live --runs N --record` makes recordings.
  - **Recordings:** a scrubbed JSON format. Replay re-runs the real tools, and a recording is stale if the prompts, tools or sample have changed.
  - **B06 gained `also = [64, 65]`** in the loans key (approved in the spec).
  - **327 tests,** with ruff, pyright strict and pytest all green. All 22 deliberate breaks were caught.
- **The live recording run (approved): three Haiku runs of loans.**
  - Recall 0.83 (0.80–0.90), precision 1.00 in every run, no decoys flagged, category agreement 0.92, estimate $0.0154.
  - Per bug: B01 found 0 of 3, B02 and B10 2 of 3, every other bug 3 of 3.
  - The recordings are committed in `tests/recordings/loans/`, and their scores are pinned in `tests/snapshots/recordings.scores.json`. A free replay matches the live numbers exactly.

## Open questions / awaiting approval (in the 006 report and PR #6)
1. **Accept deviations 1–5.** Recommended. Deviation 1 changes `run_scan` to take its duration from the SDK's result, so replays report real times.
2. **Review and merge PR #6.**

## Next step
- **After the merge:** record your decisions in the 006 report.
- **Then the next spec. Candidates:**
  - **007:** the C# sample, with subtler, domain-specific bugs (PLAN backlog);
  - **008:** model and prompt comparison, using `auditor eval --model sonnet --runs 3`. Include checker feedback: run 2's B10 finding cited the wrong file and was dropped.

  007 first gives 008 more bugs to measure on. Ask which.

## Gotchas discovered
- **uv isn't on PATH in the Claude Code bash shell.** Prefix commands with `export PATH="$(ls -d "$LOCALAPPDATA"/Microsoft/WinGet/Packages/astral-sh.uv_*):$PATH"`.
- **`python` is the Windows Store stub.** Always use `uv run python`.
- **Bash heredocs mangle Python escapes and quotes here** (`\n`, `\r\n` and apostrophes), with "unexpected EOF" or broken string literals as the result. Write scripts to the scratchpad with the Write tool and run them with `uv run python`; edit source with Edit.
- **Some source files are CRLF.** Search-and-replace scripts must handle `\r\n`, as the mutation script does.
- **After a deliberate change to scoring, or after adding recordings,** regenerate the snapshot with `UPDATE_SNAPSHOTS=1 uv run pytest tests/test_committed_recordings.py`.
- **Any change to the prompts, the tool definitions or a sample makes the recordings stale.** CI fails, and re-recording is three live runs (ask first).
- **Never mutate the `no_real_model` guard:** disabling it would start Claude Code for real.
- **Read the init `SystemMessage` after any change to the options.**
- **Windows needs Developer Mode for symlinks,** so those tests skip locally.
- **The CRLF warnings on commit are harmless.**
- **Typer colours its error panels in CI** (not locally). Compare CLI error output through `click.unstyle(...)`.
- **The SDK checks every tool call's input against its JSON schema** before our handler runs. A malformed report is rejected whole, and replay relies on the "Input validation error" text.
