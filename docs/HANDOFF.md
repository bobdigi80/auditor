# Handoff
Updated: 2026-12-09 (night, after going public)

## Just completed
- **The repo is public:** https://github.com/bobdigi80/auditor (2026-12-09).
  - Spec 011 was merged (PR #11) with all its decisions accepted. On Ian's "go", I ran and read back all five steps:
    1. public visibility;
    2. secret scanning with push protection;
    3. Dependabot alerts;
    4. `main` protected against force-push and deletion (including admins; no required PRs or checks, so direct pushes still work);
    5. the repo page (description, homepage, topics; wiki and projects off).
  - Results: `reports/011-make-public-report.md`, "Going public". CI is green on `e656247`. Dependabot's dependency graph runs succeeded.
- **What 011 built:**
  - an MIT licence;
  - the front-page README;
  - every CLI default read from `ScanSettings`;
  - `tests/test_public_ready.py`, which fails on real email addresses, home paths, `runs/` or `.env` files, and files over 1 MiB;
  - a clean full-history audit (gitleaks, emails, home paths, ignored files, identities).
- Earlier today: 013 (feedback on by default), 008, 012 and 007 merged.

## Decisions (2026-12-09)
- **011:** all recommendations accepted: deviations 1–3; the README results table stays at the feedback rows; go public (done); 014 next.
- **014 = write-up:** a case study plus 3–4 posts, modelled on the JobFit series in `C:\src\portfolio\_posts`, drafted on a branch and PR in the portfolio repo. The approved spec is the go-ahead to touch that repo; nothing before it.

## Next step
- **Draft spec 014 (the write-up).** Inputs:
  - `docs/BUILD_JOURNAL.md` (about 20 `**Blog angle:**` markers);
  - the reports (008's numbers in particular);
  - `docs/results/008-comparison.md`;
  - the JobFit posts for format (front matter `title` and `description`, "Part N of a short series" line, British English, first person).

  Questions to settle in the spec: which angles make the 3–4 posts; the post dates and file names; whether the case study is a post or a separate page type in the portfolio; and whether the posts link to specific commits, reports or specs in the now-public repo.
- **From now on the repo is public:** anything pushed is visible at once. `test_public_ready.py` and gitleaks run on every commit and in CI.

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
