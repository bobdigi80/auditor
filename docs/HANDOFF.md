# Handoff
Updated: 2026-12-10 (end of session: 015, 016 and 010 merged; portfolio #26 and #27 merged; the PR-comment demo waits for the API key)

## State
- **`main` is clean and green.** It has specs 015 (known extras, ADR-017), 016 (tools hardened for untrusted repos, ADR-018) and 010 (PR-comment Action, ADR-019) merged: 15 specs Built, 19 ADRs, 648 tests (CI: 646 passed + 2 skipped).
- **Live on ianpotts.dev:** the case study shows 015's re-scored precision, and its build line from portfolio #27: "Fourteen specs in nine days, with 584 tests and … 18 architectural decisions". Portfolio PR #28 brings it up to 15 specs / 648 tests / 19 decisions.
- **Drafts:** Part 2 tells how the D03 story ended; Part 4 uses the re-scored precision. All four are still unpublished.
- **The PR-comment Action is merged but has never run live.** It needs the `ANTHROPIC_API_KEY` secret and the `audit` label (neither exists yet), and Ian's approval for the run.
- **010 decisions:** 1 (deviations) accepted. 2 (the demo) is waiting on the key. 3 (marker lookup in the backlog) is unanswered; recommend yes.

## Billing, answered today
The API is billed separately from Claude Pro. Pro includes no API usage, and the API has no free tier; Max, Ultra and Team plans include some monthly API credits. The minimum Console credit purchase is $5 (pricing page, checked 2026-12-10). Ian's setup steps are in the README, "Use it on pull requests" → "Setting up the API key". Recommended: prepaid credits with auto-reload off, so the balance is the spending cap.

## Next step
0. **Talk first: Ian would rather not use an API key.** Discuss these options before any setup:
   - (a) **demo without the Action:** scan the demo PR's code locally on the Claude login, then `auditor comment` and `gh pr comment` by hand. A real comment, no key, but the workflow itself stays untested live;
   - (b) **a self-hosted runner on Ian's machine,** using his login. It needs care: on a public repo a self-hosted runner must never run fork PRs or untrusted code;
   - (c) **leave the Action untested live,** saying so in the README and the 010 report.

   Steps 1-3 below apply only if Ian chooses the API key after all.
1. **Ian sets up the key** (README steps 1–4): Console account, $5 of credits, a key named `auditor-github-actions`, and the repository secret `ANTHROPIC_API_KEY`. Never handle the key or the secret yourself; you can confirm the secret's name exists with `gh secret list` once Ian says it's added.
2. **The `audit` label:** Ian creates it, or approves `gh label create audit --description "Run Auditor on this pull request (billed)"`.
3. **The demo, asking before the labelled run:**
   1. On branch `demo/010-pr-comment`, change `items // 3` to `items // 2` in `examples/pr-demo/basket.py`, and its test's expected 600 to match, so the demo's own tests still pass. Open the PR.
   2. Ask Ian, then add the label: one Haiku run, about $0.01, capped at $0.50.
   3. `gh run watch`. Check the comment: the planted bug found, nothing unescaped, the header's cost.
   4. Add the comment and its link to `reports/010-pr-comment-action-report.md` on `main`, record decisions 2 and 3, and close the demo PR without merging.

   If the run fails, read the job log first. A failure before the scan step costs nothing.
4. **Portfolio PR #28** (`auditor-build-line`, CI green) updates the case study build line to fifteen specs, 648 tests and 19 decisions. Ian merges it; then check the live page.
5. **Publishing posts:** only on Ian's word, one per PR. Journal angles from 2026-12-10: the 015 triage; "a deliberate break that fails nothing" (016); "your AI's output is user input" (010); "the free part ends at CI".
6. **Backlog (PLAN):**
   - the Sonnet effort sweep;
   - stripping a UTF-8 BOM (re-records everything);
   - `also` on extras;
   - the rooms capacity hole;
   - marker-based comment lookup.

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
