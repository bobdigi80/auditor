# Handoff
Updated: 2026-12-14 (end of session: 020 merged; the four-part series is live; cross-links in portfolio PR #36)

## State
- **`main` is clean and green** (CI on `4bb7216`). 19 specs Built, 22 ADRs, 734 tests (locally 725 passed and 9 skipped). Nothing is in flight in this repo.
- **020 merged** as PR #22. It gives one comment, scratch folder and artefact per scanned folder, keyed by a slug plus a short hash (`comment.folder_key`), and the whole repo is unchanged. ADR-022. The report is `reports/020-comment-per-folder-report.md`. Deviations 1–3 are accepted. No model ran, and there was no hand demo (Q4).
- **Portfolio:** all four "Building Auditor" parts are live (PRs #32–#35). **PR #36, open for Ian to merge,** links the series from Part 1's intro and from the case study ("What I learned" ends with links to all four parts and the standalone post). CI passed, including the link check over the Jekyll build. Not done, for Ian to decide: the home page's "Recent writing" list and Auditor card don't mention the Auditor posts (the JobFit card has "Read the series").
- **Part 4, "Let the checker talk back", is live** (PR #35, merged; dated 21:40 UTC). Its part mentions link, and so do Part 3's "part 4" mentions and its "Next" line, so the series is linked in order. Its Sonnet precision figures match the latest table (`018-rescored.md`): 0.78 → 0.88, 0.93 → 1.00, 1.00 held. CI passed and the screenshots were checked by eye. On phone, `--no-checker-feedback` wraps between its two hyphens: readable, and a CSS change if Ian wants it fixed. `_drafts/` is now empty.
- **Part 3, "The smaller model won two out of three", is live** (portfolio PR #34, merged; dated 21:30 UTC).
- **Part 2, "A fair test for an AI code reviewer", is live** (portfolio PR #33, merged; dated 21:00 UTC).
- **Part 1, "Read the first message", is live** (portfolio PR #32, merged): moved from `_drafts/` to `_posts/` (dated 20:00 UTC), and the case study's build line now reads nineteen specs in thirteen days, 734 tests and 22 decisions. Its figures were re-checked against the 005 report and `agent/options.py`. CI passed, and the CI screenshots (desktop, and phone dark) were checked by eye. Parts 2–4 are still drafts. Once Part 2 is live, Part 1's "Next: …" line should become a link.
- **Merged this session:**
  - **017**, PR #17: one decoder for file text that drops a leading UTF-8 BOM, and recording labels that are never absolute. The checker turned out never to have had the BOM bug (deviation 1). Follow-up PR #20 corrected the sample BOM test's comment.
  - **018**, PR #18: `also` on known extras, and in any file. Invoicing E02's near miss became an extra. Haiku invoicing without feedback went 0.83 → 0.87 (`docs/results/018-rescored.md`). ADR-020.
  - **019**, PR #19: the PR comment carries a hidden marker. The Action updates only a comment with both the marker and `comment-author`, and the lookup is in Python (`auditor find-comment`). ADR-021. The hand demo on PR #16 created, then updated, [comment 7698037502](https://github.com/bobdigi80/auditor/pull/16#issuecomment-7698037502).
  - Every report's decisions are recorded. No model ran all session.
- **Portfolio:** PR #30 is merged and live. "The test that passed before the fix" is at https://ianpotts.dev/writing/building-auditor-the-test-that-passed-before-the-fix/, and the case study reads eighteen specs in thirteen days, 707 tests and 21 decisions. The four-part "Building Auditor" series is still in `_drafts/`.
- **README command reference (after the handoff):** an outside orchestrator tool added a "Command reference" section on `orch/20261214-1635-add-a-command-reference-section-to-the/{task,piece-1}` (worktrees under `C:\src\llm-orchestrator\worktrees\`). Ian merged it as PR #21 (`978e133`). It was checked against `cli.py` and `ScanSettings`, and it all matches. The `orch/*` branches (local and remote) and their three worktrees were deleted on Ian's word.
- **Still true:** `audit-pr` and `action.yml` have never run end to end, because there's no API key and no `audit` label. Every command the post step runs has now run against the real API by hand.

## Next step
Portfolio PR #36 (series links) waits for Ian to merge. Then ask what's next. Candidates:
1. **Another post**, only on his word and one per portfolio PR:
   - the home page: add the Auditor posts to "Recent writing" and a "Read the series" link to the Auditor card; or
   - a journal angle:
     - "predict the diff, then make it" (018);
     - "the two keys on the door" (019);
     - "the advice I wrote this morning broke the build this afternoon";
     - "the test that agreed with the bug";
     - "your AI's output is user input";
     - "the free part ends at CI";
     - "it asked instead of guessing".
   If the series is published, its parts may want a link to the new post.
2. **Backlog (PLAN), each needing a spec:**
   - the Sonnet effort sweep (live: ask first, with the cost);
   - the rooms capacity hole (needs a run to report it first).
3. **If Ian ever adds an API key:** the README steps stand. After that, a labelled re-run on demo PR #16 would be the Action's first end-to-end run: one Haiku scan capped at $0.50, with his approval first.

## Gotchas discovered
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
