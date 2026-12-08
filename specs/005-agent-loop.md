# 005: The agent, on the Claude Agent SDK, and `auditor scan`
Status: Built (2026-12-08); see reports/005-agent-loop-report.md. Approved 2026-12-03. Q1–Q5: recommendations accepted (Haiku default, gutter line numbers, report_findings tool, API-key guard, effort medium). Revised 2026-12-03: no API key and no extra spend, so it runs on the Claude Agent SDK under my Claude Code login.

## Goal
Build the agent. It explores a repository using only the three read-only tools from spec 002, reports findings through a `report_findings` tool, and passes them through the spec 003 checker. `auditor scan <path>` runs it, with caps on turns and usage, and reports tokens and (estimated) cost on every run.

It runs on the **Claude Agent SDK**, through my existing Claude Code login (Claude Pro). There's no API key, and nothing is spent beyond the subscription I already pay for. That replaces two earlier decisions: ADR-002 (a paid API with a spend cap) and ADR-003 (a hand-written loop first). The new ADR-010 records why.

This spec also makes the first live run: one scan of `samples/loans/repo`, with my approval.

## Why the change (for ADR-010)
- **I don't want an API key or any spend beyond my Claude Pro subscription.** The Agent SDK runs the Claude Code CLI, which is bundled with the package. That CLI uses whatever Claude Code is logged in with, so runs count against my Pro usage limits instead of a bill.
- **Anthropic's docs say third-party developers must not *offer* claude.ai login in products built on the SDK.** This is a personal tool, run by me on my own login. So:
  - the public README won't present a subscription as the way to run it;
  - the README says it authenticates however the user's Claude Code is set up, and points anyone else to an API key, as Anthropic's terms ask.
- **What's lost:** the hand-written Messages API loop (ADR-003's "learn how agents work" goal). The SDK owns the loop. That lesson moves to PLAN "Later / maybe", for if API access ever makes sense. The old 009 (rebuild on the Agent SDK and compare) is now this spec.
- **What stays exactly as it was:** the sandboxed tools (ADR-004), "the model writes, a dumb check reads" (ADR-005, ADR-008), and tests that never call a model (ADR-006). The eval (006) and the samples are unaffected.

## Scope
- **`src/auditor/agent/`:**
  - **`tools.py`:** the four tools as SDK tools. They're thin wrappers over `auditor.tools`, formatted for the model.
  - **`prompts.py`:** the system prompt.
  - **`options.py`:** builds `ClaudeAgentOptions` (the isolation rules below).
  - **`run.py`:** `run_scan(...) -> ScanResult`. It runs the query, collects the messages, and applies the checker.
- **`ScanResult`** in `findings.py`. It moved here from 003, per ADR-008.
- **`auditor scan`,** which writes `runs/<timestamp>-<repo>/` (gitignored).
- **The dependency** `claude-agent-sdk`.
- **ADR-010,** plus the matching edits to `docs/PLAN.md` (§4 Models and cost, the 005 and 009 rows, "Later / maybe"), `CLAUDE.md` (the ask-before list) and the README.

## Out of scope
- Scoring against the answer key, and recordings replayed in CI (006). This spec saves each run's messages so 006 can build on them, but no test replays them.
- Model or setting comparisons (008).
- Telling the model why a finding was dropped and letting it retry (008).
- A hand-written Messages API loop. It goes to "Later / maybe".

## Design

### Isolation: the agent sees only our tools and the target repo
Built in `options.py` and pinned by tests:

| Option | Value | Why |
|---|---|---|
| `tools` | `[]` | Removes every built-in Claude Code tool (Read, Bash, Edit, Grep, WebFetch…). Only our MCP tools remain (ADR-004, P5). |
| `mcp_servers` | `{"auditor": <in-process server with the 4 tools>}` | Our sandboxed tools, served from inside this process. No separate server is running. |
| `allowed_tools` | `mcp__auditor__list_files`, `…read_file`, `…grep`, `…report_findings` | Our tools run without asking. |
| `permission_mode` | `"dontAsk"` | Anything not allowed is denied, with no prompt. |
| `setting_sources` | `[]` | Ignores my user, project and local settings: CLAUDE.md, hooks (including my RTK hook) and plugins. A scan must not inherit how *I* use Claude Code. |
| `cwd` | the target root | Belt and braces; the tools don't use it. |
| `system_prompt` | our prompt only, no Claude Code preset | The agent is an auditor, not a coding assistant. |
| `model` | `claude-haiku-5-5` by default (Q1) | |
| `effort` | `medium` by default | |
| `max_turns` | 40 by default | |
| `max_budget_usd` | 0.50 by default | See "Caps". |

