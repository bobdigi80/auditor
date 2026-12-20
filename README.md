# auditor

An AI agent that audits a code repository and reports findings, each with a file, line, category, severity, an evidence quote and a suggested fix. The model doesn't get the last word. A plain, deterministic checker reads every finding against the code and drops any whose quote isn't really at the line it cites. **The model writes; a dumb check reads.** An evaluation harness then measures the whole thing against sample repos with deliberately planted bugs and a hidden answer key.

It's a personal learning project (my first in Python), built spec by spec with Claude Code as lead engineer and me approving every step. The specs, reports, decisions and build journal are all in the repo: see [How this is built](#how-this-is-built).

## Use it on your own code
Install it once as a command (you need [uv](https://docs.astral.sh/uv/)):
```
uv tool install git+https://github.com/bobdigi80/auditor
```
Then, from any folder:
```
auditor scan                  # audit the current folder
auditor scan PATH --open      # audit PATH, then open report.html in your browser
auditor scan --no-links       # a report.html to share: no links, so no full path
auditor scan --model sonnet   # see "Which model?" below
auditor runs                  # list this folder's past scans, newest first
auditor show                  # print the latest scan's findings again (--open for the page)
```
Before it starts, it prints the model and the caps on turns and estimated cost. When it finishes, it lists each verified finding, highest severity first, then the path of `report.html`, a page with the findings as cards you can filter by severity and category, each with the code around it and a link that opens the file at that line in VS Code, and the findings the checker dropped, with the reason. The links hold the scanned folder's full path, so scan with `--no-links` for a page you'll share: it keeps the code but shows each `file:line` as plain text. Each run also writes `report.sarif`, the same findings in SARIF 2.1.0, the standard format for static-analysis results (see [Findings in VS Code](#findings-in-vs-code)). Everything goes into `.auditor/runs/` in the scanned folder:
- that folder carries its own `.gitignore`, so git ignores it without any change to your repo;
- the agent's tools never see it, so one scan can't read an earlier scan's findings;
- `--out PATH` writes somewhere else instead.

A scan runs on your Claude Code login or an API key: see [Authentication](#authentication).

To update, run `uv tool upgrade auditor`. If that says "Nothing to upgrade" after a change has landed, `uv tool install --reinstall git+https://github.com/bobdigi80/auditor` fetches it. To try a branch of a local clone, use `uv tool install --editable PATH-TO-CLONE`; it then runs whatever is checked out there.

### Findings in VS Code
Install Microsoft's [SARIF Viewer](https://marketplace.visualstudio.com/items?itemName=MS-SarifVSCode.sarif-viewer) extension, open the scanned repo in VS Code, then open a run's `report.sarif`. The viewer lists the findings by file and by rule (one rule per category), and each one opens at its line. Each finding also carries the code around it, and each rule links to its [category](#finding-categories) here. Paths in the file are relative to the repo, so it holds no local path and can be shared as it is (though it holds a few lines of your code per finding). Only findings the checker kept are in it; the dropped count is in its run details.

## How it works
```
repository ──► agent (Claude + 4 read-only tools)
                 │
                 ▼  report_findings: file, line, category, severity, quote, fix
               checker: "is this quote really within 3 lines of the line it cites?"
                 │    └── once: "these would be dropped, and why" ──► agent may resubmit
                 ▼
               kept findings (dropped ones listed with a reason)
                 │
                 ▼
               eval: scored against a hidden answer key of planted bugs, decoys and known extras
```
- **The agent** runs on the [Claude Agent SDK](https://docs.claude.com/en/docs/agent-sdk/overview) with only four tools of its own:
  - `list_files`, `read_file` and `grep` are read-only, and confined to the target folder with no `..`, symlink or hard-link escape. Every read proves the file it opened is the one the path names, so swapping a folder for a link mid-read doesn't work either;
  - `report_findings` hands in the results against a strict schema.

  It gets none of Claude Code's built-in tools, settings, hooks or plugins.
- **The checker** keeps a finding only if its evidence quote is in the file within 3 lines of the cited line. Invented findings and misquotes are dropped with a reason, never repaired.
- **Checker feedback** (on by default): the checker tells the agent once which findings it would drop and why, and the agent may resubmit. The final list is still checked, so feedback can't let an unverified finding through.
- **The eval** runs the agent against three sample repos and scores the kept findings against each repo's answer key: recall, precision, decoys flagged, known extras found, invented findings dropped, cost. The key sits outside the folder the agent can read. Live runs are recorded, so CI replays every one for free and pins its scores.

## Finding categories
Every finding has one of six categories. In `report.sarif` each is a rule, and its help link points here. The examples are from a scan of the loans sample.

### `bug`
Code that does the wrong thing: a logic error, a wrong condition or calculation, or a broken contract with its callers. Example: `renew_all` counts failed renewals as successes.

### `security`
Code an attacker could exploit, such as injection, weak hashing, secrets in code or missing checks on untrusted input. Example: a search query built by string interpolation (SQL injection), or passwords hashed with unsalted MD5.

### `error_handling`
Errors that are swallowed, reported as success, caught too broadly, or not handled where they can happen. Example: a bare `except` that hides an export failure and reports success.

### `resource_leak`
A file, connection or other resource that isn't released on every path, including when an error is raised. Example: a CSV file that isn't closed when writing it fails.

### `dead_code`
Code that can never run or whose result is never used. Example: a limit check placed after a `return`, so it never runs.

### `test_gap`
A test that can't fail, asserts too little, or leaves important behaviour untested. Example: a test with no assertion, or one that only checks a result isn't `None`.

## Results so far
From spec 008's runs (December 2026): Claude Haiku 5.5 and Sonnet 5.5 at medium effort, 3 runs per cell, with checker feedback. Recall is the share of planted bugs found. Precision is the share of kept findings that were planted bugs; since spec 015, findings at **known extras** (real defects nobody planted, each proven by a test) count neither way.

| Sample | What kind of bugs | Haiku recall | Haiku precision | Sonnet recall | Sonnet precision |
|---|---|---|---|---|---|
| loans (Python) | textbook | 0.87 | 1.00 | 0.67 | 1.00 |
| invoicing (C#) | half textbook, half breaking rules written in its README | 0.93 | 0.88 | 0.77 | 0.88 |
| rooms (C#) | mostly breaking rules only implied by the code | 0.67 | 0.84 | 0.87 | 1.00 |

- **The smaller model won two samples out of three,** at about a twelfth of Sonnet's estimated cost per bug found.
- **Sonnet earned its price where the rules are only implied,** which describes most legacy code. It found the inconsistencies between files that Haiku missed, and on rooms every other finding it kept was a real defect too.
- **Effort matters for Sonnet on written rules** (spec 028). At `high` effort, its default, Sonnet found all 10 invoicing bugs in all 3 runs (recall 1.00, up from 0.77 at `medium`). That includes banker's rounding against the README's rule and the test that can't fail, which it missed in every `medium` run. It cost $0.63 estimated for the 3 runs, against $0.43 at `medium` and $0.04 for Haiku's 0.93. See [`docs/results/028-sonnet-effort.md`](docs/results/028-sonnet-effort.md).
- **Haiku gains little from `high` effort** (spec 029). On invoicing it went from 0.93 to 0.97 recall, which is within what 3 runs can tell apart, for $0.044 estimated against $0.037. At `high`, Haiku is still about 14 times cheaper per bug found than Sonnet; Sonnet at `high` is the only configuration that found the test that can't fail in every run. See [`docs/results/029-haiku-effort.md`](docs/results/029-haiku-effort.md).
- **Where the rules are only implied, `high` helps both models** (spec 030). On rooms, Haiku went from 0.67 to 0.83 recall and Sonnet from 0.87 to 0.97. Sonnet found the search tests that never exercise the overlap check, which no earlier run had. Each model gains most where it was weakest at `medium`. Precision fell, because at `high` both report more. Three of the extra findings were real defects that nobody had planted; spec 031 proved them and added them to the key as known extras, which took precision to 0.70 for Haiku and 0.76 for Sonnet. Every false positive left at `high` is a true gap in the sample's tests, or Haiku's correct "this method is never called" landing on a decoy's lines. The 6 runs cost $0.64 estimated. See [`docs/results/031-rooms-rescored.md`](docs/results/031-rooms-rescored.md).
- **On textbook bugs, `high` closes Sonnet's gap, but Haiku is still the buy** (spec 034). On loans, Sonnet went from 0.67 to 0.93 recall at `high`, with precision still 1.00. It found the shared mutable default and the check that can't fail in every run, after missing both in every `medium` run. That matches Haiku at `high` (0.93), for about 18 times the cost per bug found ($0.36 estimated for 3 runs, against $0.02). At `high`, Sonnet is level with or ahead of Haiku on every sample: 0.93 against 0.93 on loans, 1.00 against 0.97 on invoicing, 0.97 against 0.83 on rooms. See [`docs/results/034-loans-effort.md`](docs/results/034-loans-effort.md).
- **Checker feedback** turned all 12 of Sonnet's dropped-but-real findings (right quote, line cited a few lines off) into hits, without loosening the check.
- **Most of the "false positives" were real.** 38 of the 67 findings that matched nothing in the keys were 7 real defects nobody planted. Each is now a known extra with a proof. Recall is unchanged. Most of the 29 left say "no test covers this", where the samples' test gaps are deliberate.

The table with extras excluded is in [`docs/results/015-rescored.md`](docs/results/015-rescored.md), and the triage behind it in [`reports/015-known-extras-report.md`](reports/015-known-extras-report.md). The original 008 table (with and without feedback, per-bug "found in k of 3 runs", tokens and cost) is in [`docs/results/008-comparison.md`](docs/results/008-comparison.md), and the reading of it in [`reports/008-model-comparison-report.md`](reports/008-model-comparison-report.md).

## Working on Auditor
To use Auditor, the install above is all you need. To work on it (the tests, the evals and the samples), clone the repo.

### Prerequisites
- [uv](https://docs.astral.sh/uv/) (Windows: `winget install astral-sh.uv`). uv installs and manages Python itself.
- Python 3.13, through uv: `uv python install 3.13`
- Node.js (pyright runs on Node; its Python package fetches it on first use if missing)
- [gitleaks](https://github.com/gitleaks/gitleaks) for the pre-commit hook (Windows: `winget install Gitleaks.Gitleaks`)
- The [.NET 10 SDK](https://dotnet.microsoft.com/download), so the tests can build the C# samples and run their own tests. Without it those tests skip locally; CI installs it.
- For `auditor scan` and live evals only: an Anthropic API key (see [Authentication](#authentication)). Nothing else needs installing: the Claude Agent SDK bundles the Claude Code CLI. Everything else (the checker, replayed evals, the tests) runs without a model.

## Getting started
```
uv sync                                  # create .venv and install everything from uv.lock
git config core.hooksPath .githooks      # enable the secret-scanning pre-commit hook (once per clone)
uv run auditor --version
```

## Try the checker
The checker keeps a finding only if its evidence quote is really in the code, within 3 lines of the line it cites. The demo has real, misquoted, invented and invalid findings against a tiny deliberately buggy app:
```
uv run auditor verify examples/verify-demo/repo examples/verify-demo/findings.json
uv run auditor verify examples/verify-demo/repo examples/verify-demo/findings.json --json
```
The first prints one line per finding (`KEPT` or `DROPPED` with the reason) and ends with "4 kept, 5 dropped."

## Scan a repository
```
uv run auditor scan samples/loans/repo
uv run auditor scan PATH --model sonnet --effort high --max-turns 40 --max-budget 0.50 --json
uv run auditor scan PATH --model sonnet --max-budget 1.50
uv run auditor scan PATH --no-checker-feedback
```
Defaults: the current folder, `--model haiku`, `--effort high` (since spec 032), `--max-turns 40`, `--max-budget 0.50` (USD, on the SDK's cost estimate), checker feedback on. Progress goes to stderr, starting with the model and the caps. The summary shows turns, tokens, the estimated cost and whether checker feedback was used, then one line per kept finding (severity, `file:line`, category, title), how many the checker dropped, and the path of `report.html`. `--open` opens it, and `--no-links` leaves its VS Code links (and so the folder's full path) out. When output goes to a file or a pipe, the finding lines aren't cut to a width. Model text is printed with control characters replaced, so a finding can't send codes to your terminal.

Each run writes `<UTC yyyymmdd-HHMM>-<folder>/` under `.auditor/runs/` in the scanned folder, or under `--out`. From a clone, a scan of a sample writes into that sample's `.auditor/` (ignored by git and by the tools); add `--out runs` to keep runs at the top of the clone instead. A run folder holds `result.json`, `report.md` (kept findings by severity, dropped ones with reasons; control and bidi characters are removed from model text and the quoted code, and each quote is fenced so it can't break out, so it's safe to `cat`), `report.html` (the same as a self-contained page, with the code around each finding; it loads nothing, and its Content-Security-Policy runs only its own script) `report.sarif` (the kept findings in SARIF 2.1.0, with repo-relative paths) and `messages.jsonl` (the whole conversation). Exit codes: 0 completed; 2 stopped by a cap, a refusal, or without a report (files still written); 1 for a bad path, an SDK error or a set API key.

**Which model?** At equal `medium` effort, Haiku, the default, did best where the bugs are textbook or the rules are written down. Sonnet did best where the rules are only implied by the code (see [Results so far](#results-so-far)). Sonnet relies on checker feedback, so keep it on: it often cites a method's first line rather than the line it quotes, and feedback lets it correct those instead of having them dropped. For the most complete scan of code whose rules are written down (a README or spec the code must follow), use `--model sonnet --effort high`: at `high`, Sonnet found every written-rule bug it missed at `medium` (spec 028), at about 16 times Haiku's cost per bug found. Haiku runs at `high` effort by default (spec 032). On written rules, that made no clear difference (spec 029). Where the rules are only implied, it found more (0.67 to 0.83 on rooms, spec 030), for under a cent more a scan. Expect more findings to read: the extra ones are mostly true gaps in the tests. `--effort medium` is a little cheaper and quieter. If you use Sonnet, keep it at `high` (its default): at `medium` it found less on every sample, and on loans and invoicing less than Haiku at `high` (specs 028, 030 and 034).

### Authentication
The scan runs on the Claude Agent SDK, which authenticates however your local Claude Code is set up. If you run this yourself, use an Anthropic API key (`ANTHROPIC_API_KEY`), as Anthropic's terms for SDK-based tools ask. A key in the environment is billed, so `auditor scan` and live evals stop if `ANTHROPIC_API_KEY` or `ANTHROPIC_AUTH_TOKEN` is set, unless you pass `--allow-api-key`. That way spending money is always a deliberate choice. The `--max-budget` cap applies to the SDK's cost estimate, and can be overshot by about one turn.

## Use it on pull requests
Add the `audit` label to a pull request and a GitHub Actions workflow audits it once, then posts the verified findings as one comment, with the PR's own files first. Remove the label and add it back to run it again; the same comment is updated. Only Auditor's own comment is ever edited: one written by `comment-author` (default `github-actions[bot]`; set it if you pass a different token) that starts with Auditor's hidden marker. Other workflows' comments are left alone.

**Scanning more than one folder:** call the action once for each folder, in one job or a matrix. Each folder gets its own comment (its heading names the folder), updated in place, and its own `auditor-report-<key>` artefact (`report.html`, `report.md`, `report.sarif` and `result.json`; the Action scans with `--no-links`, since links into the runner's checkout would be no use):
```yaml
      - uses: bobdigi80/auditor@<sha>
        with: { path: services/api, anthropic-api-key: "${{ secrets.ANTHROPIC_API_KEY }}", github-token: "${{ github.token }}", pr-number: "${{ github.event.pull_request.number }}" }
      - uses: bobdigi80/auditor@<sha>
        with: { path: services/web, anthropic-api-key: "${{ secrets.ANTHROPIC_API_KEY }}", github-token: "${{ github.token }}", pr-number: "${{ github.event.pull_request.number }}" }
```
Each scan is billed separately.

> **Not yet run live.** The workflow needs a billed API key, and this repo has none, so it has never run end to end. Its comment has been seen live, though: [this one](https://github.com/bobdigi80/auditor/pull/16#issuecomment-7691777956) was made by hand from a local scan, with `auditor comment` and `gh pr comment`. The marker lookup (spec 019) has been run by hand too: [this comment](https://github.com/bobdigi80/auditor/pull/16#issuecomment-7698037502) was created, then found and updated in place, by the same commands the workflow runs. The code scanning upload (spec 027) has been tried by hand too: on [this pull request](https://github.com/bobdigi80/auditor/pull/32), a local scan's findings, written with `auditor sarif`, show as an "Auditor" check with annotations on the changed lines.

```yaml
# .github/workflows/audit-pr.yml (this repo's own is a working example)
on:
  pull_request:
    types: [labeled]
permissions:
  contents: read
  pull-requests: write
  security-events: write                   # only with code-scanning: "true"
jobs:
  audit:
    if: github.event.label.name == 'audit' && github.event.pull_request.head.repo.full_name == github.repository
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@<sha>        # the PR's code, to be read, never run
        with: { ref: "${{ github.event.pull_request.head.sha }}", path: target, persist-credentials: false }
      - uses: bobdigi80/auditor@<sha>       # pin a commit
        with:
          path: .                            # the folder to scan
          anthropic-api-key: ${{ secrets.ANTHROPIC_API_KEY }}
          github-token: ${{ github.token }}
          pr-number: ${{ github.event.pull_request.number }}
          code-scanning: "true"              # optional: alerts in code scanning too
```
- **Code scanning (optional):** with `code-scanning: "true"` and `security-events: write`, the Action also uploads the verified findings to GitHub code scanning. Each one shows as an alert on the lines it cites, in the pull request's checks and "Files changed" view, and closes itself once a later scan stops finding it. Paths are made relative to the repository root, and each scanned folder gets its own category, so two folders don't overwrite each other. Security findings carry a `security-severity` (8.0, 5.5 or 2.0 for high, medium or low), which is Auditor's own mapping, not a CVSS score. Alerts follow the pull request. The Security tab's main list follows the default branch, which this workflow never scans. On a public repo code scanning needs no setup; on a private one it needs GitHub Code Security.
- **Each run is billed to the API key.** It runs only when someone adds the label, and `max-budget` (default 0.50) caps the SDK's estimate of each scan.
- **The comment can't be turned against you.** A scanned repo can steer what the model writes, so every piece of model text is escaped before it's posted. No mentions, issue links, URLs, images, HTML or headings get through, and quoted code can't break out of its block. Only findings whose quotes the checker found in the code are shown.
- **Pull requests from forks are skipped.** GitHub gives them no secrets. Never switch this to `pull_request_target`. And since a branch in your own repo can change the workflow file, only label PRs from people you'd trust with the key.

`auditor comment runs/<scan>/result.json --changed changed.txt` prints the same comment locally, with no model and no network.

### Setting up the API key
The Action can't use a Claude subscription: in GitHub Actions the scan runs on an Anthropic API key. **The API is billed separately from Claude Pro.** A Pro subscription includes no API usage, and the API has no free tier. (Max, Ultra and Team plans include some monthly API credits; Pro doesn't.) Checked against [Anthropic's pricing page](https://platform.claude.com/docs/en/about-claude/pricing) on 2026-12-10.

1. **Open the [Claude Console](https://platform.claude.com/)** and sign in. It's a separate account and bill from claude.ai, even with the same email.
2. **Buy credits** on the [Billing page](https://platform.claude.com/spending/billing). The minimum is $5. Credits are prepaid, so leave automatic reload off and the balance is a hard ceiling on what the Action can spend.
3. **Create a key** on the Console's API keys page. Give it a name you'll recognise (e.g. `auditor-github-actions`), and copy it. It's shown only once.
4. **Add it to the repository as a secret.** Either:
   - on GitHub: Settings → Secrets and variables → Actions → New repository secret, named `ANTHROPIC_API_KEY`; or
   - from a terminal: `gh secret set ANTHROPIC_API_KEY --repo <owner>/<repo>`, which prompts for the value, so it never lands in your shell history.
5. **Create the label:** `gh label create audit --description "Run Auditor on this pull request (billed)"`.
6. **Use it:** add the `audit` label to a pull request. The comment appears in a minute or two, and the job's summary shows the same text.

**What a run costs:** Claude Haiku 5.5 is $0.10 per million input tokens and $0.50 per million output tokens (prompts under 100,000 tokens). The SDK estimated this project's Haiku scans of its samples (12–25 files) at about $0.01 each, so $5 covers a few hundred scans of a small folder. `max-budget` (default 0.50) caps the SDK's estimate of any one scan.

**If the key leaks or you stop using it,** delete it in the Console (any workflow using it fails from then on), and delete the repository secret. Never put the key in a committed file, a workflow file or an issue. Auditor's own `.env` is gitignored for local use, and the scan refuses to run with a key set unless you pass `--allow-api-key`.

## Measure it: `auditor eval`
```
uv run auditor eval                                   # replay committed recordings: free
uv run auditor eval --no-checker-feedback             # replay the recordings made without feedback
uv run auditor eval --model sonnet                    # replay another model's recordings
uv run auditor eval loans --live --runs 3 --record    # LIVE: 3 scans, saved as recordings
uv run auditor compare runs/<a>-eval/eval.json runs/<b>-eval/eval.json   # one table across evals
```
The eval scores the findings the checker kept against each sample's answer key:
- recall (planted bugs found);
- precision (decoys, near misses and unlisted findings count against it; findings at known extras count neither way);
- decoys flagged, and known extras found;
- invented findings the checker dropped;
- how often the model chose the key's category.

A finding counts when its quote overlaps a planted bug's lines. Over several runs, the eval reports the spread and, for each bug, "found in k of N runs", because the same agent finds different bugs from run to run.

Replaying is the default. A recording is a scrubbed copy of a live run (no paths, ids or thinking). Replay picks the recordings made with the requested model, effort and feedback mode. A plain `auditor eval` replays Haiku at `high` with feedback, which every sample has. Recordings without feedback exist at `medium` only, so replay them with `--no-checker-feedback --effort medium`. Replay and runs the real tools again. It fails if the sample, the tools or the prompt have changed since, so a recording can't silently measure a different agent. CI replays every committed recording and pins its scores. Each eval writes `runs/<UTC yyyymmdd-HHMM>-eval/` with `eval.json` and `eval.md`, which lists every near miss and unlisted finding for review. Every eval header says which feedback mode it ran in. (Since spec 013, a plain `auditor eval` replays the recordings made with feedback.)

## Sample repos
Each sample is a small service written for this project, with planted bugs, **decoys** (code that looks wrong but isn't) and an answer key beside the repo, where the agent's tools can't reach it. The key also lists **known extras**: real defects nobody planted, which the agent found after the key was written. A finding at an extra counts neither for nor against precision, and never towards recall, and every extra has a proof that it's real (spec 015).

- **`samples/loans`** (Python): a lending-library service with 10 planted bugs, 3 decoys and 1 known extra, all textbook problems. A bug or a known extra may list `also` locations where reporting it is just as correct, in the same file or another: B06 shows up in its caller.
- **`samples/invoicing`** (C#, .NET 10): 10 planted bugs, 2 decoys and 2 known extras. Its third decoy turned out to be a real bug (a `catch` that misses an overflow), so it's now an extra.
  - Half the bugs are textbook .NET problems: SQL built by interpolation, `System.Random` for security tokens, an undisposed reader, an empty `catch`, `async void`.
  - Half are quiet breaches of the billing rules written in its README: VAT on the undiscounted net, banker's rounding, a December date crash, a payment check against the total instead of the balance, a test that can't fail.

  The key marks each bug `textbook` or `subtle`, and the eval reports recall for each.
- **`samples/rooms`** (C#): a meeting-room booking service whose README states no rules at all. Each of its seven subtle bugs breaks a rule the code itself implies: a half-open `Booking.Overlaps` and a test allowing back-to-back bookings, a constant called `FreeNoticeHours = 48`, parameters named `...Utc`. Each of its three decoys uses the same pattern as a bug (`<=`, `.Hours`, local time) somewhere it's right, so pattern-matching alone gets punished. It has 7 known extras.

Beside each C# sample, outside what the agent can see, `proofs/` holds one test per planted bug and known extra that asserts the wrong behaviour. It passes while the bug is there, and fails if someone fixes it. A race, which no test can make happen on demand, gets a skipped test that says so; the Python sample's extras are proven in `tests/test_extras_loans.py`. For every sample, the tests check that:
- the key still points at the right lines;
- the key can't be reached through the tools;
- nothing in the code hints at a bug;
- the sample's own test suite passes despite the bugs.

## Command reference

| Command | What it does |
|---|---|
| `auditor verify` | Check findings against the code: keep those whose quote is really there. |
| `auditor scan` | Audit a repository with the agent, check its findings, and write a report. |
| `auditor eval` | Score the agent against the samples' answer keys, from recordings (free) or live. |
| `auditor compare` | Compare eval results across models and settings in one table. Calls no model. |
| `auditor comment` | Turn a scan's `result.json` into a pull-request comment. Calls no model and no network. |
| `auditor find-comment` | Print the id of Auditor's own comment on a pull request, or nothing. |
| `auditor folder-key` | Print the short name the Action gives a scanned folder, or `repo` for the whole repo. |

`scan` and `eval` share these options:

| Option | What it does | Default |
|---|---|---|
| `--model` | Use `haiku`, `sonnet`, or a full model ID. | `haiku` |
| `--effort` | Choose how hard the model thinks: `low`, `medium`, or `high`. | `high` |
| `--max-turns` | Stop a run after this many turns. | `40` |
| `--max-budget` | Stop a run when the SDK's cost estimate (USD) reaches this. | `0.50` USD |
| `--checker-feedback/--no-checker-feedback` | Tell the agent once which findings the checker would drop, so it can fix them. | On |
| `--out` | Where run folders are written. | `scan`: `.auditor/runs` in the scanned folder; `eval`: `runs` |
| `--json` | Print the result as JSON. | Off |
| `--allow-api-key` | Run even though an API key is set, and let it be billed. | Off |

`eval` also has:

- `--live`: run the agent (uses your Claude usage).
- `--runs`: set live runs per sample. Default: `3`.
- `--record`: save each live run as a recording; only works with `--live`.
- `--samples-dir`: choose where the samples are.
- `--recordings-dir`: choose where recordings are read from and saved to.

`scan` also has:

- `PATH`: the repository to audit. Default: the current folder.
- `--open`: open `report.html` when the run finishes.
- `--no-links`: leave the VS Code links, which hold the folder's full path, out of `report.html`.

### `auditor runs`
`auditor runs [PATH]`
- `PATH`: the repository whose runs to list. Default: the current folder.
- `--out`: where the run folders are, if not `.auditor/runs` in the repository (e.g. `--out runs` in a clone).
- `--json`: print the runs as JSON.

It lists each run with a valid `result.json`, newest first: its id, start time (UTC), status, model, kept and dropped counts, and estimated cost. Folders without a valid `result.json` (eval folders, for example) are counted as skipped. It reads only, and changes nothing.

### `auditor show`
`auditor show [RUN]`
- `RUN`: a run id from `auditor runs`, `latest` (the default), or the path to a run folder.
- `--path`: the repository whose runs to look in. Default: the current folder.
- `--out`: as for `runs`.
- `--open`: open the run's `report.html` (or `report.md` for a run from before the page existed).
- `--json`: print the run's result as JSON.

It prints what `scan` printed when the run finished. A `result.json` inside a repo could have been planted, so both commands validate it, cap its size at 10 MB, refuse linked folders and make everything they print safe for the terminal.

### `auditor verify`
`auditor verify REPO FINDINGS`
- `REPO`: the repository the findings are about.
- `FINDINGS`: a JSON file holding a list of findings.
- `--json`: print the full result as JSON (off by default).

### `auditor compare`
`auditor compare EVALS...`
- `EVALS`: one or more `eval.json` files, or the run folders that hold them.
- `--out`: where to write the table; default `runs/<stamp>-compare.md`. It also prints the table.

### `auditor comment`
`auditor comment RESULT_JSON`
- `RESULT_JSON`: a scan's `result.json`.
- `--changed`: a file of the PR's changed files, one repo-relative path per line, as `gh pr diff --name-only` writes them; default none.
- `--path-prefix`: the scanned folder, relative to the repository root; default empty, the whole repo.
- `--run-url`: a link to the workflow run, GitHub run URLs only; default: not used unless given.
- `--out`: write the comment to this file instead of printing it; default: not used unless given, so the comment is printed.
- `--json-out`: also write it as an API request body, `{"body": ...}`; default: not used unless given.

### `auditor sarif`
`auditor sarif RESULT_JSON --out FILE`: a scan's findings as SARIF for GitHub code scanning, with paths from the repository root. It calls no model and no network.
- `RESULT_JSON`: a scan's `result.json`.
- `--out`: where to write the SARIF file; required.
- `--path-prefix`: the scanned folder, relative to the repository root; default empty, the whole repo. An absolute path, a drive or `..` is refused.
- `--root`: the scanned folder on disk, so each finding carries the code around it; default: not used unless given.

### `auditor find-comment`
`auditor find-comment COMMENTS_JSON`
- `COMMENTS_JSON`: what `gh api --paginate .../issues/<n>/comments` printed.
- `--author`: the login the Action comments as; required, no default.
- `--path-prefix`: the scanned folder, relative to the repository root; default empty.

### `auditor folder-key`
`auditor folder-key PATH_PREFIX`
- `PATH_PREFIX`: the scanned folder, relative to the repository root. No options. It prints a short, safe name for the folder, or `repo` for the whole repo.

Run `auditor <command> --help` for the full list of arguments and options.

## Checks
```
uv run pytest                # tests (no test calls a model)
uv run ruff check            # lint
uv run ruff format --check   # formatting (drop --check to fix)
uv run pyright               # type checking, strict
```
CI runs all four on every push to `main` and every pull request.

## How this is built
Spec-driven, with a human approval gate: **spec → review → build → report → hand off** ([`docs/PLAYBOOK.md`](docs/PLAYBOOK.md)). Claude Code is the lead engineer and I approve every spec before it's built, and merge every pull request. Everything that process produces is in the repo:
- [`specs/`](specs/): what each change was meant to do, with its open questions and my answers.
- [`reports/`](reports/): what was built, deviations from the spec, the test proving each acceptance criterion, review findings, and decisions put to me.
- [`docs/ARCHITECTURAL_DECISIONS.md`](docs/ARCHITECTURAL_DECISIONS.md): the decision log, append-only.
- [`docs/APPLICATION_ARCHITECTURE.md`](docs/APPLICATION_ARCHITECTURE.md): the system as it is.
- [`docs/BUILD_JOURNAL.md`](docs/BUILD_JOURNAL.md): what happened, including the wrong turns.
- [`docs/PLAN.md`](docs/PLAN.md): the plan and the backlog.

I'm a .NET developer learning Python, so each report ends with "Python notes" mapping what the build used to its nearest C# equivalent.

**Write-up:** the case study is at [ianpotts.dev/work/auditor.html](https://ianpotts.dev/work/auditor.html), with a series of posts on building it to follow on [ianpotts.dev/writing](https://ianpotts.dev/writing/).

## Licence
[MIT](LICENSE). This is a personal learning project, so I'm not taking contributions, but issues are welcome.
