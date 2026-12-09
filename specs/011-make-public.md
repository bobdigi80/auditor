# 011: Make public
Status: Built (2026-12-09; the visibility flip and settings wait for Ian's "go" after merge). Approved 2026-12-09. Q1–Q5: recommendations accepted (Ian Potts as licence holder; local paths left; public-ready test added; Ian says "go" and I run the settings; branch protection blocks force-push and deletion only).

## Goal
Make the repo ready to be public, then make it public on Ian's explicit go-ahead: an MIT licence, a README that works as a front page for someone arriving from ianpotts.dev, a recorded full-history check for secrets and personal data, a test that keeps it public-ready, and the GitHub settings a public repo should have. The write-up is spec 014.

## Scope
- **`LICENSE`** (MIT) and the licence in `pyproject.toml`'s metadata, with project URLs.
- **The README rewritten as a front page.** It's written for someone who's never seen the project, without losing any run steps. It covers:
  - what the project is, and why the checker matters;
  - how it works;
  - the headline results from 008;
  - how to run it with an API key;
  - the samples;
  - how it's built, linking the specs, reports, ADRs and journal;
  - the licence.
- **CLI defaults read from `ScanSettings`** (the decision on the 013 report): `--model`, `--effort`, `--max-turns` and `--max-budget` stop repeating `ScanSettings`' defaults as literals. This needs a model *alias* for the default: see the Design section.
- **A public-readiness test** (`tests/test_public_ready.py`) over every tracked file, so the repo stays public-ready after this spec (Q3).
- **A full-history audit, recorded in the report:** gitleaks over every commit; every email address and home-directory path in the full history listed and judged; `runs/`, `.env` and other ignored paths confirmed never committed.
- **The visibility flip and the repo settings,** run with `gh` only after Ian says "go" in the conversation (CLAUDE.md, "Ask me before"), each one verified by reading it back with `gh api` (Q4, Q5).

## Out of scope
- The case study and posts (spec 014), and anything in the portfolio repo.
- Publishing to PyPI, a CONTRIBUTING guide, issue templates, or CodeQL and code scanning. The samples are deliberately vulnerable, so code scanning would mostly report planted bugs.
- Rewriting git history. Nothing found so far needs it (see "Audit so far"). If the build finds something that does, I stop and ask.
- Any change to the agent, prompts, tools, checker or samples. No recording goes stale.

## Design

### Audit so far (run while drafting, 2026-12-09)
| Check | Result |
|---|---|
| gitleaks 8.30.1 over all 104 commits | no leaks |
| Commit identities | all `Ian <5314851+bobdigi80@users.noreply.github.com>`, or GitHub's own for merges |
| Email addresses anywhere in the full history (`git log --all -p`) | only `@example.com` / `.example` addresses in sample data, and the noreply address in `pyproject.toml` |
| Windows paths in tracked files | the project's own location (`C:\src\auditor` in reports 001–003; `C:\src\portfolio\_posts` in CLAUDE.md and HANDOFF), and deliberate placeholders in tests and the path guard (`C:\Users\x`, `C:\Users\someone`, `C:/x`) |
| Repo secrets / Actions secrets | none |
| CI triggers and permissions | `push` to `main` and `pull_request`; `contents: read`; no secrets, so a fork's PR can't reach anything |
| Branch protection | none |

The build re-runs every check on its final commit, since history grows, and the report records the output.

### LICENSE and metadata
- `LICENSE`: the standard MIT text, `Copyright (c) 2026 Ian Potts` (Q1).
- `pyproject.toml`:
  - `license = "MIT"` and `license-files = ["LICENSE"]` (PEP 639, which `uv_build` supports);
  - `[project.urls]` with `Repository` = the GitHub URL and `Homepage` = `https://ianpotts.dev`.
- The build checks that `uv build --out-dir <scratch>` puts `LICENSE` in the sdist and the wheel.

### README as a front page
Order:
1. **One paragraph:** what it does, and the idea that makes it trustworthy ("the model writes, a dumb check reads").
2. **How it works:**
   - the four read-only tools;
   - the checker's rule (the quote must be within 3 lines of the cited line);
   - checker feedback;
   - the eval with planted bugs, decoys and a hidden answer key.

   A short text diagram, no images.
3. **Results so far:** a compact table from `docs/results/008-comparison.md` (recall and precision per model per sample), the cost-per-bug line, and a link to the full table and the 008 report. Every number is copied from committed files, not retyped from memory (risk 2).
4. **Run it:** prerequisites and quick start.
   - The authentication paragraph keeps its current meaning: use an API key, as Anthropic's terms ask. The `--allow-api-key` guard is explained.
   - Then the existing sections: verify, scan, eval, compare and checks, with their run steps unchanged.
5. **Samples:** kept as is.
6. **How this is built:** the spec → review → build → report loop, links to `docs/PLAYBOOK.md`, `specs/`, `reports/`, `docs/ARCHITECTURAL_DECISIONS.md` and `docs/BUILD_JOURNAL.md`, and a line saying it's a learning project built with Claude Code as lead engineer.
7. **Licence**, and a line saying contributions aren't being accepted (it's a personal learning project), though issues are welcome.

The "Status: early" line is replaced by what's built, in one line.

### CLI defaults from `ScanSettings`
- `--model` today defaults to the alias `"haiku"`, while `ScanSettings.model` holds the full ID. To read one from the other without changing `--help` or behaviour:
  - add `DEFAULT_MODEL_ALIAS = "haiku"` beside `MODELS` in `agent/options.py`;
  - define `DEFAULT_MODEL = MODELS[DEFAULT_MODEL_ALIAS]`;
  - give the CLI `--model` the default `DEFAULT_MODEL_ALIAS`.
