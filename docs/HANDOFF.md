# Handoff
Updated: 2026-12-14 (end of session: 020 built and merged; the four-part "Building Auditor" series published and linked)

## State
- **`main` is clean and green.** 19 specs Built, 22 ADRs, 734 tests (locally 725 passed and 9 skipped, the Windows skips). Nothing is in flight. No PRs are open in either repo. No model ran all session.
- **Done this session (2026-12-14, afternoon and evening):**
  - **README command reference:** an outside orchestrator tool (llm-orchestrator) added it after the morning's handoff, and Ian merged it as PR #21. It was checked against `cli.py` and `ScanSettings`, and it matches. Its `orch/*` branches and worktrees were deleted on Ian's word. An empty folder of the orchestrator's is left under `C:\src\llm-orchestrator\worktrees\`, outside this repo.
  - **Spec 020, one Auditor comment per scanned folder:** merged as PR #22, with deviations 1–3 accepted. ADR-022.
    - `comment.folder_key` (a slug plus 8 hex digits of SHA-256) names a folder's marker, the Action's scratch folder and its artefact. Whole-repo scans are unchanged.
    - Writing the spec found two more bugs beyond the backlog's: a second scan in one job could post the first folder's `result.json`, and both scans uploaded an artefact with the same name.
    - The decisions commit missed the merge and was cherry-picked onto `main` (`a9bd410`).
  - **Portfolio (all merged and live):**
    - "Building Auditor" Parts 1–4 (PRs #32–#35), each fact-checked against the repo on the day it went out, and each linking the next;
    - cross-links from Part 1's intro and the case study (PR #36);
    - the home page's Auditor card and "Recent writing" (PR #37).

    The case study's build line reads nineteen specs in thirteen days, 734 tests and 22 decisions. `_drafts/` is empty.
- **Earlier the same day (morning session):** 017, 018 and 019 merged; "The test that passed before the fix" published (portfolio PR #30).
- **Still true:** `audit-pr` and `action.yml` have never run end to end, because there's no API key and no `audit` label. Every command the post step runs has run against the real API by hand (019). 020's new shell lines (the "Name this scan" step and the artefact-name expression) are pinned by text tests only.

## Next step
Ask Ian what's next. Candidates:
1. **Backlog (PLAN), each needing a spec:**
   - the Sonnet effort sweep on invoicing (live: ask first, with the cost);
   - the rooms capacity hole (a live run first, to see whether any model reports it).
2. **Another post**, only on his word, one per portfolio PR. Journal angles not yet written:
   - "the bug behind the bug" (020);
   - "fact-check at publish time, not write time";
   - "two agents, one `main`";
   - "predict the diff, then make it" (018);
   - "the two keys on the door" (019);
   - "the advice I wrote this morning broke the build this afternoon";
   - "the test that agreed with the bug";
   - "your AI's output is user input";
   - "the free part ends at CI";
   - "it asked instead of guessing".
3. **Small portfolio polish, if Ian wants it:** on phone, `--no-checker-feedback` in Part 4 wraps between its two hyphens. Fixing it is a CSS change (and a `?v=` bump).
4. **If Ian ever adds an API key:** the README steps stand. After that, a labelled re-run on demo PR #16 would be the Action's first end-to-end run: one Haiku scan capped at $0.50, with his approval first. Note that its 019 comment has the whole-repo marker, so a folder scan there now adds a new comment (020).

## Gotchas discovered
- **"Merged" may not be merged yet.** Portfolio PR #35 was still open when work on the follow-up started. Check `gh pr view <n> --json state` and fetch `main` before building on a PR. Just after a merge, GitHub Pages can serve a 404 for a minute or two while it deploys.
- **The comparison tables' cost column is per cell (3 runs), not per run.** Cost per bug found is the cell's cost over the bugs found in all 3 runs (Part 3's $0.0011 and $0.014).
- **Exact-replacement edits:** a small Python script in the session scratchpad applied `{file: [[old, new]]}` pairs, asserting each old string occurs exactly once and keeping each file's line endings. It made the many CRLF doc edits safe. Re-create it if needed, since the scratchpad isn't kept. A cherry-pick can check a file out with CRLF line endings, so match `\r\n` afterwards.
- **A commit pushed to a PR branch after the merge is stranded.** 020's decisions commit missed PR #22 and was cherry-picked onto `main` afterwards. Check `gh pr view <n> --json state` before pushing more to a PR branch, and after a merge check that `git branch -a --contains <last commit>` lists `main`.
- **`_steps` in `tests/test_workflows.py` returns empty pieces for blank lines between steps.** Filter with `if s.strip()` before indexing into a step (020).
- **Fetch before trusting the handoff.** Other tools (e.g. the llm-orchestrator) can merge into `main` after a handoff is written. Run `git fetch` and `git log main..origin/main` at the start of a session.
- **Posting by hand is as `bobdigi80`, not the bot,** so a hand run of the post step needs `find-comment --author bobdigi80`. `gh api ... --jq .body` adds a trailing newline, so compare bodies as JSON, not with `cmp` (019 demo).
- **The break script must decode pytest output with `errors="replace"`.** Assertion diffs can carry cp1252 bytes on Windows, and a strict decode crashes the reader thread (019).
- **A YAML comment can trip the workflow text tests.** `test_only_auditors_own_comment_is_updated` rejects `--edit-last` anywhere in `action.yml`, comments included (019).
- **`ruff format` also formats Python code blocks inside Markdown files, and CI's `ruff format --check` checks them** (specs included). Run `uv run ruff format --check` with no paths before pushing. Checking only `src tests` let a spec's code block fail CI on PR #19.
- **To check a key change before committing, predict the snapshot diff first** (which recording, which outcome counts), then run `UPDATE_SNAPSHOTS=1` and compare (018).
- **The Write and Edit tools turn a typed escape like backslash-u-FEFF into the real invisible character.** That happened in 017's spec, report and test file. To put an escape into a file, write it from a Python script using `chr(92)` for the backslash. Afterwards, check with `grep -rlI $'\xEF\xBB\xBF' <paths>`. The script `unbom.py` in the 017 session scratchpad turns literal U+FEFF and U+FFFD back into escapes.
- **GNU sed reads `\u` in a replacement as "uppercase the next character",** so `s/x/\\ufeff/` writes `Feff`. Don't use sed for backslash escapes.
- **`sed -i` in Git Bash strips CRLF to LF.** Put the CRs back (`sed -i 's/$/\r/'`) or edit with Python.
- **Write a test first even when the fix looks obvious.** In 017 the checker test passed before the fix, which showed the backlog's claim was wrong.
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
