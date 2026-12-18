# Auditor: plan

## 1. Why
I'm an engineering manager and .NET developer learning Python for AI development. The best way to learn is to ship something real and measurable, so this project is both a learning vehicle and a portfolio piece (public repo, case study and posts on ianpotts.dev).

It's the open-source version of something I already do: using Claude to find and fix long-standing issues in a codebase. The interesting part isn't "an LLM reads code". It's making that trustworthy: every finding grounded in the code and checked by plain code, and the whole thing measured against a known answer key.

## 2. What it does
- `auditor scan <path>`: an agent explores the repository with read-only tools and returns findings. Each finding has a file, line, category, severity, an evidence quote and a suggested fix. A deterministic checker verifies the quote is at the cited line and drops findings that fail. Output: a Markdown report and JSON, plus tokens used and cost.
- `auditor eval`: runs the agent against sample repos with planted bugs and an answer key, and scores precision, recall, invented findings dropped, cost and time. In CI it replays recorded model responses, so it is free and deterministic.
- Later: a GitHub Action that posts findings as a comment on a pull request.

### Finding categories (first cut, settled in spec 003)
bug · security weakness · error handling · resource leak · dead code · test gap

## 3. Stack
| Area | Choice |
|---|---|
| Language | Python 3.13 |
| Environments and packaging | uv |
| Lint and format | ruff |
| Type checking | pyright (strict) |
| Tests | pytest |
| Data models | pydantic v2 |
| CLI | typer |
| Model access | Claude Agent SDK (`claude-agent-sdk`), on my Claude Code login (ADR-010) |
| CI | GitHub Actions |
| Secret scanning | gitleaks pre-commit hook |

Every package beyond these is approved per spec, with its licence.

## 4. Models and cost
- **No API key and no spend beyond my Claude Pro subscription** (ADR-010, superseding ADR-002). The agent runs on the Claude Agent SDK, which uses my logged-in Claude Code, so a run uses part of my Pro allowance rather than money. `auditor scan` refuses to run if an API key is set, unless told to.
- Default model Haiku 5.5 (`claude-haiku-5-5`), the lightest on usage limits; compare against Sonnet 5.5 in the evals (008).
- Each run reports tokens and the SDK's **estimated** cost, which is a usage measure, not a charge. `--max-budget` caps that estimate.
- **Exception, PR comments (010, ADR-019):** in GitHub Actions the scan runs on an `ANTHROPIC_API_KEY` secret and is billed, only when the `audit` label is added, capped by `max-budget`.
- Every live run needs my approval, with roughly how much it uses (CLAUDE.md). Eval specs say how many runs they make and spread them across usage windows. CI never runs a model.
- Others who want to run it use an API key, per Anthropic's terms; the README doesn't present subscription login as the way to run it.

