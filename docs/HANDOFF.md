# Handoff
Updated: 2026-12-10 (spec 015 built, PR #13 open, decisions recorded; spec 016 drafted)

## State
- **`main` is clean and green**, as at the end of 2026-12-09. The repo is public at https://github.com/bobdigi80/auditor, and the case study is live at https://ianpotts.dev/work/auditor.html.
- **Spec 015, "known extras", is built** on `spec/015-known-extras`, with the PR open and not merged. The branch's checks: 561 tests pass, 6 skipped (the 5 symlink tests, plus the loans E01 race proof, skipped by design); ruff and pyright strict are clean. No live runs and no usage.
- **What 015 did:**
  - added `[[extra]]` key entries, which count neither for nor against precision (ADR-017);
  - triaged all 67 false positives: 38 are 7 real defects (now extras: invoicing E01–E02, rooms E01–E04, loans E01), 23 are deliberate test gaps, 5 are wrong, and 1 stays a near miss;
  - retired D03 to invoicing E01;
  - pinned recall unchanged with a property test;
  - wrote the re-scored table to `docs/results/015-rescored.md` and re-scored the README.
- **Not published:** the four "Building Auditor" drafts are still in the portfolio's `_drafts/`.

## Next step
1. **Ian reviews and merges PR #13** (spec 015). Its decisions are already answered and recorded in the report: all recommendations accepted.
2. **After #13 merges:** a portfolio PR changing the case study's precision figures to the README's re-scored ones (Haiku 1.00 / 0.88 / 0.84, Sonnet 1.00 / 0.88 / 1.00 for loans / invoicing / rooms, with feedback). It should say extras are excluded since spec 015, link `docs/results/015-rescored.md`, and fix that repo's handoff (it still says the write-up is "on branch `auditor-write-up`"). Run the portfolio's full test steps (see Gotchas). Approved 2026-12-10.
3. **Ian reviews spec 016, "harden the tools for untrusted repos"** (`specs/016-harden-tools.md` on `spec/016-harden-tools`, pushed, no PR) and answers Q1–Q3:
   - Q1: in-process only, no Docker;
   - Q2: refuse every hard-linked file;
   - Q3: a walk cap of 20,000 entries.

   The recommendations are in the spec. Build tests-first once it's Approved. Merge `main` into the branch first if #13 has landed by then.
4. **Publishing posts:** only on Ian's word, one per PR, using the steps in the portfolio's `handoff.md`. A fifth angle now exists: the 015 triage (journal, 2026-12-10).
5. **Backlog candidates (PLAN):**
   - the Sonnet effort sweep;
   - stripping a UTF-8 BOM (re-records everything);
   - `also` on extras;
   - the rooms capacity hole;
   - escaping model text in 010's PR comment.

## Gotchas discovered
- **Check every number in a report against its source before committing.** In 015 a count of extras (8 for 7) went into a commit message, and the check caught it before it reached the README.
- **Extras change the pinned snapshot.** After adding or removing a key entry of any kind, run `UPDATE_SNAPSHOTS=1 uv run pytest tests/test_committed_recordings.py`, and check the diff touches only precision and the outcome counts. `test_known_extras_never_change_recall` guards recall.
- **A replay eval for a results table can go to the scratchpad:** `auditor eval --model <m> [--no-checker-feedback] --out <scratch>`, then `auditor compare <the four folders> --out docs/results/<file>.md`.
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
