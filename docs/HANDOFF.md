# Handoff
Updated: 2026-12-15 22:10 (end of session: 021 and 022 built and merged; PR #24 merged; README fix in PR #26)

## Just completed
- **Resumed and reoriented.** Ian asked what Auditor is for (the plan's two goals: learning Python and AI engineering, and a portfolio piece; the product is "the model writes, a dumb check reads"). He asked whether it checks against OWASP: not formally. There's a `security` category, every planted security bug was found in 12 of 12 runs, and OWASP/CWE tags are now a backlog item. Then he asked "is it hard to use?". Ian is the audience for now. That led to two specs, both merged tonight.
- **Spec 021, a command line for daily use** (merged as PR #23; ADR-023):
  - installs with `uv tool install git+https://github.com/bobdigi80/auditor`; `auditor scan` with no path scans `.`;
  - the start line shows the caps; the terminal lists the findings, highest severity first; `--open`;
  - runs go to a self-ignoring `<repo>/.auditor/runs/`, which `IGNORED_DIRS` hides from the tools. Before the fix, a test showed the checker *keeping* a finding that quoted an earlier run's report;
  - links at `.auditor`, `.auditor/runs` and `.auditor/.gitignore` are refused (found in review, S6);
  - model text goes through `reporting.safe_text`, and stdout and stderr write `?` for unencodable characters.

  All its decisions are answered. **Live hand demo** (approved): Haiku on a copy of loans as the installed tool, 10 turns, 18 s, **$0.0050 estimated**, 7 kept, 0 dropped, `git status` clean.
- **Spec 022, an HTML report for each scan** (merged as PR #25; ADR-024):
  - `report.html` beside `report.md` (`html_report.render_html`): filters; a card per finding with the code in context and a `vscode://file/` link; the dropped findings, open by default;
  - everything escaped, and a CSP that allows only the page's own script and style **by SHA-256 hash** (deviation 1: not `'unsafe-inline'`);
  - `--open` opens `report.html`; finding lines aren't cut when stdout isn't a terminal;
  - checked in headless Edge: the script runs, a filter works, an injected script is refused. Screenshots are in `reports/022/`.

  **Its decisions are not yet recorded** (see Next step).
- **PR #24** (from the llm-orchestrator, not this session) was also merged. It added a per-command reference to the README, written before 021 merged, so two lines went stale: `scan` "has no options of its own", and `--out` defaults to `runs` for both commands. **PR #26** (`spec/021-readme-scan-options`) fixes both, checked against `auditor scan --help`. It's docs only and **open**.
- `main` after the merges: **798 tests, 788 passed and 10 skipped locally** (CI on #25: 796 passed, 2 skipped). 23 ADRs before tonight, now 24.

## Current state
- `main` is green and clean. One PR is open: **#26** (README fix, ready to merge).
- The command isn't installed on Ian's machine yet; this session only installed into throwaway scratchpad tool folders.
- `git stash list` may show one stale entry ("a44216d Handoff: end of session; 020 merged..."). It held this handoff's first draft, which conflicted with the merges and was regenerated. It's safe to drop: `git stash drop`.

## Next step
1. **Ian merges #26.**
2. **Record 022's decisions on `main`** (`reports/022-html-report-report.md`; append to its decisions and the spec's status line, as 020 and 021 did):
   - deviations 1–4 (recommend yes);
   - Q4, the live hand demo: one Haiku scan of loans, about $0.005 estimated, then Ian clicks a link through to VS Code, the first real click (recommend yes; ask first, with the cost);
   - whether the terminal's `report:` line should name `report.html` (recommend yes, in the next spec).
3. **Install it for real:** `uv tool install git+https://github.com/bobdigi80/auditor` on Ian's machine (his call), then `auditor --version`. **Check `uv tool upgrade auditor`** after the next merge. It's unproven: it said "Nothing to upgrade" today, correctly, because `main` hadn't moved. The fallback, in the README, is `uv tool install --reinstall git+...`.
4. **Then spec 023.** Candidates, all in PLAN's backlog with their sources:
   - the terminal `report:` line pointing at the HTML;
   - `report.html` in the Action's artefact;
   - `--no-links`;
   - SARIF output;
   - OWASP/CWE tags (schema change, re-record);
   - a per-repo config file;
   - `auditor runs` / `show`;
   - escaping model text in `report.md`;
   - rebuilding `report.html` for old runs;
   - an HTML `eval.md`;
   - the rooms capacity hole (a live run first);
   - the Sonnet effort sweep (live).

## Open questions / awaiting approval
- 022: deviations 1–4, the Q4 demo, and the `report:` line (above).

## Gotchas discovered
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
