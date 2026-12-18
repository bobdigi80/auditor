# Architectural decisions

Append-only. To reverse a decision, add a new entry that supersedes it.

## ADR-001: Python 3.13 with uv, ruff, pyright and pytest
- Date: 2026-12-02
- Status: Accepted
- Context: The project exists to learn Python for AI work, so the toolchain should be the modern default a Python team would expect, not a legacy setup.
- Options considered: pip + venv + requirements.txt; Poetry; uv. Type checking with mypy or pyright.
- Decision: Python 3.13, uv for environments, dependencies and the lockfile; ruff for lint and format; pyright in strict mode; pytest.
- Consequences: One fast tool (uv) replaces pip, venv and pip-tools. Strict pyright gives C#-like type safety, at the cost of some annotation work. uv and Python must be installed on this machine (neither is yet).

## ADR-002: Claude API, paid, with a spend cap
- Date: 2026-12-02
- Status: Accepted
- Context: JobFit avoided paid AI. Here the model is the subject of the project, and the Claude API is the most relevant skill for AI engineering roles.
- Options considered: a free tier (Gemini, as JobFit uses); a local model; the Claude API with a cap.
- Decision: The Claude API, with a monthly spend limit set in the Claude Console before the first live call. Start with the cheapest current model (Haiku) and compare it with Sonnet in the evals. Model IDs and prices are confirmed when spec 005 is written.
- Consequences: Real but small cost. Every live call needs my approval with an estimate (CLAUDE.md). Cost is measured and reported on every run.

## ADR-003: Hand-written agent loop first, Agent SDK later
- Date: 2026-12-02
- Status: Accepted
- Context: The point is to understand how agents work, not just use one.
- Options considered: Claude Agent SDK from the start; a framework (LangChain etc.); a hand-written loop on the Messages API.
- Decision: Write the tool-use loop by hand on the Messages API (spec 005). Rebuild the same task on the Claude Agent SDK in spec 009 and compare the two.
- Consequences: More code early, but every part of the loop is understood and tested. The comparison becomes a blog post with numbers.

## ADR-004: Read-only tools confined to the target repo
- Date: 2026-12-02
- Status: Accepted
- Context: The agent is driven by model output, which can ask for anything. An audit tool must not change or leak what it audits.
- Options considered: give the agent a shell; give it file and search tools; read-only tools with path confinement.
- Decision: The agent only gets `list_files`, `read_file` and `grep`, all resolved against a fixed root with `..` and symlink escapes rejected. Any tool that writes, executes or reaches the network needs a new ADR and my approval.
- Consequences: Some bugs can't be confirmed by running code yet (backlog: a network-less Docker sandbox).

## ADR-005: Every finding needs a verified evidence quote
- Date: 2026-12-02
- Status: Accepted
- Context: Models invent plausible findings. JobFit's rule, "the model writes, a dumb check reads", worked there and applies even more here.
- Options considered: trust the model; ask a second model to review; deterministic verification.
- Decision: Each finding must quote the code it refers to. The checker confirms the quote appears at (or within a small window of) the cited line in the cited file, and drops the finding otherwise, with the reason recorded. The checker is plain, unit-tested code.
- Consequences: Some true findings without a good quote are lost; the eval measures how many. Invented findings never reach the report.

## ADR-006: CI and tests never call the API
- Date: 2026-12-02
- Status: Accepted
- Context: Tests must be free, fast and deterministic, and CI should hold no API key.
- Options considered: live calls in CI with a key; mocks only; recorded responses replayed.
- Decision: Unit tests use a fake client. The eval in CI replays recorded responses from `tests/recordings/`. Live runs happen locally, on demand, with approval.
- Consequences: Recordings must be refreshed when the prompt or tools change, and checked for secrets before they're committed.

## ADR-007: typer for the CLI, uv_build as the build backend
- Date: 2026-12-02
- Status: Accepted
- Context: Spec 001 chose typer (Q3); building it showed typer 0.29 depends on pydantic, and `uv init` set `uv_build` as the backend.
- Options considered: typer, click or argparse; uv_build or hatchling.
- Decision: typer, accepting pydantic as a runtime dependency from now on (it was due in spec 003). `uv_build` as the build backend.
- Consequences: pydantic is available to every later spec without a separate approval. One toolchain (uv) handles environments, locking and building.

## ADR-008: The checker's matching rules
- Date: 2026-12-02
- Status: Accepted
- Context: ADR-005 says every finding needs a verified quote, but not what "verified" means. The eval's numbers (006, 008) depend on the exact rules, so they need recording.
- Options considered: exact line only, or a window of ±3 or ±10 lines; whitespace normalising or exact text; a minimum quote length of none, 6 or 10 characters; rejecting the whole response for one invalid finding, or dropping only that finding.
- Decision:
  - The quote must start within ±3 lines of the cited line; the nearest match wins.
  - Only whitespace is normalised: lines are stripped and runs of whitespace collapsed. Case and punctuation must match.
  - A multi-line quote must be a contiguous block.
  - A quote needs at least 6 non-space characters.
  - Each invalid finding is dropped on its own, with reason `invalid`, never repaired.
  - A second finding with the same file, matched line and category is a duplicate.
  - `ScanResult` moves from 003 to 005, because its numbers come from the agent loop.