- `--effort`, `--max-turns` and `--max-budget` read `ScanSettings()`'s fields, as `FEEDBACK_DEFAULT` does. That gives one `CLI_DEFAULTS = ScanSettings()` in `cli.py`, replacing `FEEDBACK_DEFAULT`.
- **Test:** for each option, `scan` with no flags passes `ScanSettings()`' values to `run_scan`. The deliberate break changes `ScanSettings.max_turns` and checks that the CLI test fails.

### Public-readiness test (`tests/test_public_ready.py`)
It runs over `git ls-files` (text files only) and checks:
- `LICENSE` exists, starts with `MIT License`, and `pyproject.toml` says `license = "MIT"`.
- **No email address** except `@example.com`, `.example` domains and the GitHub noreply address.
- **No home-directory path** (`C:\Users\<name>`, `/Users/<name>`, `/home/<name>`) except the placeholder names the tests use on purpose (`x`, `someone`, `...`).
- **No file under `runs/`, no `.env`,** and no file over 1 MiB.

It skips if `git` isn't available. It's a tripwire for what a person adds by hand. gitleaks still guards secrets on every commit.

### GitHub settings (only after "go")
Run in this order, and read each one back with `gh api` afterwards:
1. `gh repo edit --visibility public --accept-visibility-change-consequences`.
2. **Secret scanning and push protection** on. They're free for public repos.
3. **Dependabot alerts** on. Dependabot version-update PRs stay off; `uv.lock` is updated by spec.
4. **Branch protection on `main`:** block force-pushes and deletion. **No required PRs or status checks,** because handoff-only commits go straight to `main` (CLAUDE.md, Git). Q5.
5. **Tidy:** wiki and projects off. Description from `pyproject.toml`; topics such as `ai-agents`, `code-review`, `llm-evaluation`, `claude`, `python`; homepage `https://ianpotts.dev`.

If any step fails, I stop and report. Nothing is retried blind.

## New dependencies needing approval
None. gitleaks (MIT) is already the pre-commit hook.

## Live API use and cost
None.

## Acceptance criteria
- [ ] `LICENSE` is MIT with Q1's holder. `pyproject.toml` has `license`, `license-files` and `[project.urls]`. `uv build` includes `LICENSE` in the sdist and the wheel.
- [ ] The README follows the front-page order above, keeps every run step, says to use an API key, and its results match `docs/results/008-comparison.md`.
- [ ] `--model`, `--effort`, `--max-turns`, `--max-budget` and checker feedback all take their CLI defaults from `options.py` / `ScanSettings`; the defaults shown in `--help` are unchanged; tested, with a deliberate break.
- [ ] `tests/test_public_ready.py` passes, and fails on a planted email address, home path or `runs/` file (each a deliberate break).
- [ ] The report records the full-history audit, re-run on the final commit: gitleaks, email addresses, home paths, ignored paths.
- [ ] After "go", the repo is public and steps 2–5 are applied. Each is read back and recorded in the report.
- [ ] pytest, ruff (lint and format) and pyright pass. CI is green on the PR.
- [ ] ADR-016 (licence and public-repo settings), architecture (Build and CI), PLAN, journal and handoff are updated.

## Test plan
- Unit tests for the CLI defaults, with `run_scan` spied on as in `test_feedback_default.py`.
- `test_public_ready.py` over the real tree, plus its matchers tested on planted strings.
- The deliberate breaks listed above.
- The audit and the settings read-back are recorded in the report. They're commands, not tests, because they need the network and GitHub.

## Risks and open questions
- **Q1. Copyright holder in `LICENSE`.** Options:
  - (a) `Ian Potts`, matching `pyproject.toml`'s authors and the portfolio;
  - (b) the GitHub handle `bobdigi80`.

  **Recommend (a).** The repo is meant to be found from ianpotts.dev.
- **Q2. Local paths in the process docs** (`C:\src\auditor` in old reports, `C:\src\portfolio\_posts` in CLAUDE.md and HANDOFF). Options:
  - (a) leave them. They contain no user name, they're in history anyway, and they're the real working setup the posts will describe;
  - (b) replace them in current files with relative wording.

  **Recommend (a).** Editing them can't remove them from history, and they reveal nothing.
- **Q3. Add the public-readiness test?** Options:
  - (a) yes, as designed;
  - (b) a one-off audit only, recorded in the report.

  **Recommend (a).** The audit only covers today. The test catches the next pasted path, and the gitleaks hook doesn't look for personal data.
- **Q4. Who flips visibility?** Options:
  - (a) you say "go" in the conversation after merging the PR; I then run the five steps and read each back;
  - (b) you do it in GitHub's settings, and I verify and record it.

  **Recommend (a).** Each step is a recorded, verified command, and the report shows exactly what was changed. It needs your explicit go-ahead at that moment, and doesn't count as approved by approving this spec.
- **Q5. Branch protection.** Options:
  - (a) block force-pushes and deletion only;
  - (b) also require PRs and a green CI. That would stop the handoff-only commits our workflow sends straight to `main`;
  - (c) none.

  **Recommend (a).** It protects the permanent history at no cost to the workflow.
- **Risk 1: the README's results go stale** when a later spec changes the numbers. Mitigation: the table names its source (`docs/results/008-comparison.md`, spec 008), so it reads as a dated result, not a live one.
- **Risk 2: retyped numbers.** I'll copy the README table from the committed comparison file and check it by eye in review, rather than adding a test that parses Markdown tables. That's cheap now and cheap to redo.
- **Risk 3: once public, the history is permanent** (forks and caches). That's why the audit runs again on the final commit, and the flip waits for your go after you've read it.
