# auditor

A command-line AI agent that audits a code repository and reports findings that are checked against the code, with an evaluation harness that measures it against sample repos with deliberately planted bugs.

**Status:** early. Built so far: the project skeleton (001), the read-only repo tools (002), the findings schema and checker (003), the first planted-bug sample repo with its answer key (004), the agent with `auditor scan` (005), the eval runner, `auditor eval` (006), a second sample in C# with subtler bugs (007), a third whose rules are never written down, with proofs that every planted bug is real (012), a comparison of Haiku and Sonnet with and without checker feedback (008), and checker feedback on by default (013). See `docs/PLAN.md` and `specs/`.

## Prerequisites
- [uv](https://docs.astral.sh/uv/) (Windows: `winget install astral-sh.uv`). uv installs and manages Python itself.
- Python 3.13, through uv: `uv python install 3.13`
- Node.js (pyright runs on Node; its Python package fetches it on first use if missing)
- [gitleaks](https://github.com/gitleaks/gitleaks) for the pre-commit hook (Windows: `winget install Gitleaks.Gitleaks`)
- The [.NET 10 SDK](https://dotnet.microsoft.com/download), so the tests can build the C# sample and run its own tests. Without it that one test skips locally; CI installs it.
- For `auditor scan` only: access to Claude through Claude Code (see below). Nothing else needs installing: the Claude Agent SDK bundles the Claude Code CLI.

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

**Checker feedback** is on by default. When the agent hands in its findings, the checker tells it, once, which ones it would drop and why (usually a quote that isn't at the cited line), and the agent may resubmit the complete list. The checker still verifies the final list, so feedback can't let an unverified finding through. It costs one extra turn at most. `--no-checker-feedback` turns it off. The summary always says which mode a run used.

**Which model?** Spec 008 compared them (`docs/results/008-comparison.md`). Haiku, the default, did best where the bugs are textbook or the rules are written down, at about a twelfth of Sonnet's cost per bug found. Sonnet did best where the rules are only implied by the code, which is typical of older codebases: it finds inconsistencies between files that Haiku misses. Sonnet relies on checker feedback, so keep it on: Sonnet often cites a method's first line rather than the line it quotes, and feedback lets it correct those instead of having them dropped.
The agent explores the repository with four tools: `list_files`, `read_file` and `grep` are read-only and confined to PATH, and `report_findings` hands in the results. It gets none of Claude Code's built-in tools and none of your Claude Code settings, CLAUDE.md files, hooks or plugins. Every reported finding then goes through the checker. Progress goes to stderr; the summary shows turns, tokens and the SDK's estimated cost.

Each run writes `runs/<UTC yyyymmdd-HHMM>-<folder>/` (gitignored): `result.json`, `report.md` (kept findings by severity, dropped ones with reasons) and `messages.jsonl` (the whole conversation). Exit codes: 0 completed; 2 stopped by a cap, a refusal, or without a report (files still written); 1 for a bad path, an SDK error or a set API key.

**Authentication.** The scan runs on the [Claude Agent SDK](https://docs.claude.com/en/docs/agent-sdk/overview), which authenticates however your local Claude Code is set up. If you run this yourself, use an Anthropic API key, as Anthropic's terms for SDK-based tools ask. Because a key in the environment would be billed, `auditor scan` stops if `ANTHROPIC_API_KEY` or `ANTHROPIC_AUTH_TOKEN` is set, unless you pass `--allow-api-key`. The `--max-budget` cap applies to the SDK's cost estimate and can be overshot by about one turn.

## Measure it: `auditor eval`
```
uv run auditor eval                                   # replay committed recordings: free
uv run auditor eval --no-checker-feedback             # replay the recordings made without feedback
uv run auditor eval --model sonnet                    # replay another model's recordings
uv run auditor eval loans --live --runs 3 --record    # LIVE: 3 scans, saved as recordings
```
Replay picks the recordings made with the requested model, effort and feedback mode. Since spec 013, a plain `auditor eval` replays the Haiku recordings made *with* checker feedback, so its numbers differ from an `eval.md` made before then. That's the default changing, not a regression. Every eval header says which mode it ran in.
The eval scores the findings the checker kept against each sample's answer key: recall (planted bugs found), precision (against the key: decoys, near misses and unlisted findings count against it), decoys flagged, invented findings the checker dropped, and how often the model chose the key's category. A finding counts when its quote overlaps a planted bug's lines. Over several runs it reports the spread and, for each bug, "found in k of N runs", because the same agent finds different bugs from run to run.

Replaying is the default. A recording is a scrubbed copy of a live run (no paths, ids or thinking); replay runs the real tools again and fails if the sample, the tools or the prompt have changed since, so the recording can't silently measure a different agent. CI replays every committed recording and pins its scores. Each eval writes `runs/<UTC yyyymmdd-HHMM>-eval/` with `eval.json` and `eval.md`, which lists every near miss and unlisted finding for review.

## Sample repos
`samples/loans/repo/` is a small lending-library service with 10 deliberately planted bugs and 3 decoys (code that looks wrong but isn't). Its answer key, `samples/loans/answer_key.toml`, sits beside the repo rather than inside it, so the agent's sandboxed tools can't read it. A bug may list `also` locations where reporting it is just as correct (B06 shows up in its caller). `samples/invoicing/repo/` is a C# (.NET 10) invoicing service with 10 planted bugs and 3 decoys. Half the bugs are textbook .NET problems (SQL built by interpolation, `System.Random` for security tokens, an undisposed reader, an empty `catch`, `async void`); half are quiet breaches of the billing rules written in its README (VAT on the undiscounted net, banker's rounding, a December date crash, a payment check against the total instead of the balance, a test that can't fail). The key marks each bug `textbook` or `subtle`, and the eval reports recall for each.

`samples/rooms/repo/` is a C# meeting-room booking service whose README states no rules at all. Each of its seven subtle bugs breaks a rule the code itself implies: a half-open `Booking.Overlaps` and a test allowing back-to-back bookings, a constant called `FreeNoticeHours = 48`, parameters named `...Utc`. Each of its three decoys uses the same pattern as a bug (`<=`, `.Hours`, local time) somewhere it's right, so pattern-matching alone gets punished.

Beside each C# sample, outside what the agent can see, `proofs/` holds one test per planted bug that asserts the wrong behaviour: it passes while the bug is there, and fails if someone fixes it.

For every sample, the tests check that the key still points at the right lines, that the key can't be reached through the tools, that nothing in the code hints at a bug, and that the sample's own test suite passes despite the bugs (`dotnet test` for the C# one).

## Checks
```
uv run pytest                # tests
uv run ruff check            # lint
uv run ruff format --check   # formatting (drop --check to fix)
uv run pyright               # type checking, strict
```
CI runs all four on every push to `main` and every pull request.

## How this is built
Spec-driven, with a human approval gate: plan → spec → review → build → report → hand off (`docs/PLAYBOOK.md`). Claude Code is the lead engineer; every spec is approved by me before it is built.