- Consequences: The constants live in `checker.py`. Changing them changes eval results, so it needs a spec and a new ADR. The eval should report how often `matched_line` differs from the cited line, to show whether the window is right.

## ADR-009: Answer keys are TOML files beside the scanned root, pinned by anchors
- Date: 2026-12-03
- Status: Accepted
- Context: The eval (006) scores the agent against a list of planted bugs. That list must be readable by the eval, invisible to the agent, and impossible to let drift away from the code it describes.
- Options considered:
  - Format: YAML (needs PyYAML), JSON (no comments), TOML (stdlib `tomllib`).
  - Location: inside the sample in an ignored directory, or beside the scanned root.
  - Line ranges alone, or ranges plus a quote.
- Decision:
  - Each sample is `samples/<name>/repo/` (the scanned root) plus `samples/<name>/answer_key.toml` beside it, so the sandbox (ADR-004) keeps the key out of the agent's reach; a test proves it.
  - The key is TOML, loaded with `tomllib` into frozen pydantic models (`auditor.evals.answer_key`). Invalid keys are errors, never repaired.
  - Every entry has an `anchor`: a one-line quote that must be on the first line of its range. Overlapping entries in the same file are rejected, so a finding can match at most one entry.
  - Samples include decoys (code that looks wrong but isn't); a finding on a decoy is a known false positive.
- Consequences: No new dependency. Editing a sample without updating its key fails the tests instead of silently scoring the wrong lines. The cost is one short quote per entry, and keeping the key's line numbers current by hand.

## ADR-010: The agent runs on the Claude Agent SDK, under my Claude Code login
- Date: 2026-12-08 (decided 2026-12-03, in the revision of spec 005)
- Status: Accepted. Supersedes ADR-002 and ADR-003.
- Context: I don't want an API key, or any spend beyond the Claude Pro subscription I already pay for. The Claude Agent SDK runs the Claude Code CLI (bundled in the package), which uses whatever Claude Code is logged in with, so runs count against my Pro usage limits instead of a bill. Anthropic's docs say third-party developers must not *offer* claude.ai login in products built on the SDK; this is a personal tool, run by me on my own login.
- Options considered: the paid Claude API with a hand-written Messages API loop (ADR-002, ADR-003); the Claude Agent SDK on a subscription login; the Agent SDK on an API key.
- Decision:
  - The agent runs on `claude-agent-sdk`, authenticated however the local Claude Code is set up. There is no `anthropic` package and no API key in this project.
  - `auditor scan` refuses to run when `ANTHROPIC_API_KEY` or `ANTHROPIC_AUTH_TOKEN` is set, unless `--allow-api-key` is passed, so a stray key can't quietly turn "no extra spend" into a bill.
  - The agent is isolated in its options: no built-in Claude Code tools (`tools=[]`), none of my settings, CLAUDE.md, hooks or plugins (`setting_sources=[]`), no MCP servers but ours (`strict_mcp_config=True`) and none of my account's claude.ai connectors (`ENABLE_CLAUDEAI_MCP_SERVERS=false`; the first live run showed `setting_sources=[]` doesn't cover them), no skills listed (`skills=[]`), `permission_mode="dontAsk"`, our system prompt only, and only our four in-process MCP tools allowed.
  - The caps are the SDK's: `max_turns`, and `max_budget_usd` on its client-side cost estimate, which on a subscription is a usage measure rather than a charge.
  - The public README points anyone else to an API key, as Anthropic's terms ask, and doesn't present subscription login as the way to run it.
- Consequences:
  - No money is spent; runs use part of my Pro allowance, so eval specs (006, 008) must say how many runs they make and spread them out.
  - The SDK owns the loop: caps can overshoot by a turn, context handling is the SDK's, and "cost" is an estimate. The hand-written loop (ADR-003's learning goal) moves to PLAN "Later / maybe"; the old spec 009 (rebuild on the SDK and compare) is now spec 005.
  - The SDK validates each tool call's input against the tool's JSON schema before our handler runs, so a malformed `report_findings` call is rejected whole and the model resubmits. Scans count rejected report calls rather than individual malformed findings (spec 005 report, deviation 1).
  - Unchanged: the sandboxed read-only tools (ADR-004), verified evidence (ADR-005, ADR-008) and tests that never call a model (ADR-006). The SDK version is pinned in `uv.lock` and its use is kept to `agent/options.py`, `agent/run.py` and `agent/tools.py`.

