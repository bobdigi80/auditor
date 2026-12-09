# Handoff
Updated: 2026-12-09 (late)

## Just completed
- **Spec 007 merged** (PR #7), with all decisions recorded.
- **Spec 012 built:** PR #8 (`spec/012-implied-rules-sample`), ready for review and **not merged**. Report: `reports/012-implied-rules-sample-report.md`.
  - **`samples/rooms/`:** C# meeting-room booking with no rule written down.
    - 3 textbook controls and 7 subtle bugs, each implied by a name, a test or a sibling method, and cited after `intent:` in the key.
    - 3 decoys mirroring the bugs' patterns.
  - **Bug proofs** in `samples/<name>/proofs/` for rooms and invoicing: one test per planted bug, asserting the wrong behaviour, or a skipped `n/a:` test. pytest checks every bug has one, and runs them.
  - **Live baseline (approved):** three Haiku runs, estimated at $0.030.
    - Recall 0.60 (textbook 0.67, subtle 0.57), precision 0.62 against the key, no decoys flagged.
    - Found 0 of 3: B03 (rethrow without the inner exception) and B10 (search tests with an empty diary).
    - Found 1 of 3: B04, B07 and B08, the ones that need comparing two files.
  - **The path guard was narrowed (approved):** a drive path needs two segments. Run 3's recording was rebuilt from its log; replay matches live in every field.
  - **Checks:** 435 tests pass locally; CI is green (433 passed). All 8 deliberate breaks were caught.

## Decisions waiting (012 report)
1. Accept deviations 1–10 (recommended).
2. Keep B03 labelled `textbook` despite 0 of 3 (recommended).
3. Leave the key strict, and add the new real findings to the "known extras" backlog item (recommended).
4. Keep the rebuilt run 3 recording (recommended).
5. Spec 008 next, across all three samples (recommended).

## Next step
- Review and merge PR #8, then record the decisions.
- **Spec 008:** Haiku vs Sonnet, with and without checker feedback, on loans, invoicing and rooms.
  - Rooms is where models can differ: subtle recall 0.57, with B03, B04, B07, B08 and B10 found 0 or 1 times in 3.
  - Read per-bug "k of N", not means. Precision against the key understates real precision on both C# samples.
  - Sonnet costs more per run; the spec must estimate it and spread runs across usage windows.

## Gotchas discovered
- **uv isn't on PATH in the Claude Code bash shell.** Prefix commands with `export PATH="$(ls -d "$LOCALAPPDATA"/Microsoft/WinGet/Packages/astral-sh.uv_*):$PATH"`. It was already on PATH this session, but don't rely on it.
- **`python` is the Windows Store stub.** Always use `uv run python`.
- **Bash heredocs mangle Python escapes and quotes here.** Write scripts with the Write tool, and edit source with Edit.
- **Some files are CRLF and some LF.** `core.autocrlf=true` on this machine. Scripts must keep each file's endings. `samples/invoicing/**` and `samples/rooms/**` are pinned to LF by `.gitattributes`.
- **Never build a C# sample in place.** Use `dotnet test --artifacts-path <outside the repo>`. Even `dotnet list package` restores into `obj/`, which fails the sample tests until deleted.
- **The analysers run with warnings as errors in the samples.** CA2200 rejects `throw ex;`, so a planted bug can't be one the compiler flags.
- **xUnit v3 4.x needs Microsoft Testing Platform** on the .NET 10 SDK: a `global.json` in each sample and proofs folder.
- **The full pytest run builds four .NET projects:** about 26 seconds locally, 47 seconds in CI.
- **The SDK has two rejection wordings:** `Input validation error` (schema) and `InputValidationError` (unparseable JSON). Both live in `agent/run.py:REJECTED_INPUT`.
- **The recorder's path guard** refuses deep drive paths, UNC paths, the sample root and the home folder. When it refuses a run, find the matching text in that run's `messages.jsonl` before changing anything.
- **A refused recording can be rebuilt** from `runs/<eval>/<sample>-<n>/messages.jsonl` through `recordings.from_messages`. The script from this session is in the scratchpad, not the repo. Prove the rebuild by comparing replay with the live `eval.json`.
- **After adding recordings or a deliberate change to scoring,** regenerate the snapshot with `UPDATE_SNAPSHOTS=1 uv run pytest tests/test_committed_recordings.py`.
- **Any change to the prompts, the tool definitions or a sample makes that sample's recordings stale.** CI fails, and re-recording is three live runs (ask first).
- **Never mutate the `no_real_model` guard.**
- **Windows needs Developer Mode for symlinks,** so those tests skip locally.
- **Typer colours its error panels in CI.** Compare CLI errors through `click.unstyle(...)`.
- **Windows console output isn't UTF-8.** Compare the UTF-8 `eval.json` files, not `--json` stdout.
