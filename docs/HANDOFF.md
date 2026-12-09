# Handoff
Updated: 2026-12-09 (late)

## Just completed
- **Spec 013 built: checker feedback on by default** (branch `spec/013-feedback-default`, PR open, not merged). Report: `reports/013-feedback-default-report.md`. ADR-015.
  - `ScanSettings.checker_feedback` defaults to `True`; the CLI reads it (`FEEDBACK_DEFAULT`). `--no-checker-feedback` turns it off; `--checker-feedback` still parses.
  - `AuditTools`, `agent_hash` and `recordings_for` take `checker_feedback` as a required keyword. `RecordingMeta`, `ScanResult` and `EvalResult` keep a `False` default (old files).
  - Scan and eval output always name the mode. A plain `auditor eval` replays the 9 Haiku `-fb` recordings.
  - No live runs, no re-recording, no snapshot diff. **Checks:** 497 pass, 5 skipped (symlink tests: no symlink privilege on this machine; CI runs them).
  - The deliberate break first failed only 1 test, because the CLI had its own literal default; fixed (deviation 1), now 5 fail.
- Earlier today: 008 merged (PR #9) with all decisions recorded; 012 and 007 merged.

## Decisions (2026-12-09)
- **013:** approved with Q1 (always name the mode) and Q2 (required keywords) as recommended.
- **Order and scope of what follows:** 013 first, then **011 = make public** (MIT licence, README, full-history secret and personal-data scan, tidy local paths in CLAUDE.md/HANDOFF; the visibility flip only on Ian's explicit go-ahead), then **014 = write-up** (a case study plus 3–4 posts, modelled on the JobFit series in `C:\src\portfolio\_posts`, drafted on a branch and PR in the portfolio repo).
- **Awaiting:** 013's three decisions (deviations 1–3; whether the other CLI defaults read from `ScanSettings` in 011's tidy-up; 011 next).

## Next step
- Ian reviews and merges the 013 PR, and answers its decisions. Record them in the report on `main`.
- **Draft spec 011 (make public).** Things already known: there's no `LICENSE` file; all 106+ commits use the GitHub noreply address; `runs/` and `.env` are gitignored; `reference/` holds only a `.gitkeep`. Include a full-history gitleaks run and a grep for personal data and local paths. Making the repo public is an "Ask me before" item: the spec prepares, Ian says go.

## Gotchas discovered
- **Run the tests as their own step before `git commit`.** A `pytest | grep` in an `&&` chain never fails the chain (008, deviation 1).
- **Undo a deliberate break the way you made it** (reverse the same edit), never with `git checkout -- <file>`, which also throws away uncommitted real changes to that file (013).
- **A deliberate break that fails only one test is a finding.** Check whether the behaviour lives in two places (013, deviation 1).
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
