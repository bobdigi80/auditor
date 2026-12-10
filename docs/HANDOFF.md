# Handoff
Updated: 2026-12-09 (end of session)

## State at the end of the session
- **`main` is clean and green.** 524 tests, ruff and pyright strict pass, and CI passes. The repo is **public** at https://github.com/bobdigi80/auditor.
- **Merged today:** 007, 012, 008, 013 (feedback on by default), 011 (made public) and 014 (write-up). Every decision is recorded in its report.
- **Live on ianpotts.dev:** the case study at https://ianpotts.dev/work/auditor.html, second in "Selected work".
- **Not published:** four "Building Auditor" drafts in the portfolio's `_drafts/`.
- **In progress: spec 015, "known extras", drafted and awaiting Ian's review.** It's on branch `spec/015-known-extras` (pushed, no PR; `specs/015-known-extras.md`). Nothing is built.

## Spec 015 in brief
- A new key entry, `[[extra]]` (`E01`…), for a real defect that wasn't planted. A finding there counts neither for nor against precision, and not towards recall.
- The guards:
  - every extra needs a proof test, like a planted bug's;
  - a test asserts every recording's recall and bugs hit are unchanged;
  - the report lists each recording's precision before and after;
  - the 008 table stays, with a separate re-scored table.
- The build starts by triaging all 67 false positives in the 36 recordings (invoicing 22 unlisted, 3 near misses and 3 at D03; rooms 37 unlisted; loans 2 unlisted) into real defect, test gap, wrong or duplicate. The table goes in the report.
- **Open questions** (recommendations in the spec):
  - **Q1, D03:** retire it to an extra, with no re-recording. Fixing the sample instead would mean 12 live runs, about $0.75 estimated.
  - **Q2:** the samples' deliberate test gaps aren't extras; they're marked in the triage table.
  - **Q3:** Python extras are proven by a test under `tests/`.
  - **Q4:** update the README "Results so far" to the re-scored precision, then a small portfolio PR for the case study's three precision figures.

## Next step
1. **Ian reviews spec 015** and answers Q1–Q4. Then mark it Approved on the branch, push, and build tests-first:
   1. key schema;
   2. scoring;
   3. integrity tests extended to extras;
   4. triage and proofs;
   5. snapshot regenerated, with the recall-unchanged test;
   6. `docs/results/015-rescored.md` via `auditor compare`;
   7. docs, report, PR.
2. With Q1 (a) there are no live runs. With (b), ask before each re-recording batch.
3. **Publishing posts:** only on Ian's word, one per PR, using the steps in the portfolio's `handoff.md`. The portfolio's own handoff still says the write-up is "on branch `auditor-write-up`"; correct that in the next portfolio PR (that repo makes handoff changes through PRs).
4. Backlog candidates after 015 (PLAN):
   - hardening the tools for untrusted repos, which 010's GitHub Action needs;
   - the Sonnet effort sweep;
   - stripping a UTF-8 BOM (re-records everything).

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
