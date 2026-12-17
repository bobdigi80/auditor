# Handoff
Updated: 2026-12-17 17:10 (end of session: 025 closed; 026 and 027 merged; 027's upload demoed by hand on PR #32; 028 merged)

## Just completed
- **025 closed out:** deviations 1–4 accepted.
- **Installed tool upgraded** (Ian, to `fc6b05b`, which has 026), and `.local\bin` is on PATH. **The 024 SARIF Viewer check passed** (8 results, links open).
- **Spec 026, tidy-ups** (PR #30, merged): SARIF `contextRegion`s and rule `helpUri`s, a test banner on the `report.html` snapshot, and a scan-level test that `write_run` passes the root.
- **Spec 027, upload to GitHub code scanning** (PR #31, merged as `658a5bc`; ADR-026; deviations accepted):
  - `auditor sarif` writes repo-root paths;
  - rule `help`, and `security-severity` on security results;
  - the Action's opt-in `code-scanning` input;
  - `audit-pr.yml` turns it on.
- **The 027 hand demo worked:** draft **PR #32** shows an "Auditor" check with 2 annotations on its changed lines. **Ian decided to leave PR #32 and its alerts up as a live example.** Don't close it, dismiss the alerts or delete `demo/027-code-scanning` without asking.
- **Spec 028, a Sonnet effort sweep** (PR #33, CI green, merged as `1d3cc3b`; **decisions not yet answered**):
  - 3 live Sonnet `high` + feedback runs of invoicing, recorded;
  - **recall 1.00 in every run** (0.77 at `medium`): B07 and B10 went from 0 of 3 to 3 of 3;
  - $0.6260 estimated;
  - `config_label` now always shows the effort;
  - `docs/results/028-sonnet-effort.md`;
  - 906 passed, 10 skipped.
- Live runs this session: $0.0030 (027 demo) + $0.6260 (028) = **$0.629 estimated**, all on Ian's subscription.

## Current state
- `main` is green, with 028 merged. **One open PR: #32** (the demo; leave it open).
- 26 ADRs. 906 passed, 10 skipped.
- The installed tool is at `fc6b05b`; `uv tool upgrade auditor` picks up 027 and 028.
- **The repo has no `ANTHROPIC_API_KEY` secret and no `audit` label,** so the `audit-pr` workflow has never run end to end.

## Next step
1. **Record 028's decisions on `main`** (report and spec status, as before) once Ian answers them:
   - accept the deviation: the spec's "16k output tokens a run" was a 3-run total (recommend yes);
   - defaults: keep Haiku at `medium`, and add README advice to use `--model sonnet --effort high` where the rules are written down (recommended);
   - next: Haiku at `high` on invoicing (3 runs, about $0.05–0.10 estimated; recommended), Sonnet at `high` on rooms (about $0.65), or a pause.
2. Optional: `uv tool upgrade auditor`.
3. Other backlog candidates:
   - the Action's API key (Ian; at least $5 in credits) and a real workflow run;
   - scanning `main` for the Security tab;
   - SARIF rule names;
   - a per-repo config file;
   - an HTML `eval.md`;
   - rebuilding older reports;
   - OWASP/CWE tags;
   - the rooms capacity hole.

## Open questions / awaiting approval
- 028's three decisions (in its report, `reports/028-sonnet-effort-report.md`).

## Gotchas discovered
- **A state check that only prints doesn't stop the push.** 028's end-of-session journal commit went to the PR branch after #33 had merged, because `gh pr view --json state` printed MERGED in the middle of an `&&` chain and the chain carried on. It was cherry-picked onto `main`. Test the state (`[ "$(gh pr view N --json state --jq .state)" = OPEN ] &&`) before pushing to a PR branch.
- **The comparison table's "Tokens in / out" column is a total over the cell's runs,** not per run, like the cost column. Spec 028 quoted 5.4k output tokens a run as "16k a run". Divide by Runs.
- **Sonnet at `high` effort is quick here:** about 1 minute and $0.21 estimated a run on invoicing (19–20 turns). A 3-run batch took about 3 minutes, not the 15–20 minutes estimated from 008's 9-run batch.
- **Replaying a cell is a free baseline check.** `auditor eval <sample> --model sonnet --effort medium --out <scratch>` reproduced 018's numbers exactly, which proves the comparison's baseline before it's used.
- **Run every deliberate break the report claims before committing the report.** 028's first draft stated a break result that hadn't been run yet. It was run and matched (5 fail), but write the report after the break, not before.
- **Check the repo can run a demo before planning one.** Spec 027 planned a labelled-PR demo, but the repo has no `ANTHROPIC_API_KEY` secret and no `audit` label (`gh secret list`, `gh label list`). Check secrets, labels and settings before writing a live step into a spec.
- **`gh auth refresh` can't run through `!`.** It waits for Enter and a browser one-time code. Ian ran it in a separate terminal. Even then, `gh auth status` still listed no `security_events` scope. It wasn't needed anyway: for a public repo, a classic token's `repo` scope is enough to POST `/code-scanning/sarifs`.
- **A hand upload to code scanning:** gzip the SARIF, base64 it, and POST `{commit_sha, ref, sarif, tool_name}` with `gh api --input` (`sarif_body.py` in the session scratchpad; re-create it if needed). For a PR, use `refs/pull/N/merge` and the PR's `merge_commit_sha`. Then poll `/code-scanning/sarifs/<id>` until `processing_status` is `complete`, and list `/code-scanning/alerts?ref=...`.
- **An `error`-level alert fails the PR's code scanning check.** Auditor's high findings are `error`, so a labelled audit with code scanning on can turn a PR red. That's GitHub's behaviour, not ours.
- **`rtk` condensed `gh secret list` and `gh label list` to nothing (exit 1).** Use `rtk bypass gh ...` for empty-looking `gh` lists.
- **A merge can land while you're adding to the PR.** #31 was merged between the decisions commit and the demo write-up. Check `gh pr view <n> --json state` before each push to a PR branch, as before.
- **Sarif.Multitool exits 1 when `--level` includes `Note` and `--kind Fail`,** even with 0 errors and 0 warnings: the advisory notes count. Validate with `--level "Error;Warning"` for a pass/fail exit code, and run it again with `Note` to read the notes. It's still installed in a previous session's scratchpad (`sarif-tool/sarif.exe`), which a reboot may clear.
- **One Multitool rule id can carry several different notes.** SARIF2012 was both `ProvideHelpUri` and `ProvideFriendlyName`; report 024 summarised it as help links only. Read the message ids in the validator's output file (`results[].message.id`), not a summary of them.
- **Test the wiring, not just the writer.** All of 026's SARIF tests called `sarif_json` directly, so dropping the root in `reporting.write_run` broke nothing until a scan-level test (`test_cli_scan.py`) read the written file. When a new argument is threaded through, break the call site on purpose.
- **The checker drops very short quotes** (`x = 1` is `evidence_too_short`). A hostile or edge-case test needs a quote long enough to be kept, and should assert `len(result.check.kept) == 1` first.
- **The last line of a sample file has no context after it** (`members.py:41`). Don't assert "context on both sides" for every loans finding.
- **Sarif.Multitool usage.** Install it outside the repo with `dotnet tool install Sarif.Multitool --tool-path <scratch>`; no global install needed. Validate with `<scratch>/sarif validate <file> --output <scratch>/out.sarif --log ForceOverwrite --level "Error;Warning;Note" --kind "Fail"`.
  - There's no `--force`. A bad option prints only the help, which looks like output.
  - A relative `--output` lands in the working folder: a stray `x` ended up in the repo root this session (moved out, never committed).
  - It refuses to overwrite without `--log ForceOverwrite`.
- **`gh run watch` straight after `gh pr create` can watch nothing.** The run may not exist yet, so `gh run list` returned an older or empty id and the watch "failed". Check `gh run list --branch <b>` shows `in_progress` for the new commit, then watch that id.
- **A hostile test must reach the code it tests.** Twice more this session, a safety test passed for the wrong reason:
  - the schema dropped a multi-line title (023);
  - a `../` id pointed at a folder that didn't exist (025).

  Each time, assert the hostile input is kept or found before asserting it's safe, and add a deliberate break.
- **Code that was safe can become unsafe when a new caller feeds it new input.** `summary_lines` trusted the model name because it came from settings, until `show` fed it a file from the repo (025). When adding a caller, re-ask where each input comes from.
- **Windows junctions make directory-link tests run locally** (`_link_dir` in `tests/test_terminal_output.py`, via `mklink /J`, which needs no privilege). Only file symlinks need Linux or Docker.
- **Test modules can share helpers** (`from .test_html_report import scan_result`), but import only non-`test_` names, or pytest collects the imported tests twice.
- **Inline `uv run python -c "..."` with `\n` and quotes inside Bash double quotes broke an edit** (024). Use the Edit tool, or a script file plus the JSON-driven `replace.py` in the scratchpad (re-create it if needed: exact `{file: [[old, new]]}` pairs, each `old` occurring once, keeping CRLF).
- **`tests/snapshots/report.html` looks like a real report, but its links can't open.** They hold `<root>`, and VS Code says "Path does not exist". To hand Ian a page to click, give the full path of a real run's `report.html` (or open it with `Start-Process`), never the snapshot. A banner on the snapshot is in PLAN's backlog.
- **A hostile test input can be thrown out before it reaches the code under test.** The findings schema refuses a title with a line break, so a hostile finding with `\n` in its title was dropped as *invalid*, and a "no control characters in report.md" test passed with no fix (023). Assert the hostile finding is kept (or dropped by the checker, not the schema) before asserting it's clean.
- **The public-readiness test refuses a Linux home-folder path too** (a CI runner's, say), not only Windows user folders. Even a placeholder user name fails it. Describe such paths in words (023's spec).
- **`git add` early can put files in the wrong commit.** 023's report and screenshot were staged before the docs commit and went in with it. Run `git diff --cached --stat` before each commit.
- **A Bash heredoc appended to a CRLF file leaves LF lines in it.** Normalise afterwards (read bytes, `\r\n`→`\n`→`\r\n`) or edit with the replace script.
- **`grep -P '[\x{...}]'` matched every file here.** To find invisible or control characters, use a Python script that checks `unicodedata.category` for `Cf` and `Cc` (`find_cf.py` in the session scratchpad; re-create it if needed).
- **The auto-mode classifier can give "no verdict" for a PowerShell call sent in parallel with another call.** Send it again on its own; it went through both times.
- **`uv tool install` puts `auditor.exe` in the user's `.local\bin`, which may not be on PATH.** Run it by full path (`"$env:USERPROFILE\.local\bin\auditor.exe"`) until `uv tool update-shell` is run. `uv tool upgrade auditor` rebuilds from the latest `main`.
- **Deliberate breaks as a script:** `breaks.py` in the session scratchpad applied `(file, old, new, tests)` breaks one at a time, ran the tests and wrote the original bytes back in a `finally`. It's safer than editing by hand, and it reports how many tests each break fails.
- **Ian may merge while the handoff is being written.** Tonight #23, #24 and #25 were all merged during the handoff, so the first draft described open PRs, and the push was rejected. Before committing a handoff, run `git fetch` and `gh pr list --state all --limit 5`.
- **`pytest ... | tail` in an `&&` chain never fails the chain, again.** The handoff commit went in with a failing public-readiness test (caught before the push, which was rejected anyway). Run the tests as their own step, read the result, then commit.
- **The public-readiness test also scans specs and the handoff.** An example home-folder path (a Windows user folder with any name) fails it. Describe such paths in words (022, deviation 2, and this handoff's first draft).
- **A PR written by another tool can go stale against yours.** #24 documented `scan` from before 021. Check other open PRs that touch the same files before merging a spec, and say so in its PR.
- **Bash heredocs still mangle backslash escapes** (`\n`, `\x1b`) in Python edit scripts, even with `<<'EOF'`: exact-match edits failed twice today. Write the script to the scratchpad with the Write tool and run it with `uv run python <path>`. The Edit tool is fine for one-off source edits.
- **The Write tool turned typed `\u2060` and `\u202e` escapes into real invisible and bidi characters, again** (017's gotcha): in `reporting.py`, a test file and a report. The formatter's diff showed them. `escape_invisibles.py` in the session scratchpad turns any Unicode format character (category Cf) back into a backslash-u escape, built with `chr(92)`. Run it on every new file before committing, and re-create it if needed.
- **A force push is refused by the auto-mode permission classifier.** To build on an unmerged PR, merge its branch into yours and push normally. The second PR shows both specs' commits until the first merges.
- **`git stash pop` onto a moved branch can conflict and keep the stash.** For regenerable text, restore the files from `HEAD` and regenerate them, rather than resolving the conflict.
- **`rtk` condenses `pytest --collect-only -q` to "No tests collected".** Use `rtk bypass uv run pytest --collect-only -q` to count tests.
- **`gh pr checks --watch` can die on a GitHub GraphQL error.** `gh run watch <run id> --exit-status` was reliable.
- **Headless Edge is a browser on every Windows machine:** `"/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" --headless=new --disable-gpu --hide-scrollbars --window-size=1100,1500 --screenshot="<windows path>.png" "file:///<path>.html"`. It runs the page's script under its CSP. `--blink-settings=preferredColorScheme=1` forces light; without it, it follows the system (dark here). It can't click, so pre-set state in a copy of the page instead (e.g. untick a checkbox).
- **Docker Desktop wasn't running,** so the Linux-only symlink tests first ran in CI. Start it before using the Docker recipe below.
- **`shutil.get_terminal_size()` falls back to 80 columns when output is redirected.** Since 022, `cli.terminal_width()` passes no width unless stdout is a terminal.
- **Typer's `CliRunner(charset="cp1252")`** gives a strict cp1252 stdout: a faithful test of a Windows console that can't encode model text.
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
