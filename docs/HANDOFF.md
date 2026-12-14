# Handoff
Updated: 2026-12-14 (010 demo done by hand without an API key; decisions 2 and 3 recorded)

## State
- **`main` is clean and green.** 15 specs Built, 19 ADRs, 648 tests (CI: 646 passed + 2 skipped; locally 639 passed + 9 skipped, the Windows skips).
- **010 is closed out.** Decisions 1–3 are all answered. Decision 2 was option (a): no API key, so the demo was done by hand. Decision 3 was yes, and marker-based comment lookup is in PLAN "Later / maybe".
- **The demo:** demo PR #16 got a real comment (https://github.com/bobdigi80/auditor/pull/16#issuecomment-7691777956). A local Haiku scan of `examples/pr-demo` took 7 turns, 12 s and an estimated $0.0025 on the Claude login. It found the planted `items // 2` at `basket.py:41` and, without being asked, the test edited to lock in 900. Both were kept and none dropped. PR #16 was closed unmerged; its branch `demo/010-pr-comment` is kept.
- **The `audit-pr` workflow and `action.yml` have never run live.** The README ("Use it on pull requests"), the 010 report, the spec status and PLAN all say so. The repo has no `ANTHROPIC_API_KEY` secret and no `audit` label.
- **Portfolio:** PR #28 is merged (15 specs / 648 tests / 19 decisions). PR #29 links the demo comment, waiting for Ian. The four post drafts are still unpublished.

## Next step
Ask Ian what's next. Candidates:
1. **Portfolio PR #29** (`auditor-demo-comment`, CI green) adds "On a pull request" to the case study, linking the demo comment. Ian merges it; then check the live page. Publishing posts is also only on his word, one per PR. Journal angles: the 015 triage; "a deliberate break that fails nothing" (016); "your AI's output is user input" (010); "the free part ends at CI"; "the test that agreed with the bug" (2026-12-14).
2. **Backlog (PLAN), each needing a spec:**
   - the Sonnet effort sweep (live runs: ask first, with the cost);
   - stripping a UTF-8 BOM (re-records everything);
   - `also` on extras;
   - the rooms capacity hole;
   - marker-based comment lookup.
3. **If Ian ever adds an API key:** the old steps stand. Ian adds the secret (README "Setting up the API key"), the `audit` label is created, and a labelled re-run on a reopened demo PR is one Haiku run capped at $0.50, with his approval first.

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
