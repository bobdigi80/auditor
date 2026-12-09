# Handoff
Updated: 2026-12-09 (after 014 merged)

## Just completed
- **Spec 014 merged** (auditor #12, portfolio #25). The case study is **live** at https://ianpotts.dev/work/auditor.html and linked from the home page. Four "Building Auditor" drafts are in the portfolio's `_drafts/`, unpublished. Report with fact table: `reports/014-write-up-report.md`.
- Earlier tonight: 011 (public repo, five settings read back) and 013 (checker feedback by default).

## Decisions (2026-12-09)
- **014:** all recommendations accepted: deviations 1–3; publish one post per PR when Ian says which and when; the tag stays "AI & tooling"; "known extras" next.

## Next step
- **Draft the "known extras" spec** (PLAN backlog): real problems found after a key was written (invoicing D03 and the others listed in PLAN) count neither for nor against precision, without editing the key to fit a run. It changes the scoring (ADR-011), so it needs a new ADR and will change pinned scores in `recordings.scores.json`.
- **Publishing posts:** only on Ian's word, one per PR, using the steps in the portfolio's `handoff.md`.

## Gotchas discovered
- **Portfolio tests:** plain `npm test` fails one link test even on `main` (Writing pages only exist in the Jekyll build). For a full run: `npm run site:build`, then `npm run test:site` (Docker Desktop must be running). A stale `_site` fails "every page exists".
- **The public-readiness test scans tracked files only.** `git add` new files before running it.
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