- **Each tool handler** is an `async def` that calls the existing synchronous function from `auditor.tools` with a `RepoRoot` bound when the server is built.
- **Results go back as text,** `{"content": [{"type": "text", "text": ...}]}`.
- **A `ToolError` comes back as `is_error: True`** with its message, which never contains an absolute path.
- **Tool output** is formatted as in the earlier draft:
  - `read_file` shows the line number in a gutter, `  81 | code` (Q2), under a header like `loans/lending.py, lines 79-83 of 125`;
  - `list_files` prints one path per line, then "(showing N of M)";
  - `grep` prints `path:line: text`.

### Reporting findings
`report_findings({"findings": [...]})` is a fourth tool. Its schema wraps `Finding.model_json_schema()` from the 003 snapshot. The handler:
- stores the raw `findings` list for the checker, without validating it here;
- replies "Recorded N findings. You're done; stop now."

The prompt says to call it once, at the end. If the model calls it more than once, the last call wins and the extra calls are counted.

This uses a tool rather than the SDK's `output_format` JSON-schema option (Q3). With `output_format`, the SDK retries until the output is valid, which would hide how often the model produces malformed findings. Spec 003 drops those one at a time, and the eval counts them.

### The run (`run.py`)
1. **Before starting,** check that `ANTHROPIC_API_KEY` isn't set. If it is, the SDK would bill that key, which is exactly the spend I don't want. A set key stops the run with exit 1, unless `--allow-api-key` is passed. This puts "no extra spend" in code, not just in a habit.
2. **Run `query(prompt="Audit this repository.", options=...)`.** The prompt contains no path and nothing about samples or answer keys (spec 004, Q4).
3. **Collect every message,** for `messages.jsonl`. Count the tool calls per tool from the `AssistantMessage` tool-use blocks.
4. **From the final `ResultMessage`,** take:
   - `subtype`, `num_turns`, `duration_ms` and `usage`;
   - `total_cost_usd` (the SDK's estimate);
   - `model_usage`, `stop_reason` and `is_error`.
5. **Set the status:**

   | Outcome | Status |
   |---|---|
   | `success` and `report_findings` was called | `completed` |
   | `success`, no report | `no_report` |
   | `error_max_turns` | `turn_cap` |
   | `error_max_budget_usd` | `budget_cap` |
   | `stop_reason == "refusal"` | `refused` |
   | anything else | `error`, with a one-line detail |
6. **Run `checker.check(root, raw_findings)`** (P3). It runs on whatever was reported, even when a cap ended the run.

The SDK is async, so `run_scan` is `async`. The CLI calls it with `anyio.run`, and anyio arrives as one of the SDK's dependencies.

### Caps (P4)
- **`max_turns`.** The SDK stops the run at this many turns.
- **`max_budget_usd`.** The SDK stops when its *client-side* cost estimate reaches this. On my subscription, that estimate isn't a charge. It's the closest measure of how much of my Pro allowance a run uses, so it works as a usage cap.
  - The SDK says the estimate can go past the cap by one turn, so the default leaves headroom ($0.50 notional; a typical Haiku scan should be a few cents).
  - The earlier draft's "never pass the cap" guard isn't possible here, because the SDK owns the loop. I'm accepting that for a cap on notional money.
- **The run summary always prints turns, tokens and the estimated cost,** marked "(estimate; no charge on a subscription)".

### Model choice under Pro (Q1)
- **The default is `claude-haiku-5-5`:** the lightest on my usage limits, and ADR-002's "start cheapest" carried over.
- **`--model sonnet`** maps to `claude-sonnet-5-5`; a full model ID is also accepted.
- **If my plan can't use the requested model,** the run fails with the SDK's error, and the message suggests trying the other one.

### `ScanResult` (`findings.py`)
A frozen pydantic model:
- `check` (`CheckResult`);
- `status` and `status_detail`;
- `model` and `effort`;
- `turns` and `duration_s`;
- `usage`: input, output, cache-read and cache-write tokens;
- `estimated_cost_usd`;
- `tool_calls`: a count per tool;
- `report_calls`;
- `started_at`.

### CLI: `auditor scan PATH`
```
auditor scan PATH [--model haiku|sonnet|<id>] [--effort low|medium|high]
                  [--max-turns 40] [--max-budget 0.50] [--out runs] [--json]
                  [--allow-api-key]
```
- **Progress:** one line per tool call on stderr.
- **Summary:**
  ```
  completed in 14 turns, 1m 52s
  tokens: 182,340 in (141,200 cached), 9,810 out   est. cost $0.02 (no charge on a subscription)
  findings: 9 kept, 2 dropped   report: runs/20261203-2140-loans/report.md
  ```
- **Writes to `runs/<UTC yyyymmdd-HHMM>-<repo folder>/`:**
  - `result.json` (the `ScanResult`);
  - `report.md`: kept findings by severity, dropped findings with their reasons, and the numbers;
  - `messages.jsonl`: every SDK message, serialised.
- **Exit codes:**
  - 0 when the run completes;
  - 2 when it ends on a cap or `no_report` (the files are still written);
  - 1 for a bad path, an API key that's set, not being logged in, or an SDK error.

### Testing seam (D3, D6)
- `run_scan` takes a `query` function, defaulting to the SDK's `query`.
- Tests pass a fake: an async generator that yields scripted `AssistantMessage`/`ResultMessage` objects. It can also call the tool handlers, to simulate the model using the tools.
- The tool handlers are plain async functions and are tested directly.
- No test starts the Claude Code CLI or reaches the network (P2). A test fails if the real `query` is called.

## New dependencies needing approval
| Package | Version | Licence | Why |
|---|---|---|---|
| `claude-agent-sdk` | latest at build time (0.2.189 on PyPI today) | MIT (PyPI metadata; re-checked from the installed package, D7). PyPI also says use is governed by Anthropic's Commercial Terms of Service. | Runs the agent through Claude Code, with custom in-process tools. It bundles the Claude Code CLI, so nothing else needs installing on Windows x64. |

It brings in anyio, jsonschema, mcp (the Model Context Protocol library) and sniffio. The build lists their licences in the report. There's no `anthropic` package and no API key.

## Live use and cost
**What:**
- one `auditor scan samples/loans/repo` on `claude-haiku-5-5`, at effort `medium`, with `--max-budget 0.25`;
- through my logged-in Claude Code;
- run by hand, after approval, with `ANTHROPIC_API_KEY` unset (the run checks this).

**Cost:** **no extra money.** It uses part of my Claude Pro usage allowance. The SDK's notional estimate for a run like this is about $0.01–0.04. The sample is about 450 lines, so I expect 10–20 turns and a few hundred thousand input tokens, mostly cached.

**Pro limits:** one scan should be a small slice of a usage window. Later, 006 and 008 need several runs, so those specs will say how many and spread them out.

## Acceptance criteria
- [ ] **The options are isolated.** `options.py` builds options with:
  - `tools=[]`, `setting_sources=[]` and `permission_mode="dontAsk"`;
  - `allowed_tools` equal to exactly the four `mcp__auditor__*` names;
  - our system prompt, with no preset;
  - the model, effort, `max_turns` and `max_budget_usd` from the CLI options.

  A test pins each one.
- [ ] **The tool handlers:**
  - return the formats above (pinned);
  - turn `ToolError` into `is_error: True` with no absolute path;
  - can't reach `../answer_key.toml` from `samples/loans/repo`;
  - and `report_findings` stores the raw list and counts calls.
- [ ] **The report schema matches.** `report_findings`'s schema contains `Finding.model_json_schema()` and matches the 003 snapshot.
- [ ] **`run_scan` with a fake `query` maps every outcome:**
  - `completed` (the findings are checked, so some are kept and some dropped);
  - `no_report`;
  - `turn_cap`;
  - `budget_cap`;
  - `refused`;
  - `error`.

  The totals are taken from the scripted `ResultMessage`.
- [ ] **The prompt and first message** contain no absolute path, and none of "sample", "planted" or "answer".
- [ ] **A set key stops the run.** With `ANTHROPIC_API_KEY` set, `auditor scan` exits with 1 before the query starts, unless `--allow-api-key` is given. A test covers both.
- [ ] **`auditor scan` with a fake `query`:**
  - writes `result.json` (parses back into a `ScanResult`), `report.md` and `messages.jsonl`;
  - prints the summary, with the estimate marked as such;
  - exits with 0, 2 or 1 as above.
- [ ] **No test starts the CLI or reaches the network.** A test fails if the SDK's real `query` is called.
- [ ] **The docs are updated:** ADR-010, and the PLAN §4/§5 and "Later / maybe" edits. CLAUDE.md's ask-before line becomes: "Any live model run, or anything that uses my Claude usage or costs money. Say roughly how much first."
- [ ] **All checks pass.** `ruff check`, `ruff format --check`, `pyright` (strict) and `pytest` pass locally and in CI.
- [ ] **The live run is recorded** in the report, after approval:
  - status, turns, tokens, the estimate and duration;
  - kept and dropped findings;
  - which planted bugs it seems to have found, by eye (scoring is 006).

## Test plan
- **Unit tests** for `options.py`, the tool handlers (using the `repo` fixture and `samples/loans/repo`), the prompt, and status mapping.
- **Run tests** with a fake `query`: scripted message sequences built from the SDK's own message dataclasses.
- **CLI tests** with typer's `CliRunner`, and the fake `query` injected.
- The tests are async. Use `anyio`'s pytest plugin, which comes with anyio (no new package), or wrap each test in `anyio.run`; the build picks the simpler of the two and says which.

## Risks and open questions
1. **Q1: The default model.** Options: (a) Haiku 5.5; (b) Sonnet 5.5. **Recommend (a).** It's the lightest on Pro limits. If Haiku isn't available to Claude Code on my plan, the first run will say so, and the default becomes Sonnet as a recorded deviation.
2. **Q2: How `read_file` shows line numbers.** Options: (a) a `  81 | code` gutter, with the prompt saying never to copy it; (b) JSON; (c) no numbers. **Recommend (a)**, unchanged from the first draft. The checker drops quotes that include the gutter, and 006 can count them.
3. **Q3: How findings come back.** Options: (a) a `report_findings` tool, validated by us; (b) the SDK's `output_format` JSON schema. **Recommend (a).** (b) makes the SDK retry until the output is valid, which hides malformed findings. Spec 003 deliberately drops and counts those. Revisit in 008.
4. **Q4: The API-key guard.** Options: (a) refuse to run when `ANTHROPIC_API_KEY` is set, unless `--allow-api-key`; (b) no check. **Recommend (a).** A stray key in the environment would quietly turn "no extra spend" into a bill, and the guard costs a few lines.
5. **Q5: Effort.** The default is `medium`. `--effort` exists for 008.
6. **Risk: the terms.** Anthropic's note is about *offering* claude.ai login in products. I'm running a personal tool on my own login, and the README won't present subscription login as the way to run it. If I want to share the tool for others to run, they use an API key, per the terms. I've accepted this (decision 2026-12-03).
7. **Risk: Pro limits.** A scan uses part of my Pro allowance. If a run hits a usage limit, the SDK errors, and the run ends with `error` and the SDK's message. Mitigations: Haiku by default, `--max-budget`, and the eval specs spreading out their runs.
8. **Risk: the SDK owns the loop.** There's less control than with a hand-written loop. Caps can be overshot by a turn, and context handling is the SDK's. That's acceptable for this project's goal, which is the checker and the eval. The hand-written loop lesson is on the backlog.
9. **Risk: the SDK is pre-1.0 (0.2.x), and its API may change.** The version is pinned in `uv.lock`, and SDK use is kept to `options.py` and `run.py`.
10. **Risk: CLI-subprocess behaviour on Windows.** The SDK starts the bundled CLI. If that misbehaves on this machine (for example, Windows Application Control blocking a new binary, as it blocks fresh .NET builds), the live run is where it shows. The fallback is pointing `cli_path` at my installed Claude Code.
