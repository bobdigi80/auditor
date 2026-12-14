# 010: PR-comment GitHub Action
Status: Built (2026-12-10; demo by hand 2026-12-14, PR #16, without the Action: no API key). Approved 2026-12-10, as drafted: Q1–Q4 recommendations stand (API-key secret, billed; run on the `audit` label; a reusable composite action; scan a folder with changed files first).

## Goal
Audit a pull request on demand in GitHub Actions and post the verified findings as one comment on it. Text from the model reaches a public page for the first time here, so it's escaped as untrusted.

## Scope
- **`auditor comment`**, a new CLI command. It reads a scan's `result.json` (and optionally the PR's changed files) and prints the comment as Markdown. It's pure: no network and no model.
- **A composite action** (`action.yml` at the repo root) that installs Auditor, scans a folder and posts or updates the comment, with `gh` from the runner. Other repos can use it at a pinned commit.
- **A workflow in this repo** (`.github/workflows/audit-pr.yml`) that runs the action when the `audit` label is added to a PR.
- **Escaping:** every piece of model text in the comment is treated as hostile (the PLAN backlog item from spec 016).
- **A demo:** `examples/pr-demo/`, a tiny app written for this, and one test PR that adds a bug to it, labelled `audit`, so the comment shows up. The PR is closed afterwards, not merged.
- Docs: ADR-019, architecture, README (a "Use it on pull requests" section), PLAN, journal and handoff.

## Out of scope
- Inline review comments on diff lines. One summary comment is simpler and can't be spoofed into a "review approved" look.
- Running on every push. Each audit is a deliberate act: a label, as each live run is today.
- PRs from forks. GitHub gives them no secrets, so the job skips with a notice. `pull_request_target` is never used.
- Auto-fixes, suggestions as patches, or failing the PR's checks on findings.
- Publishing to the GitHub Marketplace.

## Design

### Flow
1. A PR in this repo gets the `audit` label (`on: pull_request: types: [labeled]`, `if: github.event.label.name == 'audit'`).
2. **Two checkouts.** The workflow checks out `main` into `tool/` (the scanner and the action) and the PR head into `target/` (what gets scanned). A PR can change the code being scanned, but not the scanner that runs with the API key. (On `pull_request`, GitHub runs the workflow file from the PR branch, so a same-repo PR could still change the workflow itself; see Risks.)
3. `uses: ./tool` runs the composite action, with inputs:
   - `path` (the folder in `target/` to scan; default `.`);
   - `model` (default `haiku`) and `max-budget` (default `0.50`);
   - `anthropic-api-key` and `github-token`.
4. The action:
   1. runs `uv sync --locked` in `tool/`;
   2. runs `auditor scan target/<path> --allow-api-key --max-budget ... --out <runner temp>`, with the key only in that step's environment;
   3. lists the PR's changed files with `gh pr diff --name-only`;
   4. runs `auditor comment <result.json> --changed <file> --path-prefix <path>` to build the body;
   5. posts it with `gh pr comment <n> --body-file <file> --edit-last --create-if-none`, so a re-run updates the same comment instead of adding another;
   6. uploads `report.md` and `result.json` as a workflow artefact.
5. Job settings:
   - `permissions: contents: read, pull-requests: write`;
   - `timeout-minutes: 15`;
   - every action pinned by SHA, as in `ci.yml`.

**The agent never reaches the network.** Posting is a separate workflow step after the scan, driven by a file. Auditor's Python stays network-free (ADR-004, ADR-019).

### The comment (`auditor/comment.py`)
- Header: "Auditor found N verified findings (M in files this PR changes)", then the model, status, turns, tokens, the estimated cost and the feedback mode (O1, P4), and how many findings the checker dropped and why.
- Findings in changed files come first, grouped by severity. Each shows:
  - `file:line` as code;
  - the category;
  - the title;
  - the evidence in a fenced block;
  - the explanation and the suggested fix.
