# Report: 005 The agent, on the Claude Agent SDK, and `auditor scan`
Date: 2026-12-08

## Summary
The agent exists. `auditor scan PATH` runs it on the Claude Agent SDK, through my logged-in Claude Code, with no API key and nothing spent beyond the Pro subscription. It explores the repo with only our three sandboxed read-only tools and hands in its findings through a fourth tool, `report_findings`. The spec 003 checker then decides what to keep.

Every run writes `result.json`, `report.md` and `messages.jsonl` under `runs/`, and prints turns, tokens and the SDK's estimated cost, labelled as an estimate.

There are now 253 tests (73 new). None of them starts Claude Code: a scripted fake built from the SDK's own message classes stands in for `query()`, and an autouse guard fails any test that reaches the real one. I broke the code on purpose 16 ways, and the tests caught 15. The 16th turned out to be an equivalent mutant; see Review findings.

**The live run is still to come, and needs your approval.** See "Live run" below.

## Added
- **`src/auditor/agent/`:**
  - **`tools.py`:** `AuditTools`, the four tools as in-process SDK MCP tools bound to one `RepoRoot`. It also has the pinned output formats (`  81 | code` gutter), `report_findings_schema()`, and `qualified()` / `short_name()`.
  - **`options.py`:** `ScanSettings`, `resolve_model`, and `build_options` (the isolation table from the spec).
  - **`prompts.py`:** `SYSTEM_PROMPT` and `USER_PROMPT`.
  - **`run.py`:** `run_scan(...) -> ScanRun`, the `QueryFn` seam, `sdk_query_fn`, `api_key_variables`, and the status mapping.
- **`src/auditor/reporting.py`:** `run_folder`, `write_run`, `summary_lines` and `render_report`.
- **`findings.py`:** `ScanStatus`, `TokenUsage` and `ScanResult`.
- **`cli.py`: `auditor scan`.** It has the options from the spec, the API-key guard, progress on stderr, the run files, and exit codes 0, 2 and 1. A module-level `scan_query` is the seam the tests replace.
- **Tests:**
  - `tests/agent/fakes.py` holds `FakeQuery`, `Call`, `result_message` and `loans_finding`.
  - `tests/agent/test_options.py` covers isolation, models, and a prompt that gives nothing away.
  - `tests/agent/test_tools.py` covers the formats, errors, the out-of-reach answer key, `report_findings`, and the schema.
  - `tests/agent/test_run.py` covers every status, the totals, rejections, and the guard.
  - `tests/test_cli_scan.py` covers the files, the summary, stderr, `--json`, the options, the exit codes, and the API-key guard.
  - `tests/conftest.py` gains the `anyio_backend` fixture and the autouse `no_real_model` guard.
- **ADR-010:** the Agent SDK on my Claude Code login. It supersedes ADR-002 and ADR-003.
- **Dependency:** `claude-agent-sdk` 0.2.189, MIT.

### Dependency licences (D7)
I walked `importlib.metadata` from `claude-agent-sdk`, so these are the versions that actually installed. Every licence is permissive:

| Package | Version | Licence |
|---|---|---|
| claude-agent-sdk | 0.2.189 | MIT |
| anyio | 4.16.0 | MIT |
| mcp, mcp-types | 2.3.0 | MIT |
| jsonschema | 4.26.0 | MIT |
| jsonschema-specifications, referencing | 2025.9.1, 0.37.0 | MIT |
| rpds-py, attrs | 2026.9.1, 26.1.0 | MIT |
| httpx2, httpcore2 | 2.17.1 | BSD-3-Clause |
| h11, truststore, pyjwt | 0.16.0, 0.10.5, 2.15.1 | MIT |
| idna | 3.20 | BSD-3-Clause |
| starlette, sse-starlette, uvicorn | 1.10.0, 3.7.1, 0.55.0 | BSD-3-Clause |
| python-multipart | 0.0.34 | Apache-2.0 |
| opentelemetry-api | 1.45.3 | Apache-2.0 |
| sniffio | 1.3.1 | MIT OR Apache-2.0 |
| pywin32 (Windows only) | 312 | PSF |
| typing-extensions | 4.16.0 | PSF-2.0 |
| pydantic, pydantic-core, annotated-types, typing-inspection, click | (already present) | MIT / BSD-3-Clause |

The `mcp` package pulls in a web stack (starlette, uvicorn) for its server transports. We only use the in-process SDK server, so none of that ever listens on a port.