## 5. Specs
| Spec | Title | Done when |
|---|---|---|
| 001 | Project skeleton (pilot) | uv project, ruff, pyright strict, pytest, gitleaks hook and GitHub Actions CI all green on an `auditor --version` command |
| 002 | Repo tools | `list_files`, `read_file`, `grep`, confined to the repo root, with path-traversal tests |
| 003 | Findings schema and checker | pydantic schema plus `verify`, which drops findings whose quote isn't at the cited line; fully unit-tested, no AI |
| 004 | First planted-bug repo and answer key | a small Python sample repo with 8–10 planted bugs and a YAML key |
| 005 | Agent on the Claude Agent SDK | the agent with our four sandboxed tools, isolated options, turn and usage caps; `auditor scan` makes the first live run (with approval) |
| 006 | Eval runner | `auditor eval`: precision, recall, invented findings dropped, cost; recorded responses replayed in CI |
| 007 | C# sample repo | a second planted-bug repo in .NET |
| 008 | Model and prompt comparison | Haiku vs Sonnet, with and without checker feedback; results table in the report |
| 009 | (retired) | was "rebuild on the Agent SDK and compare"; 005 now uses the SDK, and the hand-written loop is in "Later / maybe" (ADR-010) |
| 012 | Implied-rules sample (rooms, C#) | a third sample whose rules are only implied by the code, with proofs that every planted bug is real; built before 008 (decided 2026-12-09) |
| 013 | Checker feedback on by default | `--checker-feedback` is the default, `--no-checker-feedback` turns it off; no re-recording (from the 008 report, decision 2; before 011, decided 2026-12-09) |
| 011 | Make public | the repo is public-ready (MIT licence, front-page README, full-history secret and personal-data audit, a public-readiness test, CLI defaults from `ScanSettings`); visibility and repo settings changed only on my explicit go-ahead (split from the write-up 2026-12-09; local paths left as they are, Q2) **Built; public 2026-12-09.** |
| 014 | Write up | a case study plus a short series of posts (3–4 of the journal's blog angles), drafted in the portfolio repo on its own branch and PR (split from 011, 2026-12-09) **Built 2026-12-09:** `work/auditor.html` and four drafts in `_drafts/`; publishing is Ian's call. |
| 015 | Known extras in answer keys | `[[extra]]` entries for real, proven, unplanted defects, counted neither for nor against precision; all 67 false positives triaged; D03 retired; recall pinned unchanged (from the 007, 012 and 008 reports) **Built 2026-12-10:** 7 extras, re-scored in `docs/results/015-rescored.md`. |
| 016 | Harden the tools for untrusted repos | every read proves the open file is the path's file inside the root; hard-linked files refused; walks capped at 20,000 files; no recording goes stale (from the 002 report, decision 2) **Built 2026-12-10.** |
| 010 | PR-comment GitHub Action | findings posted as a comment on a test PR in my own repo **Built 2026-12-10:** `auditor comment`, `action.yml`, the label-gated `audit-pr` workflow, escaping checked with GitHub's renderer; demo by hand on PR #16 (2026-12-14, no API key), so the workflow itself is untested live. |
| 017 | Strip a leading UTF-8 BOM; relative recording paths | one decoder for file text that drops a leading BOM, and `EvalRun.recording` never absolute; no recording goes stale (from the 007 and 013 backlog items) **Built 2026-12-14.** |
| 018 | `also` on known extras | extras take `also`, and any `also` may name another file; invoicing E02's near miss of B09 becomes an extra (from the spec 015 report) **Built 2026-12-14:** one recording re-scored, `docs/results/018-rescored.md`. |
| 019 | Marker-based PR-comment lookup | the Action updates only a comment by its author that starts with Auditor's marker, found in Python (from the spec 010 report, decision 3) **Built 2026-12-14;** hand demo on PR #16: created once, then updated in place, with no model run. |
| 020 | One Auditor comment per scanned folder | a marker, a scratch folder and an artefact per scanned folder, keyed by a slug plus a short hash; the whole repo unchanged (from spec 019, Q3) **Built 2026-12-14;** no hand demo (Q4). |
| 021 | A command line for daily use | installed with `uv tool install`, scans the current folder by default, writes to a self-ignoring `.auditor/runs/` the tools never see, lists the findings in the terminal with model text made safe, `--open` (from my question "is it hard to use?", 2026-12-15) **Built 2026-12-15.** |
| 022 | An HTML report for each scan | `report.html` beside `report.md`: cards by severity with filters, the code around each finding, VS Code links, the dropped findings; self-contained, escaped, and locked down by a hashed CSP; `--open` opens it (backlog, from 021) **Built 2026-12-15.** |
| 023 | Report polish | the terminal's `report:` line names `report.html`; `scan --no-links`; the Action uploads `report.html` and passes `--no-links`; `report.md` loses control, bidi and format characters, and its fences can't be broken (from the 021 build and the 022 report) **Built 2026-12-16.** |
| 024 | SARIF output | `report.sarif` for every scan: SARIF 2.1.0, one rule per category, kept findings only, repo-relative paths, the run's facts in the invocation; checked once by hand with Sarif.Multitool (backlog, from 2026-12-15) **Built 2026-12-16.** |
| 025 | `auditor runs` and `auditor show` | list a repo's past scans newest first, and print one again exactly as `scan` did (latest by default, `--open`, `--json`); read-only, with every planted `result.json` validated, size-capped and printed safely (backlog, from 021) **Built 2026-12-16.** |
| 026 | Tidy-ups | a test banner on the `report.html` snapshot; a `contextRegion` per SARIF result and a `helpUri` per rule, to a new README section per category (backlog, from the 022 demo and the 024 build) **Built 2026-12-17.** |
| 027 | Upload findings to GitHub code scanning | `auditor sarif` (paths from the repo root), rule `help`, `security-severity` for security findings; the Action's opt-in `code-scanning` input uploads with `upload-sarif`, one category per folder; `report.sarif` in the artefact (backlog, from spec 024) **Built 2026-12-17.** |
| 028 | A Sonnet effort sweep on invoicing | 3 live Sonnet runs at `high` effort with feedback, recorded; the comparison label shows the effort; `docs/results/028-sonnet-effort.md` (backlog, from the 008 report) **Built 2026-12-17:** recall 1.00 in every run (0.77 at `medium`), $0.63 est. |
| 029 | Haiku at high effort on invoicing | 3 live Haiku runs at `high` effort with feedback, recorded; `docs/results/029-haiku-effort.md` compares Haiku `medium`, Haiku `high` and Sonnet `high` (backlog, from 028) **Built 2026-12-18:** recall 0.97 (0.93 at `medium`), $0.044 est.; still about 14× cheaper per bug found than Sonnet `high` |
| 030 | Both models at high effort on rooms | 3 live Haiku and 3 live Sonnet runs at `high` with feedback, recorded; `docs/results/030-rooms-effort.md` compares all four cells (backlog, from 028 and 029) **Built 2026-12-18:** Haiku 0.67 → 0.83, Sonnet 0.87 → 0.97 (B10 found for the first time); precision fell (0.61, 0.73), mostly test gaps and untriaged real defects; $0.64 est. |
| 031 | Triage 030's unlisted rooms findings | E05–E07 added to rooms' key with C# proofs; every recording re-scored (free); `docs/results/031-rooms-rescored.md` (from the 030 report) **Built 2026-12-18:** 5 recordings' precision up, recall unchanged; rooms at `high`: Haiku 0.70, Sonnet 0.76 precision; every remaining `high` false positive is a true test gap or a correct finding on a decoy's lines |
| 032 | High effort by default | `ScanSettings.effort` is `high` for `scan`, `eval` and the Action (ADR-027); 3 live Haiku `high` runs of loans so a plain `eval` replays every sample (from the 031 report) **Built 2026-12-18:** loans 0.90 recall at `high` (0.87 at `medium`), $0.02 est.; no-feedback replays need `--effort medium` |

## 6. Safety
- Tools are read-only, confined to the target root, and have no network access. When tests are run by the agent (later), it's in Docker with networking off.
- Only my own repos or the planted-bug samples are audited. Nothing from my employer's code goes anywhere near this repo or its recordings.

## 7. First session
Setup only: the repo, the living docs and spec 001 as the pilot. No code until 001 is approved.

## 8. Later / maybe
- Let the agent run the target's tests in a network-less Docker sandbox to confirm a suspected bug.
- **Harden the tools for untrusted repos (before 010).** A hard link inside a repo can point at a file outside it, and a path can be swapped for a symlink between `resolve` and the read. Neither matters for our own sample repos. Likely fix: run scans of untrusted repos in the network-less Docker sandbox. (From the 002 report, decision 2.) **Done in 016** (ADR-018), in-process: checked reads by file identity, hard links refused, walks capped. No Docker needed.
- Suggested fixes as a patch, verified by the tests passing.
- **A hand-written Messages API tool-use loop**, compared with the Agent SDK version: ADR-003's "learn how agents work" goal, if API access ever makes sense. (From spec 005 and ADR-010; was spec 009.)
- More languages for sample repos (TypeScript).
- **Evaluate Claude Code's `--restricted` mode for scans.** Claude Code's built-in skills and plugins are still listed in a scan's init metadata (not callable, since there's no Skill tool). Restricted mode may drop them, and confines file tools further. (From the spec 005 report, R1.)
- Subtler, domain-specific planted bugs (logic that's only wrong once you've read the surrounding code) for the C# sample in 007. The loans sample's bugs are textbook ones, so it measures the easy end. (From spec 004, Risk 5.) **Done in 007:** five `subtle` bugs in the invoicing sample.
- **Strip a leading UTF-8 BOM in `load_text_lines`** before scanning real .NET code, where BOMs are common. Today a quote of line 1 of such a file wouldn't match. It changes tool output, so it makes every recording stale (a re-record). (From spec 007, Q5.) **Done in 017.** Both claims were wrong: the checker already kept a quote of line 1 (a quote's first line need only be the end of a code line), and no sample has a BOM, so no recording went stale. What was real: `read_file` and `grep` showed the model an invisible `\ufeff` on line 1.
- **Cache NuGet packages in CI** (`setup-dotnet`'s `cache` input, which needs lock files) if the C# sample's restore ever gets slow. It adds about 20 seconds today. (From spec 007, risk 6.)
- **"Known extras" in answer keys:** real problems found after a key was written (in 007: an uncaught `OverflowException`, a lost update on concurrent payments; in 012: the attachment size limit skipped for non-seekable streams, `BookSeries` not being atomic, room search missing bookings that cross midnight; in 008: invoicing's decoy D03, whose `catch (FormatException)` misses an `OverflowException`, so both models' correct reports there count as decoy hits). They'd count neither for nor against precision, so it isn't understated, without editing the key to fit a run. (From the spec 007 report, decision 4; the spec 012 report, decision 3; and the spec 008 report, decision 4.) **Done in 015** (ADR-017): 7 extras.
- **A sample whose rules are implied, not written down:** the invoicing sample's README states every rule its subtle bugs break, and Haiku found them in 14 of 15 chances. Legacy code rarely documents its rules; a sample where they're only implied by names, tests and call sites would measure that. (From the spec 007 report, decision 5.) **Done in 012:** `samples/rooms`.
- **Checker feedback on by default** (`--no-checker-feedback` to turn it off). **Approved 2026-12-09**; now spec 013. No re-recording needed: all four configurations are recorded. (From the spec 008 report, decision 2.) **Done in 013** (ADR-015).
- **CLI option defaults duplicate `ScanSettings`.** `--model haiku`, `--effort medium`, `--max-turns 40` and `--max-budget 0.50` are literals in `cli.py` and in `ScanSettings`; 013 made feedback read its default from `ScanSettings`, after a deliberate break showed the CLI's own literal hid a flipped default. The others could follow. (From the spec 013 report.) **Approved 2026-12-09:** in spec 011's tidy-up. **Done in 011.**
- **`EvalRun.recording` is absolute when `--recordings-dir` is.** It's documented as repo-relative, and an absolute `--recordings-dir` puts a local path in `eval.json` (under gitignored `runs/`, so nothing is committed). (From the spec 013 build.) **Done in 017:** relative to the working directory, or `<sample>/<file>`.
- **A Sonnet effort sweep** (`high`, its default) on invoicing, to see whether its misses on written rules (banker's rounding, the test that can't fail) are effort or model. (From the spec 008 report, risks.) **Done in 028:** effort. At `high`, B07 and B10 went from 0 of 3 to 3 of 3, and recall from 0.77 to 1.00.
- A "re-anchor" helper that finds each answer-key anchor and proposes updated line ranges after a sample is edited. (From the spec 004 report.)
- **`also` locations on known extras.** Invoicing E02, the lost update, was also reported once at `PaymentService.cs:10-12`, where the stale read happens. Extras have no `also` (spec 015), and that range borders B09, so the finding stays a near miss of B09. (From the spec 015 report.) **Done in 018** (ADR-020): extras have `also`, an `also` may name another file, and E02's is `PaymentService.cs:10`.
- **`Waitlist.Join` never checks the room's capacity,** and `PromoteInto` books the entry without checking either, so a 30-person request can be promoted into an 8-seat room. Spotted while triaging rooms in spec 015; no run reported it, so it isn't an extra. (From the spec 015 report.) **Reported in 030** by Sonnet at `high` in 2 of 3 runs (`Waitlist.cs:32-34`), so it's now a candidate extra (next item).
- **Triage 030's unlisted rooms findings into known extras** (as 015 did): the `Waitlist` promotion hole above; `ReminderJob` aborting every later reminder when one notification fails; `BookingService.Book` ignoring closures; `Waitlist.Join` validating nothing; and `Closures.Covering` being dead code, which the scorer counts as a hit on decoy D01 because decoys match by location only. It's a key change, so it needs approval; re-scoring is free. (From the spec 030 report.) **Done in 031:** E05 (promotion, `also` at `Join`), E06 (reminders) and E07 (closures) added with proofs; `Covering` left as it is (Q1). Rooms precision at `high`: Haiku 0.61 → 0.70, Sonnet 0.73 → 0.76.
- **Category-aware decoy matching.** Decoys match by location only, so a correct finding of a different kind inside a decoy's lines counts as a decoy hit: Haiku's "`Closures.Covering` is never called" (true) scored twice as a hit on D01, whose point is the closed interval at line 8. Matching could require the finding's category to fit the decoy's trap (decoys would gain a `category`). It's a scorer change with an ADR, and it touches every sample's scores. (From spec 031, Q1.)
- **An `also` at `Waitlist.cs:39` for E05?** A Sonnet `medium` run without feedback (008) reported the promotion hole at `WaitingFor` ("promotion ignores the entry's attendees and conflicts"), outside E05's lines, so it's still unlisted. (From the spec 031 build.)
- **Escape model text in 010's PR comment.** Code in a scanned repo can steer what the model writes in a finding's title, explanation and fix (prompt injection). The tools and checker stop it reading outside the repo or inventing evidence, but a public PR comment should still escape Markdown, strip mentions and links from model text, and show evidence only as code blocks. (From spec 016, out of scope there.) **Done in 010** (ADR-019).
- **Marker-based PR-comment lookup.** `gh pr comment --edit-last` edits the last comment by `github-actions[bot]`, so in a repo where another workflow also comments as the bot, Auditor could overwrite that comment. A hidden marker in Auditor's comment, found through the API, would update only its own. (From the spec 010 report, decision 3; approved 2026-12-14.) **Done in 019** (ADR-021): a marker and the author, matched in Python (`auditor find-comment`), and an update by id.
- **One Auditor comment per scanned folder.** The marker is fixed, so a repo running the Action on two folders of one PR would have them update the same comment. A marker carrying the path would need its own escaping (`--`, `>`). (From spec 019, Q3.) **Done in 020** (ADR-022): a key per folder (a slug plus a short hash) names the marker, the scratch folder and the artefact. The build found that two folders also shared one scratch folder (so the second scan could post the first's result) and one artefact name.

- **An HTML report per run** (`report.html` beside `report.md`): findings by severity with filters, the quoted code in context, links that open the file at the line in VS Code, and the dropped findings with their reasons. (From my question "is it hard to use?", 2026-12-15; the next step after 021.) **Done in 022** (ADR-024).
- **SARIF output**, so findings show in VS Code's SARIF viewer and in GitHub code scanning, and a natural home for OWASP and CWE tags on security findings. (From the same conversation, 2026-12-15.) **Done in 024** (ADR-025).
- **Upload `report.sarif` to GitHub code scanning** from the Action (`github/codeql-action/upload-sarif`), and add it to the artefact. It needs `security-events: write` in the workflow and code scanning switched on for the repo, so it's a repo-settings decision first. GitHub may also want `partialFingerprints` and per-rule `help`. (Out of scope in spec 024.) **Done in 027** (ADR-026): opt-in, `auditor sarif` for repo-root paths, rule `help`, `security-severity`; `upload-sarif` computes the fingerprints.
- **Richer SARIF:** a `contextRegion` per result (the code around the quote, as `report.html` shows) and a `helpUri` per rule (a README section per category). Both were advisory notes from Sarif.Multitool (SARIF2011, SARIF2012). (From the spec 024 build.) **Done in 026.** SARIF2012 also asks for a Pascal-case rule `name` (`SecurityWeakness`), which 024 left out; that note remains.
- **OWASP Top 10 and CWE tags on security findings.** It changes the findings schema and makes every recording stale. Only worth it if security auditing becomes the focus. (From my question about OWASP, 2026-12-15.)
- **A per-repo config file** for scan defaults (model, caps), if I find myself typing the same options. (Out of scope in spec 021.)
- **`auditor runs` / `auditor show`** to list past runs of a repo and re-print one's findings. (Out of scope in spec 021.) **Done in 025.** Rebuilding reports for older runs stays below (025, Q1: both commands are read-only).
- **A friendlier API-key rule for other users.** `scan` refuses to run with `ANTHROPIC_API_KEY` set unless given `--allow-api-key`, which protects me but trips up anyone using a key, as the README tells them to. (Spec 021, Q3: kept as it is while I'm the audience.)
- **`report.md` holds model text unescaped.** The terminal output is made safe (021), but the Markdown file isn't, so printing it with `cat` in a terminal could pass control codes through. (From the spec 021 build.) **Done in 023:** control, bidi and format characters removed, fences and code spans unbreakable; Markdown itself isn't escaped (Q1).
- **Add `report.html` to the Action's artefact.** One line in `action.yml`'s upload list. (Out of scope in spec 022.) **Done in 023,** with `--no-links` in the Action.
- **Rebuild `report.html` for an older run** from its `result.json` and the repo. (Out of scope in spec 022.)
- **An HTML version of `eval.md`.** (Out of scope in spec 022.)
- **`--no-links`** for a `report.html` that's going to be shared, since its VS Code links hold the absolute path. (Spec 022, Q2.) **Done in 023.**
- **A banner on the `report.html` snapshot** ("test page: links are placeholders"), or a note in its title. The pinned page looks like a real report, and I opened it by mistake for the first VS Code click: its `<root>` links gave "Path does not exist". It changes the snapshot, and only the snapshot. (From the 022 hand demo, 2026-12-16.) **Done in 026:** a banner and a `TEST SNAPSHOT: ` title, both added by the snapshot test.
- **A Pascal-case `name` per SARIF rule** (`Bug`, `SecurityWeakness`, `ErrorHandling`, ...), which would clear Sarif.Multitool's last SARIF2012 note. Rule names show in some viewers. "Bug" vs `bug` failed SARIF1001 in 024, so `bug` would need a name like `LogicBug`. Advisory only. (From the spec 026 build.)
- **Scan the default branch for code scanning** (on push to `main`, or on a schedule), so the Security tab's main alert list fills. 027 uploads only from pull requests, whose alerts stay on the pull request. Each run is billed. (From spec 027, risks.)
- **Haiku at `high` effort**, on invoicing and rooms. 028 showed effort, not the model, explained Sonnet's written-rule misses; 008's "Haiku won two samples of three" was at equal `medium` effort, so Haiku may gain too. Live, costed first (Haiku cost about a tenth of Sonnet at `medium` in 008). (From spec 028.) **Invoicing done in 029:** a small gain within noise (0.93 to 0.97; B10 1 to 2 of 3) for about 18% more cost. **Rooms done in 030:** 0.67 to 0.83, with B04 and B07 from 1 to 3 of 3, for 1.5× the cost; precision fell to 0.61 (see the triage item below). **Loans done in 032:** 0.87 to 0.90, within noise. `high` became the default (ADR-027).
- **An `also` for loans B01 at `lending.py:90`?** B01 is the fine's off-by-one at line 81. A Haiku `high` run in 032 reported the same inconsistency from the other side, at `overdue_loans` ("overdue listing and fine calculation disagree on the first late day"), so it scored as unlisted. No Haiku run, at either effort, has found B01 at line 81. An `also` would change recall, so it needs its own approval. (From the spec 032 build.)
- **Sonnet at `high` on rooms and loans**, to see whether the effort gain holds where the rules are only implied, and on textbook bugs. Live, costed first (about $0.60-0.70 a sample for 3 runs, from 028). (From spec 028.) **Rooms done in 030:** 0.87 to 0.97, with B10 found in 2 of 3 runs, for 1.75× the cost. Loans is still open (both models, about $0.40).