- Findings elsewhere in the scanned folder go in a collapsed `<details>` section.
- A footer says what Auditor is and that every quote was checked against the code, links to the run, and says the cost was an estimate.
- Only findings the checker **kept** appear (P3). A scan that ends in a cap or an error still posts, stating its status, so a silent failure can't look like "no findings".

### Escaping model text (`escape_text`, `code_block`)
Applied to every model-written field: title, explanation, suggested fix, and the file path as shown.
- **HTML:** `&`, `<` and `>` become entities, so the model can't open `<details>`, `<img>`, comments or tags.
- **Markdown:** backslash-escape `` \ ` * _ { } [ ] ( ) # + - . ! | ~ > ``, so the model can't make links, images, headings, tables or emphasis.
- **Mentions, issue references and autolinks:** a WORD JOINER (U+2060) goes after every `@` and `#`, and inside every `://` and `www.`, so GitHub can't notify a user or team, link an issue, or autolink a URL. The text still reads the same.
- **Length:** the title is capped at 200 characters, and the explanation and the fix at 1,000 each, with an ellipsis. The whole comment is kept under 60,000 characters (GitHub's limit is 65,536); findings past that are counted, with a pointer to the artefact.
- **Evidence** goes in a fenced code block whose fence is longer than the longest run of backticks in the evidence, so it can't close its own block. Language hints are fixed by Auditor, never taken from the model.
- **Newlines** in titles become spaces. Explanations and fixes keep paragraphs, but never start a line with a Markdown block marker, because those are escaped.

### Changed files
`--changed` takes a file of repo-relative paths, one per line, as `gh pr diff --name-only` writes them. `--path-prefix` maps them onto the scanned folder, so `examples/pr-demo/app.py` matches a finding on `app.py` when scanning `examples/pr-demo`. A path outside the prefix is ignored.

### The demo
`examples/pr-demo/`: a ~60-line stdlib Python module with its own tiny test, clean at `main`, written for this project (P6). The test PR adds one obvious bug (an off-by-one in a loop, say) and labels the PR `audit`. The report records the comment's text and a link to it, and the PR is then closed.

## New dependencies needing approval
No new Python packages. The workflow uses `actions/checkout` and `astral-sh/setup-uv` at the SHAs `ci.yml` already pins. `gh` is preinstalled on the runners. One new GitHub Action:

| Package | Version | Licence | Why |
|---|---|---|---|
| `actions/upload-artifact` (GitHub Action) | latest release, pinned by SHA | MIT | keep each run's `report.md` and `result.json` |

## Live API use and cost
- **Real money, on an API key.** In Actions, the SDK can't use my Claude login, and Anthropic's terms ask SDK tools to use an API key, so the scan bills `ANTHROPIC_API_KEY` (Q1).
- **The demo:** at most 3 labelled runs of Haiku on `examples/pr-demo/` (a few files). Spec 008's Haiku scans of the samples (12–25 files each, several times the demo's size) cost about $0.012 each, so the demo should be **under $0.10 in all**. Each run is capped at `--max-budget 0.50`, and I'll ask before adding the label each time.
- No tests call the model or GitHub.

## Needs you, before the demo
- **Add the `ANTHROPIC_API_KEY` repository secret** (Settings → Secrets → Actions). I won't touch secrets (CLAUDE.md).
- **Create the `audit` label,** or approve me creating it with `gh label create audit`.
- **Approve each live labelled run,** as above.

