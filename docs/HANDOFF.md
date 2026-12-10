# Handoff
Updated: 2026-12-10 (end of session: 015 and 016 merged; case study re-scored and live; spec 010 drafted)

## State
- **`main` is clean and green** with specs 015 (known extras, ADR-017) and 016 (tools hardened for untrusted repos, ADR-018) merged. Both reports' decisions are recorded: all recommendations accepted.
- **Live on ianpotts.dev:** the case study shows 015's re-scored precision (portfolio PR #26 merged; checked live: rooms reads "Haiku 0.67 and 0.84. Sonnet 0.87 and 1.00.").
- **In progress: spec 010, the PR-comment GitHub Action, drafted** on `spec/010-pr-comment-action` (pushed, no PR; `specs/010-pr-comment-action.md`). Nothing is built.
- **Still open from the portfolio** (flagged in PR #26, not changed):
  - the case study's "How it was built" line (eleven specs, 524 tests, 16 decisions) is out of date;
  - draft Part 2 tells the D03 story that 015 resolved.
- **Not published:** the four "Building Auditor" drafts in the portfolio's `_drafts/`.

## Spec 010 in brief
- `auditor comment` (pure, no network) turns a scan's `result.json` into one PR comment, with the PR's changed files first.
- A composite `action.yml` and a workflow that runs it when the `audit` label is added.
  - Two checkouts: `main` as the tool, the PR head as the target.
  - The agent stays offline; `gh` posts afterwards, editing the same comment on re-runs.
- Every piece of model text is escaped as hostile: HTML, Markdown, mentions, issue references and autolinks, length caps, and evidence fences longer than any backtick run. It's checked once with `gh api markdown`.
- **Open questions** (recommendations in the spec):
  - Q1: an API-key secret, billed;
  - Q2: run on the label;
  - Q3: a reusable composite action;
  - Q4: scan a folder, changed files first.
- **Needs Ian before the live demo:** add the `ANTHROPIC_API_KEY` secret, create the `audit` label (or approve `gh label create`), and approve each labelled run. The demo is at most 3 Haiku runs, estimated under $0.10, real money on the API key.

## Next step
1. **Ian reviews spec 010** and answers Q1–Q4. Then mark it Approved on the branch, push, and build tests-first:
   1. `comment.py` escaping and rendering;
   2. the `auditor comment` CLI;
   3. `tests/test_workflows.py`;
   4. `action.yml` and `audit-pr.yml`;
   5. the `examples/pr-demo` app;
   6. the `gh api markdown` check;
   7. docs, report and PR;
   8. the live demo PR, only after the secret and label exist, and asking before each labelled run.
2. **The portfolio's two flagged items,** on Ian's word.
3. **Publishing posts:** only on Ian's word, one per PR, using the steps in the portfolio's `handoff.md`. Two new angles in the journal (2026-12-10): the 015 triage, and 016's "a deliberate break that fails nothing".
4. **Backlog (PLAN):**
   - the Sonnet effort sweep;
   - stripping a UTF-8 BOM (re-records everything);
   - `also` on extras;
   - the rooms capacity hole.

## Gotchas discovered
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