## Changed
- **`docs/PLAN.md`:**
  - §3: model access is now the Agent SDK.
  - §4 is rewritten: no key, no spend, and the estimate is a usage measure.
  - §5: 005 is retitled, and 009 is retired.
  - "Later / maybe": the hand-written Messages API loop is added, and prompt caching is removed, because the SDK and Claude Code cache automatically.
- **`CLAUDE.md`:**
  - The ask-before line now reads, word for word from the spec: "Any live model run, or anything that uses my Claude usage or costs money. Say roughly how much first."
  - The Commands section gains `auditor scan`, marked as a live run.
- **`README.md`:** the status line, the prerequisites, and a new "Scan a repository" section, including authentication. The README points other people to an API key.
- **`docs/APPLICATION_ARCHITECTURE.md`:** the components, the scan data flow, `ScanResult`, the external dependencies, the configuration, and a new "Agent" section.

## Deviations from spec
1. **Malformed reports are counted per call, not per finding. Needs approval; you chose the strict schema on 2026-12-08.**
   - The SDK checks every tool call's arguments against the tool's JSON schema (`jsonschema.validate` in `create_sdk_mcp_server`) before our handler runs. One malformed finding therefore rejects the whole `report_findings` call with "Input validation error", and the model resubmits.
   - Q3's intent was to count malformed findings one at a time. Instead, `ScanResult.report_rejections` counts rejected report calls, read from the error `ToolResultBlock`s.
   - Our `Finding` validation and the checker still run on whatever was accepted, so P3 holds.
   - The alternative was a loose `items: object` schema, which would keep per-finding counts but hide the structure from the model.
2. **`ScanResult` has `tool_errors` and `report_rejections`, and no separate `report_calls`.** `tool_calls["report_findings"]` already holds the number of report calls, so a separate field would duplicate it.
3. **The API-key guard also checks `ANTHROPIC_AUTH_TOKEN`.** Claude Code bills that variable too, so leaving it out would leave a gap in the guard.
4. **A refusal exits with 2.** The spec only lists exit codes for completed runs, caps and `no_report`, and errors. A refusal is a run that ended normally without a full report, so it sits with the caps: the files are written, and the code is 2.
5. **Async tests use anyio's pytest plugin.** The spec left the choice open. I used `@pytest.mark.anyio` plus an `anyio_backend` fixture returning "asyncio". The plugin ships with anyio, so there's no new package.
6. **On an `error` status, the CLI prints a hint when the detail mentions the model:** "try --model haiku or sonnet". This is from the spec's Q1 note. It's a simple text match on the SDK's message; the live run will show whether that message really says "model".

## Acceptance criteria
- [x] **The options are isolated:** `tools=[]`, `setting_sources=[]`, `dontAsk`, exactly the four `allowed_tools`, our prompt with no preset, and model, effort, turns and budget from the settings. Proved by `test_options_isolate_the_agent` and `test_our_tools_are_the_only_mcp_server`. The CLI test `test_options_reach_the_agent` checks they're passed through from the CLI.
- [x] **The tool handlers:**
  - the formats are pinned (`test_read_file_shows_line_numbers_in_a_gutter`, `…right_aligns_the_gutter`, `…says_where_a_long_read_was_cut`, `test_list_files_*`, `test_grep_prints_path_line_and_text`);
  - a `ToolError` comes back as `is_error` with no absolute path (`test_tool_errors_come_back_as_errors_without_an_absolute_path`, 4 cases);
  - `../answer_key.toml` is out of reach through all three tools (`test_the_loans_answer_key_is_out_of_reach`, `test_grep_across_the_loans_repo_never_finds_the_key`);
  - `report_findings` stores the raw list and counts calls, and the last call wins (`test_report_findings_stores_the_raw_list_and_counts_calls`).
- [x] **The report schema matches.** It wraps the 003 snapshot exactly (`test_report_schema_wraps_the_snapshotted_finding_schema`). A good report passes and 7 bad shapes fail under `jsonschema.validate` (`test_a_good_report_passes_the_schema`, `test_a_bad_report_fails_the_schema`).
- [x] **`run_scan` maps every outcome:**
  - `completed`, with 1 finding kept and 2 dropped (`evidence_not_found` and `invalid`): `test_a_completed_run_is_checked_and_totalled`;
  - `no_report`, `turn_cap` (the checker still runs), `budget_cap`, `refused` and `error`;
  - an SDK exception with no result;
  - an error result followed by the SDK raising;
  - the stream ending without a result.

  The totals come from the scripted `ResultMessage`.