## Acceptance criteria
- [ ] `auditor comment` renders a header, the changed-file findings by severity, the collapsed rest, and a footer, from a `result.json`, with no network and no model (test with a fixture result).
- [ ] A hostile-findings fixture renders with no raw HTML, no Markdown link or image, no heading, no live `@mention`, `#123` or URL, and no evidence that escapes its code block. Its cases: `@team`, `[x](https://evil)`, `![p](https://evil/p.png)`, `<img src=x>`, `</details>`, a heading, a table, an evidence quote containing ```` ``` ````, and a fake `<!-- marker -->`.
- [ ] The hostile fixture's rendered comment is also checked once at build time with GitHub's own renderer (`gh api markdown`). The resulting HTML has no `<a`, `<img` or mention markup from model text, and is recorded in the report.
- [ ] Length caps hold: 500 long findings stay under 60,000 characters and report how many were left out.
- [ ] Changed-file mapping works with and without `--path-prefix`, and ignores paths outside the prefix.
- [ ] A capped or failed scan still renders a comment that states its status.
- [ ] A workflow test (text checks) proves `audit-pr.yml` and `action.yml` have:
  - no `pull_request_target`;
  - the label condition;
  - minimal `permissions`;
  - every `uses:` pinned to a 40-character SHA or a local path;
  - the two-checkout split;
  - the API key in the scan step's `env` only.
- [ ] The demo PR shows the comment with the planted bug found. The report records it.
- [ ] ADR-019; architecture, README, PLAN, journal and handoff updated.
- [ ] pytest, ruff and pyright pass; CI green.

## Test plan
- Tests first for `comment.py`:
  - rendering against a fixture `ScanResult`, pinned as a text snapshot;
  - escaping, case by case, from the hostile fixture;
  - fences, length caps, the path prefix and capped statuses.
- `auditor comment` CLI tests with `CliRunner`.
- `tests/test_workflows.py`: text checks over `.github/workflows/*.yml` and `action.yml`. That includes `ci.yml`, so the pinning rule covers it too.
- One manual check at build time: `gh api markdown -f text=@<rendered hostile comment> -f mode=gfm`, whose HTML output goes into the report.
- The live demo, with your approval, as above.
- Deliberate breaks:
  - drop the WORD JOINER: the mention test must fail;
  - use a fixed three-backtick fence: the fence test must fail;
  - add `pull_request_target` to the workflow: the workflow test must fail.

## Risks and open questions
- **Q1. How the scan authenticates in Actions.** Options:
  - (a) an `ANTHROPIC_API_KEY` secret, billed per run;
  - (b) a Claude Code OAuth token from my subscription.

  **Recommend (a).** The README already tells others to use an API key, as Anthropic's terms for SDK-based tools ask, and the Action should do what it tells others to. The label gate and `--max-budget` keep spend deliberate and capped.
- **Q2. When it runs.** Options:
  - (a) when the `audit` label is added (re-run: remove and re-add it);
  - (b) on every push to a labelled PR;
  - (c) manual `workflow_dispatch` with a PR number.

  **Recommend (a).** One deliberate action per paid run.
- **Q3. Reusable action or this repo only.** Options:
  - (a) a composite `action.yml` plus this repo's workflow;
  - (b) a workflow only.

  **Recommend (a).** It's little extra, the two-checkout split needs the action to live apart from the scanned code anyway, and it's what makes "use it on your PRs" true in the README.
- **Q4. What gets scanned.** Options:
  - (a) a folder of the PR head (`path`), with changed-file findings first;
  - (b) only the changed files.

  **Recommend (a).** The agent finds cross-file bugs (rooms' best results were inconsistencies between files), which a changed-files-only scan can't see. The comment still puts the PR's own files first.
- **Risk: prompt injection beyond formatting.** Escaping stops the comment being weaponised, but a hostile repo can still talk the model into silly findings or none. Every quote is checked against the code, and the comment says so. The footer frames findings as a review aid, not a verdict.
- **Risk: cost on a big repo.** The `max-budget` cap applies to the SDK's estimate and can overshoot by about a turn (README). The default 0.50 bounds a run, and the label bounds how often.
- **Risk: a same-repo PR can change `.github/workflows/audit-pr.yml` itself.** On `pull_request`, GitHub runs the workflow from the PR branch, so someone who can push a branch here could edit the workflow and read the secret. Only I push branches here, and forks get no secrets. The README tells other repos the same: label only PRs from people you'd trust with the key.