## ADR-011: How the eval matches findings to an answer key
- Date: 2026-12-08
- Status: Accepted. Extends ADR-009 (the key format gains `also`).
- Context: Every number `auditor eval` reports depends on when a finding counts as finding a planted bug. Spec 005's live runs showed two cases the obvious rule gets wrong: B08 was quoted from the `return` one line above the dead code, and B06 was reported where its effect shows, in the caller.
- Options considered: match on the cited line, or on where the checker found the quote; on the quote's first line, or on its whole span; require the category to match, or not; widen ranges, add alternative locations, or accept misses; count unlisted findings and duplicates against precision, or not.
- Decision:
  - Only findings the checker kept are scored. A finding's **span** runs from `matched_line` (where the checker found the quote) over the quote's lines.
  - A finding is **at** an entry when the file matches and its span overlaps the entry's range or any of its `also` ranges. If it's at several, the largest overlap wins, and a tie goes to the range that starts first.
  - Outcomes: `hit` (the first finding at a bug), `duplicate` (a later one at the same bug; counted neither way), `decoy`, `near_miss` (at no entry, but within the checker's `WINDOW` of 3 lines of a bug), `unlisted`. Decoys, near misses and unlisted findings are all false positives; near misses and unlisted ones are listed in `eval.md` for review.
  - Category is recorded, not required. Category agreement (hits in the key's category / hits) is reported separately.
  - `recall` = bugs hit / bugs; `precision` = hits / (hits + decoys + near misses + unlisted), or none when nothing was kept.
  - A planted bug may list `also` locations in its own file, each with a first-line anchor, under the same no-overlap rule as entries. B06 has `also = [64, 65]`.
  - Recordings are replayed through the real tools; one made with different prompts or tools (`agent_hash`), or whose tool outputs no longer match, is stale and fails.
- Consequences: The rules live in `evals/score.py`, and `tests/snapshots/recordings.scores.json` pins what every committed recording scores, so a change to them shows up as a diff. Changing them needs a spec and a new ADR. Unplanted real problems count against precision until an approved key change lists them.

## ADR-012: Samples in any language, built and tested in CI; difficulty on planted bugs
- Date: 2026-12-09
- Status: Accepted. Extends ADR-009.
- Context: Spec 007 adds a C# sample. The loans sample's integrity tests prove the code compiles and its own tests pass, which keeps a sample honest after any edit; a C# sample needs the same, which means a .NET toolchain in CI. The loans bugs are all textbook ones, so the eval needs a way to report the quiet logic errors separately.
- Options considered: build and test the C# sample in CI, run that check only locally, or check it only statically; mark difficulty on each bug, keep it in a separate list, or not at all.
- Decision:
  - Samples may be in any language. Each sample's own build and tests run inside pytest, in a subprocess. CI installs what they need: the .NET 10 SDK through `actions/setup-dotnet`, SHA-pinned.
  - A toolchain check skips locally when the tool is missing, but fails when `CI` is set, so CI can't silently stop checking a sample.
  - Builds write outside the sample (`dotnet test --artifacts-path <tmp>`), and the test fails if `bin/` or `obj/` appears in the scanned repo.
  - The checks every sample shares run against each folder under `samples/` with a key, so a new sample gets them without new test code.
  - Sample files are UTF-8 without a BOM, enforced by test. The tools don't strip one, and changing that would change tool output and make every recording stale (backlog).
  - A planted bug may have `difficulty`, `textbook` or `subtle`, judged when the bug is written and before any run. A key marks every bug or none. The eval reports recall per difficulty; the matching rules (ADR-011) are unchanged.
- Consequences: CI takes about 30 seconds longer. NuGet packages for the sample are pinned exactly and listed with licences in the spec. The loans key gained `difficulty = "textbook"` on every bug (approved in spec 007, Q3), with no change to ranges or scores.

## ADR-013: Planted bugs are proven, and subtle ones must be implied by the repo
- Date: 2026-12-09
- Status: Accepted. Extends ADR-009 and ADR-012.
- Context: Building spec 007, two planted "bugs" turned out not to be bugs, and one bug's check passed for the wrong reason. Only a throwaway probe caught them. Spec 012 adds a sample whose rules are never written down, which raises a fairness question: a bug the repo gives no way to recognise measures guessing, not review.
- Options considered: trust review of the key; keep a probe outside the repo; commit proofs beside each sample; record intent in the key only, or require it in the repo.
- Decision:
  - Every C# sample has `samples/<name>/proofs/`, an xUnit project beside `repo/` (so never scanned) with one test per planted bug, named by its id, asserting the wrong behaviour. It passes while the bug exists and fails if the bug is fixed.
  - A bug no test can honestly observe (an undisposed `HttpClient`, `System.Random`'s predictability) has a skipped test whose reason starts `n/a:`. That keeps the declaration next to the proofs, with no change to the key schema.
  - pytest checks that every bug id has exactly one proof test, and runs the proofs (skip locally without dotnet, fail under `CI`).
  - In an implied-rules sample, every subtle bug must have evidence of intent inside the scanned repo (a name, a passing test, a sibling method), cited in its key description after `intent:`. No comment or README line may state a rule; a word search enforces it.
  - "Subtle" covers both written rules (invoicing) and implied ones (rooms); they're told apart by sample, not by a new `difficulty` value.
- Consequences: About 10 seconds more per test run locally for each proofs project. Planted bugs can't silently stop being bugs. Python samples don't have proofs yet; loans' bugs are textbook and checked by review.

## ADR-014: Checker feedback is an opt-in, single-round reply from the checker
- Date: 2026-12-09
- Status: Accepted.
- Context: The checker (ADR-005, ADR-008) silently drops findings whose quote isn't at the cited line. Some drops are real findings with a misquoted line or the wrong file (spec 006's B10). Telling the model could recover them, but it changes what the model sees, so it has to be measured against the baseline, not just switched on.
- Options considered: no feedback; feedback on every report until everything passes; one round; on by default or opt-in.
- Decision:
  - `--checker-feedback` (off by default). When on, `report_findings` runs the checker on the first report and, if anything would be dropped, replies with each drop's index, title, reason and the checker's detail (which says where else the quote appears), and invites one complete resubmission. The second report is accepted as final; there is no third round.
  - The checker still verifies the final report, so feedback can't let an unverified finding through.
  - With feedback off, tool definitions, output and the agent hash are byte-for-byte unchanged (pinned by a test), so every earlier recording stays valid.
  - Feedback runs have their own agent hash, `checker_feedback` in the recording meta, and an `-fb` file suffix; replay and `recordings_for` select by model, effort and feedback mode.
- Consequences: one extra turn at most per run. Making feedback the default would change the default agent hash and stale every baseline recording, so it needs its own spec and re-recording, decided from spec 008's numbers.

## ADR-015: Checker feedback is on by default
- Date: 2026-12-09
- Status: Accepted. Supersedes ADR-014's "off by default"; the rest of ADR-014 stands.
- Context: Spec 008 measured feedback on all three samples with both models (`docs/results/008-comparison.md`). It never lowered precision, cost at most one turn, took Haiku's misplaced-line drops to 0, and turned all 12 of Sonnet's into hits. ADR-014 expected that making it the default would mean re-recording, but 008 recorded all four configurations, and replay selects recordings by mode, so nothing needs re-recording.
- Options considered: keep it opt-in; make it the default with `--no-checker-feedback`; make it the default and remove the off mode.
- Decision:
  - `ScanSettings.checker_feedback` defaults to `True`. It's the only place the default lives: the CLI's `--checker-feedback/--no-checker-feedback` pair reads it.
  - The off mode stays, unchanged and still pinned to the pre-008 agent hash, so the baseline recordings stay valid and the comparison stays reproducible.
  - Internal functions (`AuditTools`, `agent_hash`, `recordings_for`) take the mode as a required keyword, so no caller inherits a mode silently.
  - Defaults on the data models (`RecordingMeta`, `ScanResult`, `EvalResult`) stay `False`, because they describe files written before 008.
  - Scan and eval output always name the mode, on or off.
- Consequences: a plain `auditor eval` replays the Haiku feedback recordings, so its numbers differ from older `eval.md` files. Every future baseline is a feedback run. A change to the feedback reply or the tool description makes the default recordings stale, as a prompt change always has.

## ADR-016: MIT licence, a public repo, and a test that keeps it public-ready
- Date: 2026-12-09
- Status: Accepted.
- Context: The repo becomes public as a portfolio piece (spec 011). Git history is permanent once public, and forks and caches keep it. gitleaks guards secrets on every commit, but nothing guarded personal data (email addresses, home-directory paths) or run output.
- Options considered:
  - licence: MIT, Apache-2.0, or none;
  - checking: a one-off audit, or a lasting test;
  - branch protection: none, force-push and deletion only, or required PRs and checks.
- Decision:
  - MIT, `Copyright (c) 2026 Ian Potts`, declared in `pyproject.toml` (PEP 639 `license` and `license-files`), so the built packages carry it.
  - `tests/test_public_ready.py` runs over every tracked file. It allows no email address except example domains and the project's GitHub noreply address, no home-directory path except placeholder names, no `runs/` or `.env` file, and nothing over 1 MiB. Its own planted values are built at run time, so it passes its own scan.
  - The process docs (CLAUDE.md, specs, reports, journal, handoff) stay public as they are. They're part of what the project shows, and the local paths in them name no user.
  - Visibility and repo settings change only on Ian's explicit go-ahead, each read back with `gh api`:
    - secret scanning and push protection;
    - Dependabot alerts;
    - `main` protected against force-push and deletion only. Handoff-only commits still go straight to `main`.
- Consequences: a hand-pasted email address or home path fails CI. The README is the public front page, and its results are copied from a dated comparison (`docs/results/008-comparison.md`), not live figures.

## ADR-017: Known extras in answer keys
- Date: 2026-12-10
- Status: Accepted. Extends ADR-009, ADR-011 and ADR-013.
- Context: ADR-011 counts every kept finding that matches no key entry against precision, "until an approved key change lists them". Specs 007, 012 and 008 kept finding real defects nobody planted, and one invoicing decoy (D03) turned out to sit on a real bug, so both models were marked wrong for being right. Fixing that risks the opposite: editing the key until a run looks good.
- Options considered: leave precision understated; add missed real defects as planted bugs (changes recall after the fact); a separate entry kind that counts neither way; fix the samples instead (re-records every recording of that sample).
- Decision:
  - A third key entry, `[[extra]]` (`E01`…): `file`, `lines`, `anchor`, `description`, `category`, `severity` and `found_in`. No `difficulty` and no `also`. The shared rules hold across all three kinds: unique ids, no overlaps in one file, first-line anchors, unreachable through the tools.
  - Scoring gains the outcome `extra`. It's in neither precision's numerator nor its denominator, and never counts towards recall. Near misses stay defined against planted bugs only. Every finding at an extra is `extra` (as every finding at a decoy is `decoy`), and "extras found" is reported per run and as k of N.
  - An extra is added only if it's a real defect, it isn't a planted bug's consequence, and it's **proven**: a C# test in `proofs/` named by its id, or for Python a `test_Enn_...` in `tests/test_extras_<sample>.py`. A race no test can make happen gets a skipped test with an `n/a:` reason, as planted bugs do.
  - A missing test isn't an extra: the samples' test gaps are deliberate (spec 015, Q2).
  - A decoy that turns out to be a real defect is retired to an extra; it isn't kept as an overlapping pair.
  - A test scores every committed recording with and without its key's extras and asserts the same recall and bugs hit.
- Consequences: Precision rises where the models found real problems; recall can't move. Dated results stay as they were (`docs/results/008-comparison.md`), and re-scored ones are new files. Adding an extra changes the pinned snapshot, so it shows up as a reviewed diff. `RunScore.extras_hit` and `SampleSummary.extra_hits` default to empty, so older `eval.json` files still load.

## ADR-018: Every read proves the open file is inside the root
- Date: 2026-12-10
- Status: Accepted. Extends ADR-004.
- Context: ADR-004 confines the tools by checking each path before reading it. The 002 report left two gaps that only matter when the repo was written by someone else, which spec 010's GitHub Action will do: a hard link inside the repo to a file outside it, and a folder swapped for a link between the check and the read. PLAN had assumed a network-less Docker sandbox would close them.
- Options considered: a Docker sandbox for whole scans; `O_NOFOLLOW` and link counts (Windows has no `O_NOFOLLOW`); check, open, then prove the open handle's identity in-process.
- Decision:
  - `RepoRoot.read_checked` is the only way the tools and the checker read a file:
    1. resolve and check the path;
    2. open it (non-blocking, so a named pipe can't hang);
    3. refuse anything that isn't a regular file, has more than one hard link, or reports file id 0;
    4. resolve and check the path again, and require its device and file id to match the open handle's;
    5. read from the handle only.
  - A file with more than one hard link is refused even if both names are inside the repo, because nothing can tell where the other name is.
  - A walk visits at most 20,000 files per call (`MAX_WALK_FILES`) and says when it stopped.
  - A test fails if `tools/files.py`, `checker.py` or `agent/tools.py` reads a file any other way.
  - No Docker for confinement. It stays in the backlog for running a target's tests.
- Consequences: Successful tool output is unchanged, so no recording goes stale. On Windows, an open file pins the folders above it, so the after-open swap can't happen there at all; those tests run in CI on Linux. A repo that legitimately uses hard links can't be read through those files.

## ADR-019: Findings reach pull requests through a label-gated Action, with model text escaped
- Date: 2026-12-10
- Status: Accepted. Amends ADR-010 for GitHub Actions only; extends ADR-004 and ADR-005.
- Context: Spec 010 posts findings as a PR comment. That's the first time model text reaches a public page, the first scan of code someone else wrote, and the first runs that can't use my Claude login.
- Options considered:
  - auth: an API-key secret, or a subscription OAuth token;
  - trigger: a label, every push, or manual dispatch;
  - where posting lives: inside the agent as a tool, in Auditor's Python, or in a workflow step;
  - shape: inline review comments, or one summary comment.
- Decision:
  - In Actions, the scan uses an `ANTHROPIC_API_KEY` secret (billed), as the README tells everyone else to. Locally, ADR-010 is unchanged.
  - It runs only when the `audit` label is added. Pull requests from forks are skipped, and `pull_request_target` is never used (a test enforces both).
  - Two checkouts: the scanner from the default branch, the PR head as the target. The PR's code is read, never run.
  - Posting is a workflow step with `gh`, after the scan. Auditor's Python and the agent stay offline. `auditor comment` is pure: `result.json` in, Markdown out.
  - Every model-written field is escaped as hostile:
    - HTML entities, and backslash-escaped Markdown punctuation;
    - paragraphs flattened, so no line can start a block;
    - a WORD JOINER after `@` and `#`, and inside `://` and `www`;
    - control and bidi characters removed;
    - caps on each field and on the whole comment;
    - evidence in a fence longer than any backtick run inside it.

    GitHub's own renderer was used once to confirm it (spec 010 report).
  - Values reach the action's scripts only through `env:`, never as `${{ }}` inside `run:` (a test enforces it). The API key is in the scan step's environment only.
  - One comment per PR, updated in place (`gh pr comment --edit-last --create-if-none`).
- Consequences: Auditing a PR costs real money, a little per run, and the label keeps every run deliberate. Because the workflow takes the action from the default branch, a change to it can only be tried live after it's merged. On `pull_request`, a branch in the same repo can still change the workflow file itself, so the README says to label only PRs from people trusted with the key.

## ADR-020: Extras may have `also`, and an `also` may name another file
- Date: 2026-12-14
- Status: Accepted. Supersedes ADR-017's "no `also`" on extras; extends ADR-009 and ADR-011.
- Context: Invoicing E02, the lost update, is written at `InvoiceRepository.cs` (the absolute write) but was also reported at the stale read in `PaymentService.cs:10`. That finding counted against precision as a near miss of B09. Extras had no `also`, and `also` was same-file only, because a `Location` had no file.
- Options considered: a `file` on `Location`, used only by `also`, with every lookup made per place; a separate cross-file field for extras only; leaving the near miss and recording the gap.
- Decision:
  - `Extra` gets `also`, through a base shared with `PlantedBug`. Decoys stay single-range.
  - Any `also` item may name a `file`, which follows the same repo-relative rule as an entry's. If it's left out, the item is in the entry's own file, so every earlier key reads the same.
  - `locations` returns `Place`s, with the file always filled in. Matching, near misses, the key's no-overlap rule and the sample integrity tests compare each place in its own file.
  - ADR-011's rules are unchanged: overlap, the largest-overlap win, the tie to the earlier range, and near misses against planted bugs only.
  - An `also` is placed so it can't tie with a neighbouring bug. E02's is line 10 alone, not 10–12, because 12–13 would tie with B09 at 13, and the tie-break would take the hit from B09.
- Consequences: One recorded finding moves, from a near miss to E02. Haiku invoicing without feedback goes from 0.83 to 0.87 mean precision (`docs/results/018-rescored.md`). Recall can't move, which `test_known_extras_never_change_recall` guards. Every place an `also` lists stops counting against precision, so each needs the same evidence as its entry, and `found_in` names the run where it came to light.

## ADR-021: The Action updates only a comment that carries Auditor's marker and author
- Date: 2026-12-14
- Status: Accepted. Amends ADR-019's "One comment per PR, updated in place (`gh pr comment --edit-last --create-if-none`)".
- Context: `--edit-last` edits the last comment written by the token's user. With `GITHUB_TOKEN`, that's `github-actions[bot]`, which every workflow in the repo comments as. So Auditor could overwrite another workflow's comment (spec 010 report, decision 3).
- Options considered: a `jq` filter in the action; a lookup in Python; matching on the marker only; asking the API who the token is (unverifiable without a live run); a marker per scanned folder.
- Decision:
  - Every comment starts with the line `<!-- auditor:pr-comment -->` (`comment.MARKER`). Model text can't put one anywhere it would count: it's entity-escaped outside code, and quoted code sits inside a fence. The lookup reads only the start of a body.
  - `comment.find_own_comment` picks the newest comment (by `created_at`, then id) whose author is the `comment-author` input (default `github-actions[bot]`) **and** whose body starts with the marker. Malformed items are skipped.
  - `auditor find-comment` runs it over the raw `gh api --paginate` output (arrays back to back).
  - The action updates the comment it found with `gh api --method PATCH --input comment.json`, a body written by `auditor comment --json-out`. That avoids `gh api -F` and its placeholder and type magic. If nothing was found, it creates a comment with `gh pr comment --body-file`.
  - One fixed marker, so one Auditor comment per PR. A per-folder marker is in the backlog.
- Consequences: Comments written before this change carry no marker, so a later run adds a new comment instead of editing them. The logic is unit-tested in Python. Only the few shell lines that call it are untested live: the workflow still hasn't run end to end, because there's no API key.

## ADR-022: One Auditor comment, scratch folder and artefact per scanned folder
- Date: 2026-12-14
- Status: Accepted. Amends ADR-021's "One fixed marker, so one Auditor comment per PR".
- Context: A repo that runs the Action on two folders of one PR hit three problems, not one (spec 020):
  - both scans wrote the same marker, so the second overwrote the first's comment;
  - both used one scratch folder, and the scan step takes the first `result.json` it finds, so the second could post the first folder's findings;
  - both uploaded an artefact called `auditor-report`, which `upload-artifact` refuses the second time in one run.
- Options considered: the path itself in the marker, percent-encoded (readable, but not a valid artefact name, so the Action would need a second scheme); a hash only (safe, unreadable); a key set by hand for each folder (easy to forget, and two steps that forget collide again); a slug plus a short hash, built in Python.
- Decision:
  - `comment.folder_key` names a folder: a slug of the normalised path (up to 40 characters of `[A-Za-z0-9]`, every other run as one `-`, no `-` at either end) and the first 8 hex digits of its SHA-256. It's `""` for the whole repo. A key holds only `[A-Za-z0-9-]`, never `--`, and at most 49 characters, so it's safe in an HTML comment, a file name and an artefact name. A seeded test checks that over 500 hostile paths.
  - A folder's comment starts with `<!-- auditor:pr-comment folder=<key> -->`. The whole repo keeps ADR-021's marker, so whole-repo comments from 019 are still found.
  - `find_own_comment` compares the whole first line with the marker, not its start, so no folder's comment can match another's.
  - The heading names the folder, in a code span, so two comments can be told apart.
  - The Action's first step runs `auditor folder-key`. Every `OUT` is `$RUNNER_TEMP/auditor/<key>` (`repo` for the whole repo), and the artefact is `auditor-report-<key>` (`auditor-report` for the whole repo).
- Consequences: Two `uses:` steps in one job, or a matrix, can scan two folders of one PR, each with its own comment and artefact. A folder comment written under 019 carries the bare marker, which now means the whole repo, so the next scan of that folder adds a new comment. Two scans of the same folder still share one comment. The workflow still hasn't run end to end.

## ADR-023: Scan output lives in a self-ignoring `.auditor/` folder in the scanned repo, hidden from the tools
- Date: 2026-12-15
- Status: Accepted
- Context: Once `auditor` is an installed command (spec 021), `scan`'s old default, `runs/` under the current folder, puts run folders inside the repo being scanned. Git would then list them, and the next scan's tools would show the agent the previous run's `report.md`, `result.json` and `messages.jsonl`. The checker would even keep a finding quoting them (a test showed it before the fix). Scans would stop being independent.
- Options considered: `<repo>/.auditor/runs/`, self-ignored and hidden from the tools; a per-user folder (`%LOCALAPPDATA%\auditor\runs\<repo>`), which never touches the repo but is harder to find and wants `platformdirs`; keeping `./runs` and only warning.
- Decision:
  - `scan --out` defaults to `<root>/.auditor/runs`. `.auditor/` is created with a `.gitignore` holding `*` (as `.pytest_cache` does), and an existing one is never overwritten.
  - `.auditor` is in `IGNORED_DIRS`, so `list_files`, `grep`, `read_file` and the checker never see it, at any depth and in any letter case.
  - A link (symlink or junction) at `.auditor`, `.auditor/runs` or `.auditor/.gitignore` is refused before the run, as is a file where a folder should be, so a scanned repo can't redirect Auditor's writes. The `.gitignore` is created exclusively, so it's never written through a link.
  - `eval` keeps `runs/`, and the Action passes `--out`, so neither changes.
- Consequences: Results sit beside the code and survive between sessions, with no change to the repo's own `.gitignore`. A scan of a sample from the clone now writes into that sample's `.auditor/` unless given `--out runs`. No sample contains `.auditor`, so no tool output changed and no recording went stale. A repo that already uses `.auditor/` for something else would have Auditor's runs added to it, and might see them in git.

## ADR-024: The HTML report is self-contained, built with the standard library, and locked down by a hashed CSP
- Date: 2026-12-15
- Status: Accepted
- Context: Spec 022 adds `report.html` to every run. The page shows model text and the scanned repo's code, both untrusted (ADR-019), in a browser, where a missed escape could run script.
- Options considered: Jinja2 with autoescaping (readable templates, a new dependency, and autoescape doesn't cover every context, URLs for one); the standard library, with `html.escape` at every insertion; for the backstop, no CSP, a CSP allowing `'unsafe-inline'` (which would let injected inline script run), or a CSP allowing only the page's own script and style by hash.
- Decision:
  - The page is built by small functions in `html_report.py`, escaping every value with `html.escape(..., quote=True)`. No template engine.
  - It loads nothing: no external files, fonts or images. The CSP is `default-src 'none'`, plus the SHA-256 of the one fixed `<style>` and `<script>`, plus `base-uri 'none'; form-action 'none'`.
  - The script never uses `innerHTML`, and there are no event-handler attributes. The only links are `#` anchors and `vscode://file/` links built from the root and the checker's verified path.
  - Tests parse the page with `html.parser`, using a hostile finding and a hostile file, and check its structure (one script, no event handlers, no `src`, only allowed `href`s) rather than searching the text.
- Consequences: Any change to the style or script changes its hash, and the policy follows automatically, because it's computed from the constants (a test checks the hashes match). The page can be opened from disk or emailed. It holds the scanned folder's absolute path in its links. Pages from older runs aren't rebuilt.

## ADR-025: Findings are also written as SARIF 2.1.0: kept findings only, repo-relative paths, our own rule texts
- Date: 2026-12-16
- Status: Accepted
- Context: Spec 024 adds `report.sarif` to every run, so standard tools (VS Code's SARIF Viewer now, GitHub code scanning later) can read Auditor's findings. A SARIF file is made to be shared and uploaded, so what it holds matters more than for a page on my own disk.
- Options considered: for paths, an `originalUriBaseIds` entry with the absolute root (viewers find files without the repo open) or none; for dropped findings, results with `suppressions`, notifications, or only a count; for rules, one per category or none; for checking, structural tests only, `jsonschema` plus a vendored schema, or structural tests plus Microsoft's Sarif.Multitool by hand.
- Decision:
  - Only findings the checker kept become results (ADR-005). The dropped count goes in the invocation's properties.
  - Paths are repo-relative with `uriBaseId: "SRCROOT"`, and `SRCROOT` is never given a value: the file holds no absolute path.
  - One rule per category, with descriptions we wrote. Model text and evidence go through `clean_text` (no control or format characters).
  - The file is built from plain dicts in `sarif.py`, pinned by a snapshot, and was checked once by hand with Sarif.Multitool (MIT), which isn't a project dependency and isn't in CI.
- Consequences: A viewer needs the repo open as the workspace to jump to files. Uploading to GitHub code scanning, the Action's artefact, `contextRegion` and rule help links are later steps. A change to the format is caught by the snapshot, not by a schema check in CI.

## ADR-026: The Action can upload findings to GitHub code scanning, opt-in, from repo-root paths
- Date: 2026-12-17
- Status: Accepted
- Context: Spec 027. Code scanning shows SARIF results as alerts on a pull request's lines and closes them when a later scan stops finding them. It reads paths from the repository root, while `report.sarif` (ADR-025) keeps them relative to the scanned folder for the VS Code viewer. An upload needs `security-events: write`, which other users of the Action may not grant.
- Options considered: on by default or opt-in; prefixing paths in `scan` (a flag), in the Action's shell, or in a separate command; uploading against the merge ref (the default) or the head we scanned; GitHub's `security-severity` on security findings or `level` only.
- Decision:
  - Opt-in: a `code-scanning` input, `"false"` by default. This repo's `audit-pr` workflow turns it on and grants `security-events: write`. Fork pull requests are still never audited.
  - A separate, model-free command, `auditor sarif`, writes the upload copy from `result.json` with `--path-prefix` (refused if absolute, a drive or `..`). `report.sarif` is unchanged in its paths.
  - `github/codeql-action/upload-sarif` (MIT), pinned by SHA, with category `auditor/<folder key>` (ADR-022) and `checkout_path` at the target. No `ref` or `sha`: results go to the pull request's merge ref, as GitHub's own pull-request alerts do.
  - Rules carry `help.text` and `help.markdown` (our text). `security` results carry `security-severity` 8.0, 5.5 or 2.0, our own mapping into GitHub's bands, not a CVSS score; the `security` rule is tagged `security`.
- Consequences: Alerts live on pull requests. The Security tab's main list follows the default branch, which the workflow never scans; that would need a scan on push or on a schedule, billed per run. Alerts on a public repo are public, like the comment. The upload can only be tried live after merge, since the workflow takes the Action from the default branch.

## ADR-027: Haiku at high effort is the default
- Date: 2026-12-18
- Status: Accepted
- Context: Specs 028–031 measured effort on the C# samples, with feedback, 3 runs a cell.
  - On invoicing, whose rules are written down, `high` took Sonnet from 0.77 to 1.00 recall, but Haiku only from 0.93 to 0.97 (within noise).
  - On rooms, whose rules are only implied, `high` took Haiku from 0.67 to 0.83 and Sonnet from 0.87 to 0.97.
  - After 031's triage, every precision point that `high` cost on rooms was a true test gap or a correct finding.
  - On loans (textbook bugs), Haiku went from 0.87 to 0.90 (032).
  - Haiku at `high` cost about 1.1–1.5× its `medium` cost, under a cent more a scan, and stayed about 9–14× cheaper per bug found than Sonnet at `high`.
- Options considered: keep Haiku at `medium`; Haiku at `high`; Sonnet at `high` (the best recall on both samples, at about 9–14× the cost per bug found).
- Decision:
  - `ScanSettings.effort` defaults to `"high"`, so `scan`, `eval` and the Action (which passes no effort) use it. The model stays Haiku, and checker feedback stays on.
  - Every sample has Haiku `high` recordings with feedback, so a plain `auditor eval` replays all three.
  - Recordings without feedback stay at `medium` only, so replaying that mode needs `--effort medium`.
- Consequences:
  - Default scans and pull-request audits cost about 1.1–1.5× as much (about $0.007–0.019 a scan on samples of this size) and report more findings, mostly true test gaps.
  - Anyone wanting the old behaviour passes `--effort medium`.
  - Results quoted before 032 were at `medium` unless they say otherwise.