- [x] **The prompt and first message give nothing away.** They contain no absolute path and none of "sample", "planted" or "answer"; the tool descriptions are checked too (`test_the_prompt_and_tools_give_nothing_away`, `test_the_prompt_holds_no_path`). The first message actually sent is `USER_PROMPT` (`test_the_agent_gets_our_prompt_and_options`).
- [x] **A set key stops the run.** With either key variable set, the scan exits 1 before the query starts, writes no files and never echoes the key (`test_a_set_key_stops_the_scan_before_it_starts`). `--allow-api-key` lets it run (`test_allow_api_key_lets_it_run`).
- [x] **`auditor scan` with a fake query:**
  - `result.json` parses back into a `ScanResult`, and `report.md` and `messages.jsonl` are written (`test_a_completed_scan_writes_the_run_and_exits_0`);
  - the summary marks the cost as an estimate (`test_the_summary_marks_the_cost_as_an_estimate`);
  - the exit codes are 0, 2 (no_report, turn_cap, budget_cap and refused) and 1 (an SDK error or a bad path).
- [x] **No test starts the CLI or reaches the network.** The autouse `no_real_model` fixture replaces `claude_agent_sdk.query`, `auditor.agent.run.sdk_query` and `ClaudeSDKClient` with `pytest.fail`. `test_the_real_query_is_never_reached_in_tests` proves the guard fires on the default path, and `test_the_cli_uses_the_real_sdk_by_default` pins the seam.
- [x] **The docs are updated:** ADR-010, PLAN §3, §4, §5 and "Later / maybe", the CLAUDE.md ask-before line, the README, and the architecture doc.
- [x] **All checks pass locally:** ruff check, ruff format --check, pyright strict (0 errors), and pytest (253 passed, 5 skipped, the Windows symlink tests). CI runs on the PR.
- [ ] **The live run is recorded.** This is waiting for your approval.

## Review findings
Checked against `REVIEW_CHECKLIST.md`:
- **Breaking it on purpose.** I made 16 mutations, one at a time, each against the new tests. The results:

  | Break | Tests failed |
  |---|---|
  | `setting_sources=[]` removed | 1 |
  | `tools=[]` removed | 1 |
  | `bypassPermissions` instead of `dontAsk` | 1 |
  | budget not passed | 3 |
  | gutter changed | 3 |
  | report calls not counted | 2 |
  | tool errors not flagged | 8 |
  | rejections not counted | 1 |
  | refusal unmapped | 2 |
  | budget cap unmapped | 2 |
  | cache reads lost | 2 |
  | API-key guard off | 2 |
  | caps exit 0 | 4 |
  | estimate unlabelled | 1 |
  | prompt names the sample | 2 |
  | **exception detail always set** | **0** |

  The last one is equivalent: `_status` reads the exception's text only when no result arrived, so setting it every time changes nothing. I deliberately didn't mutate the real-query guard itself, because disabling it would have started Claude Code for real.
- **Mistakes in my own first draft of the tests:**
  - The "no path in the prompt" test checked for the root folder's name, which is `repo`, an ordinary word in the prompt. It now checks for the sample's name, `loans`.
  - A pyright error on a TypedDict key that isn't required.

  Both were test bugs, not code bugs.
- **P2:** no test reaches the SDK (the guard above). CI has no key and no Claude Code login.
- **P3:** whatever `report_findings` stores goes through `checker.check`, which validates each item as a `Finding` and then verifies its quote, even when a cap ended the run.
- **P4, O1:** every run prints and saves turns, tokens (input, output, cache read and cache write), the estimated cost, the model, the effort and the duration. The caps are the SDK's, and it can overshoot by one turn (ADR-010).
- **P5, ADR-004:** the agent gets only our four tools. Built-in tools are off (`tools=[]`), and anything not allowed is denied (`dontAsk`). `report_findings` only stores data in memory.
- **P1:** every tool goes through `RepoRoot`. The answer key is unreachable through all three tools (tested on the real sample).
- **D3, D6:** the query is passed in (`QueryFn`); the CLI's `scan_query` is the one module-level seam, documented as test-only.
- **D5:** a set API key and not being logged in both stop the run with a clear message and exit 1.
- **D7:** all licences are permissive (table above).
- **S7, O2:** the key's value is never printed (tested). `runs/` is gitignored. `messages.jsonl` includes the SDK's init metadata, which holds the absolute working directory; see Risks.
- **S10:** I haven't run a vulnerability scan; the project has no tool for one yet. The SDK is the latest release.

