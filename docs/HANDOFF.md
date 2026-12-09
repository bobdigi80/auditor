# Handoff
Updated: 2026-12-09 (night)

## Just completed
- **Spec 011 built: make public** (branch `spec/011-make-public`, PR open, not merged). Report: `reports/011-make-public-report.md`. ADR-016.
  - MIT `LICENSE` (Ian Potts), declared in `pyproject.toml` with project URLs. Checked in the sdist and the wheel.
  - The README is a front page: pitch, how it works, results so far (008, feedback rows), API-key authentication, run steps, samples, how it's built, licence.
  - Every CLI default reads from `ScanSettings` / `DEFAULT_MODEL_ALIAS` (`cli.DEFAULTS`).
  - `tests/test_public_ready.py` guards every tracked file against real email addresses, home paths, `runs/` and `.env` files, and files over 1 MiB.
  - A full-history audit on `d97d8a5` was clean (in the report). **Checks:** 524 pass, 5 skipped (symlink tests: no privilege here; CI runs them).
  - **Not done yet:** the visibility flip and the GitHub settings. They wait for Ian's "go".
- Earlier today: 013 merged (PR #10), with its decisions recorded; 008, 012 and 007 merged.

## Decisions (2026-12-09)
- **011:** approved with Q1–Q5 as recommended:
  - Ian Potts as the licence holder;
  - local paths left as they are;
  - the public-readiness test added;
  - Ian says "go", then I run the settings;
  - branch protection blocks force-push and deletion only.
- **Order:** 011, then **014 = write-up** (a case study plus 3–4 posts, modelled on the JobFit series in `C:\src\portfolio\_posts`, on a branch and PR in the portfolio repo; needs Ian's go-ahead to touch that repo).
- **Awaiting:** 011's decisions (deviations 1–3; the README results table; "go"; 014 next).

## Next step
- Ian reviews and merges the 011 PR. Record the decisions in the report on `main`.
- **On "go" (and only then),** run in order, reading each back with `gh api repos/bobdigi80/auditor...`, and record the results in the 011 report and here:
  1. `gh repo edit --visibility public --accept-visibility-change-consequences`
  2. secret scanning and push protection on (`security_and_analysis`)
  3. Dependabot alerts on (`PUT repos/.../vulnerability-alerts`)
  4. branch protection on `main`: `allow_force_pushes=false`, `allow_deletions=false`, no required reviews or checks
  5. wiki and projects off; description from `pyproject.toml`; topics; homepage `https://ianpotts.dev`

  Stop and report on any failure.
- Then draft spec 014.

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
