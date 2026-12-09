# Handoff
Updated: 2026-12-09

## Just completed
- **Spec 007 built and merged** (PR #7, 2026-12-09). Report: `reports/007-csharp-sample-report.md`.
  - **`samples/invoicing/`:** a C# (.NET 10) invoicing service. 10 planted bugs, 5 `textbook` and 5 `subtle`; the subtle ones break billing rules written in its README. 3 decoys.
  - **`difficulty` on planted bugs,** with recall per difficulty in the eval. All the loans bugs are marked `textbook`.
  - **Shared sample checks** in `tests/test_samples.py`, parametrised over every sample. `dotnet test` runs inside pytest. CI installs .NET (setup-dotnet v6.1.0).
  - **Live baseline (approved):** three Haiku runs, estimated at $0.034. Recall 0.97 (textbook 1.00, subtle 0.93), precision 0.79 against the key, no decoys flagged. Free replay matches the live numbers.
  - **Two latent 005/006 bugs, found by the live run and fixed test-first:** the SDK's `InputValidationError` wording for unparseable input, and the UNC-path guard flagging escaped C# backslashes. Run 3's recording was rebuilt from its `messages.jsonl` (report, deviation 9).
  - **Checks:** 384 tests pass locally; CI is green. All 8 deliberate breaks were caught.

## Decisions (2026-12-09)
All five 007 recommendations were accepted and are recorded in the report:
- deviations 1–11;
- both 005/006 fixes, including the narrower local-path guard;
- keep the rebuilt run 3 recording;
- the key stays strict, and "known extras" goes on the backlog;
- "subtle" stays as defined, and the implied-rules sample goes on the backlog.

## Next step
- **Spec 012: an implied-rules sample, in C#** (decided 2026-12-09), before 008. Its business rules are implied only by names, tests and call sites, never written down, so models have room to differ. PLAN's spec numbers stay as they are; 012 is built before 008.
- **Then spec 008:** Haiku vs Sonnet, with and without checker feedback, on both samples.
  - Loans' hard bug is B01 (1 of 5 runs). Invoicing's only miss was B10 (2 of 3).
  - Precision against the key understates real precision on invoicing. Read the unlisted findings, not just the number.

## Gotchas discovered
- **uv isn't on PATH in the Claude Code bash shell.** Prefix commands with `export PATH="$(ls -d "$LOCALAPPDATA"/Microsoft/WinGet/Packages/astral-sh.uv_*):$PATH"`.
- **`python` is the Windows Store stub.** Always use `uv run python`.
- **Bash heredocs mangle Python escapes and quotes here** (`\n`, `\r\n` and apostrophes), with "unexpected EOF" or broken string literals as the result. That happened again this session. Write scripts with the Write tool and edit source with Edit.
- **Some files are CRLF and some LF.** `core.autocrlf=true` on this machine. Search-and-replace scripts must keep each file's endings. `samples/invoicing/**` is pinned to LF by `.gitattributes`.
- **Never build the C# sample in place.** Use `dotnet test --artifacts-path <outside the repo>`. Even `dotnet list package` restores into `obj/`, which fails the sample test until it's deleted.
- **xUnit v3 4.x needs Microsoft Testing Platform** on the .NET 10 SDK. The sample's `global.json` opts in, and `xunit.runner.visualstudio` and `Microsoft.NET.Test.Sdk` aren't needed.
- **The SDK has two rejection wordings:** `Input validation error` (schema) and `InputValidationError` (unparseable JSON). Both live in `agent/run.py:REJECTED_INPUT`.
- **After a deliberate change to scoring, or after adding recordings,** regenerate the snapshot with `UPDATE_SNAPSHOTS=1 uv run pytest tests/test_committed_recordings.py`.
- **Any change to the prompts, the tool definitions or a sample makes that sample's recordings stale.** CI fails, and re-recording is three live runs (ask first).
- **Never mutate the `no_real_model` guard:** disabling it would start Claude Code for real.
- **Windows needs Developer Mode for symlinks,** so those tests skip locally.
- **Typer colours its error panels in CI** (not locally). Compare CLI error output through `click.unstyle(...)`.
- **Windows console output isn't UTF-8.** When comparing JSON from `--json` stdout, read the UTF-8 `eval.json` instead.
