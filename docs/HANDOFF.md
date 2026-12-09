# Handoff
Updated: 2026-12-09 (evening)

## Just completed
- **Specs 007 and 012 are merged,** with their decisions recorded.
- **Spec 008 built:** PR #9 (`spec/008-model-comparison`), ready for review and **not merged**. Report: `reports/008-model-comparison-report.md`. Table: `docs/results/008-comparison.md`.
  - **Opt-in checker feedback** (`--checker-feedback`): one reply to the first report listing what the checker would drop, then one resubmission. Off, nothing changes (agent hash pinned).
  - **Recordings by model, effort and feedback mode,** with the `-fb` suffix. **`auditor compare`** builds one table across eval results.
  - **27 approved live runs, about $1.96 estimated.** All 36 recordings across the four configurations replay to their live numbers.
  - **Results:**
    - Sonnet wins rooms (implied rules): 0.83–0.87 against 0.60–0.67.
    - Haiku wins invoicing (written rules), 0.93–0.97 against 0.73–0.77, and loans (textbook), 0.83–0.87 against 0.63–0.67.
    - Sonnet costs about 12× per bug found.
    - Feedback took Sonnet's misplaced-line drops from 12 to 0, turning them into hits.
    - Invoicing's D03 decoy sits on a real `OverflowException` bug.
  - **Checks:** 483 tests pass locally. All 5 deliberate breaks were caught.
  - **A slip:** batch 1 was committed with two tests failing; fixed in the next commit (deviation 1).

## Decisions waiting (008 report)
1. Accept deviations 1–5 (recommended).
2. Make `--checker-feedback` the CLI default in a small follow-up; no re-recording needed (recommended).
3. Keep Haiku as the default model, and document Sonnet + feedback for implied-rule code (recommended).
4. D03: leave the key and note it as a flawed decoy under "known extras" (recommended), fix the sample (about $0.75 to re-record), or drop D03.
5. Next: the 011 write-up (recommended), a Sonnet effort sweep, or 010 (needs tool hardening first).

## Next step
- Review and merge PR #9, then record the decisions.
- Then whichever of decision 5 you choose. If it's 011: the portfolio repo is `C:\src\portfolio\_posts`, which CLAUDE.md says not to touch unless asked.

## Gotchas discovered
- **Run the tests as their own step before `git commit`.** A `pytest | grep` in an `&&` chain never fails the chain (008, deviation 1).
- **Long live batches belong in the background.** Run them with `run_in_background`, and watch `runs/<stamp>-eval/` for `eval.json` with a Monitor. A Sonnet batch of 9 takes about 40 minutes.
- **uv isn't on PATH in the Claude Code bash shell.** Prefix commands with `export PATH="$(ls -d "$LOCALAPPDATA"/Microsoft/WinGet/Packages/astral-sh.uv_*):$PATH"`. It was already on PATH this session.
- **`python` is the Windows Store stub.** Always use `uv run python`.
- **Bash heredocs mangle Python escapes here.** Write scripts with the Write tool. Edit scripts must handle CRLF files: convert `\n` to `\r\n` in old and new strings when the file is CRLF.
- **Some files are CRLF and some LF.** `core.autocrlf=true`. The C# samples are pinned to LF by `.gitattributes`.
- **Never build a C# sample in place.** Use `dotnet test --artifacts-path <outside the repo>`. Even `dotnet list package` restores into `obj/`.
- **The sample analysers run with warnings as errors.** CA2200 rejects `throw ex;`.
- **xUnit v3 4.x needs Microsoft Testing Platform:** a `global.json` in each sample and proofs folder.
- **The full pytest run takes about 50 seconds locally,** because it builds four .NET projects and replays 36 recordings.
- **The SDK has two rejection wordings** (`agent/run.py:REJECTED_INPUT`). Extra `report_findings` calls in a run are usually SDK schema rejections, not feedback.
- **Recordings replay in their own mode.** `tests/test_committed_recordings.py` builds the settings from each recording's meta, so a new recording dimension must be added there too.
- **The path guard** refuses deep drive paths, UNC paths, the sample root and the home folder. When it refuses a run, find the matching text in `messages.jsonl` first. A refused recording can be rebuilt from `messages.jsonl` through `from_messages` (the script is in the session scratchpad), proven by comparing replay with the live `eval.json`.
- **After adding recordings,** run `UPDATE_SNAPSHOTS=1 uv run pytest tests/test_committed_recordings.py`.
- **Any change to the prompts, the tool definitions or a sample makes that sample's recordings stale,** in every configuration: 12 recordings per sample now.
- **Never mutate the `no_real_model` guard.**
- **Windows console output isn't UTF-8.** Compare the UTF-8 `eval.json` files, not `--json` stdout.