## Risks
- **Committed recordings (006) will need scrubbing.** `messages.jsonl` holds everything the SDK yields, including its init `SystemMessage` (absolute `cwd`, session id, tool list). That's fine in the gitignored `runs/`, but spec 006 should strip or rewrite those fields before a recording is committed to `tests/recordings/`.
- **The SDK is pre-1.0.** The version is pinned in `uv.lock`, and SDK use is kept to `agent/`. The fakes use the SDK's own dataclasses, so a renamed field breaks the tests rather than passing silently.
- **Rejection counting relies on a string.** "Input validation error" is what the SDK 0.2.189 server returns. If the wording changes, `report_rejections` will read 0 without failing. The live run will show the real message.
- **The model hint on errors is a text heuristic** (deviation 6). At worst it misses or shows an unhelpful hint.
- **Pro usage limits.** A scan that hits a limit ends as `error` with the SDK's message.
- **A Windows binary block** (spec Risk 10) is still untested until the live run.

## Live run (waiting for approval)
**The command:**
```
uv run auditor scan samples/loans/repo --max-budget 0.25
```
It runs on `claude-haiku-5-5` at effort `medium`, with `ANTHROPIC_API_KEY` and `ANTHROPIC_AUTH_TOKEN` unset (checked; the guard enforces it).

**The cost:** no money. It uses a small slice of my Pro allowance. The SDK's notional estimate for a run like this is about $0.01–0.04, and it's capped at $0.25.

**To record afterwards:** status, turns, tokens, the estimate and duration; kept and dropped findings; and which planted bugs it seems to have found, by eye.

## Decisions needing approval
1. **Deviation 1:** count rejected `report_findings` calls rather than individual malformed findings (the strict schema). You chose this on 2026-12-08; please confirm it for the record.
2. **Deviations 2 to 6.** **Recommend accepting them all.** They're small, and each one closes a gap (the second key variable) or fills in something the spec left open (refusal's exit code, the test plugin).
3. **The live run above.**

## How to see it working
```
uv run auditor scan --help
uv run pytest tests/agent tests/test_cli_scan.py -v     # the agent and the CLI, with the scripted fake
uv run auditor scan samples/loans/repo                  # LIVE: uses your Claude Code login (ask first)
```
To see the guard work, set `ANTHROPIC_API_KEY=x` and run the scan: it exits 1 straight away.

## Python notes
- **`async def` / `await` / `async for`.** These are like C#'s `async Task` / `await` / `await foreach`. An `async def` containing `yield` is an **async generator**, Python's `IAsyncEnumerable<T>`. `FakeQuery.__call__` is one, which is how a class instance can pose as the SDK's `query` function.
- **`anyio.run(go)`** starts an event loop for one call from synchronous code. It's the CLI's equivalent of C#'s `GetAwaiter().GetResult()` at the top of a console app, but without the deadlock risk, because there's no synchronisation context. anyio sits over asyncio (and trio); the SDK uses it, so we do too.
- **`@pytest.mark.anyio` plus an `anyio_backend` fixture** let a test be `async def`. It's like xUnit's support for `async Task` tests, except pytest needs a plugin to run the event loop.
- **`monkeypatch.setattr(module, "name", fake)`** swaps a module-level name for one test, and restores it afterwards. There's no clean C# equivalent: it's like replacing a static, with automatic cleanup. That's why the code reads `scan_query` from the module at call time rather than binding it at import time.
- **`@pytest.fixture(autouse=True)`** runs for every test without being requested. It's like an xUnit collection fixture that every test class gets for free. The real-query guard uses it.
- **`Callable[[str, ClaudeAgentOptions, AuditTools], AsyncIterator[Message]]`** is a type alias for a function signature, like a C# delegate type (`Func<string, Options, Tools, IAsyncEnumerable<Message>>`). Any function or object with a matching `__call__` fits; no interface needs declaring.
- **`collections.Counter`** is a dict that defaults missing keys to 0: `calls[name] += 1` just works. It's a `Dictionary<string, int>` with `GetValueOrDefault` built in.
- **`dataclasses.asdict(message)`** turns any dataclass, nested ones included, into plain dicts for JSON. It's roughly `JsonSerializer.Serialize` on a record. `json.dumps(..., default=str)` is the fallback for anything else.
- **`cast(Callable[...], jsonschema.validate)` with a `pyright: ignore` on the import.** jsonschema has no type information (`py.typed`), so strict pyright treats it as Unknown. Casting once at the edge keeps the rest typed. It's like wrapping an untyped `dynamic` API in a typed adapter.
- **Typer infers `Literal["low", "medium", "high"]`** as a choice option, so `--effort extreme` fails with a usage error. It's like binding to an enum in System.CommandLine.
