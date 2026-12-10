# Handoff
Updated: 2026-12-10 (end of session: spec 010 built, PR open; the live demo waits for merge, the secret and the label)

## State
- **`main`:** specs 015 and 016 merged; the case study shows the re-scored precision, live.
- **Spec 010, the PR-comment Action, is built** on `spec/010-pr-comment-action`, with the PR open and not merged:
  - `auditor comment`, pure (`result.json` in, Markdown out), with every model field escaped as hostile;
  - `action.yml`, a composite action, and `.github/workflows/audit-pr.yml`, gated on the `audit` label, with two checkouts and fork PRs skipped;
  - `examples/pr-demo/`, the demo target;
  - ADR-019.

  Checks: 639 pass and 9 skip locally. Escaping was confirmed once with `gh api markdown`: the only links are ours.
- **Not yet done: the live demo.** The workflow takes the action from `main`, so it can only run after the merge (deviation 1).
- **Portfolio PR #27** (`auditor-figures-and-drafts`, CI green, not merged) fixes the case study's "How it was built" line (fourteen specs, nine days, 584 tests, 18 decisions). It also updates draft Part 2 (the D03 story ends with spec 015) and draft Part 4 (re-scored precision, with the first-measured figures kept). When 010 merges, the build line becomes 15 specs, 648 tests and 19 decisions; that's a one-line follow-up in the portfolio.

## Next step
1. **Ian reviews and merges the 010 PR (#15).** Decision 1 (deviations) is accepted and recorded; decisions 2 (the demo) and 3 (marker lookup) are open.
2. **The live demo, only with Ian's go-ahead at each step:**
   1. Ian adds the `ANTHROPIC_API_KEY` repository secret. Never touch secrets.
   2. Create the `audit` label (`gh label create audit --description "Run Auditor on this pull request (billed)"`) if Ian approves, or Ian creates it.
   3. On a branch `demo/010-pr-comment`, change `items // 3` to `items // 2` in `examples/pr-demo/basket.py` and update its test so it still passes. Open the PR and **ask before adding the label**: one Haiku run, about $0.01–0.02, capped at $0.50.
   4. Watch the run (`gh run watch`). Check the comment: the bug found, nothing unescaped.
   5. Add the comment's text and link to the 010 report on `main`, then close the demo PR without merging.

   If the run fails before the scan, it costs nothing; fix it in a small PR.
3. **Ian reviews and merges portfolio PR #27.** After 010 merges, update its build line to 15 / 648 / 19.
4. **Publishing posts:** only on Ian's word. There are three new journal angles from 2026-12-10 (015, 016, 010).
5. **Backlog (PLAN):**
   - the Sonnet effort sweep;
   - stripping a UTF-8 BOM (re-records everything);
   - `also` on extras;
   - the rooms capacity hole;
   - marker-based comment lookup, if another bot comments in a repo using the action.

## Gotchas discovered
- **Never undo a break with `str.replace(broken, original)` when `broken` can be empty.** `"abc".replace("", "x")` gives `"xaxbxcx"`. Save the original bytes and write them back.
- **The audit-pr workflow takes the action from the default branch.** A change to `action.yml` can only be tried live after it's merged.
- **Printing model text on the Windows console fails** (cp1252 has no WORD JOINER). Write to a UTF-8 file instead.
- **Windows won't move a folder while a file under it is open.** A swap after the open can't be staged on Windows, so those tests skip here and run in CI on Linux.
- **To see a Linux-only test fail locally,** use Docker Desktop:
  ```
  MSYS_NO_PATHCONV=1 docker run --rm -v "C:\src\auditor:/src:ro" ghcr.io/astral-sh/uv:python3.13-bookworm-slim bash -c "mkdir /work && cd /src && tar --exclude=.venv --exclude=runs --exclude=.git -cf - . | tar -xf - -C /work && cd /work && uv sync --locked -q && uv run pytest <tests>"
  ```
  It copies the repo, so the local `.venv` is never touched.
- **Every read must go through `RepoRoot.read_checked`.** `test_no_module_reads_a_file_directly` fails on `open`, `read_bytes` or `read_text` in `tools/files.py`, `checker.py` or `agent/tools.py`.
- **Bash heredocs fail here on scripts with quotes and escapes,** even with `<<'EOF'`. Write the script with the Write tool into the scratchpad, then run it with `uv run python <path>`.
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
