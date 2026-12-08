# Report: 005 The agent, on the Claude Agent SDK, and `auditor scan`
Date: 2026-12-08

## Summary
The agent exists. `auditor scan PATH` runs it on the Claude Agent SDK, through my logged-in Claude Code, with no API key and nothing spent beyond the Pro subscription. It explores the repo with only our three sandboxed read-only tools and hands in its findings through a fourth tool, `report_findings`. The spec 003 checker then decides what to keep.

Every run writes `result.json`, `report.md` and `messages.jsonl` under `runs/`, and prints turns, tokens and the SDK's estimated cost, labelled as an estimate.

There are now 253 tests (73 new). None of them starts Claude Code: a scripted fake built from the SDK's own message classes stands in for `query()`, and an autouse guard fails any test that reaches the real one. I broke the code on purpose 16 ways, and the tests caught 15. The 16th turned out to be an equivalent mutant; see Review findings.

**Two live runs were made, both approved:**
- **Run 1** completed in 12 turns and 26 seconds, at an estimated $0.0066. The checker kept 9 findings and dropped none. Against the answer key: 7 clear hits, 2 near misses and 1 miss, with no decoys flagged. It also showed my claude.ai connectors loading into the agent's session (R1).
- **Run 2,** after the fix for R1, confirmed the connectors are gone. Its findings differed from run 1's: it found the resource leak this time and missed the off-by-one.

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
6. **On an `error` status, the CLI prints a hint when the detail mentions the model:** "try --model haiku or sonnet". This is from the spec's Q1 note. It's a simple text match on the SDK's message. Neither live run hit an error, so it's still unchecked against a real one.
7. **Three isolation options beyond the spec's table:** `strict_mcp_config=True`, `env={"ENABLE_CLAUDEAI_MCP_SERVERS": "false"}` and `skills=[]`. The first live run showed `setting_sources=[]` alone still loads my account's claude.ai connectors. This fix keeps the spec's promise rather than changing it. You approved it on 2026-12-08, and run 2 verified it (see R1).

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
- [x] **The live run is recorded,** with two runs: status, turns, tokens, the estimate and duration; kept and dropped findings; and the planted bugs found, by eye. See "Live runs".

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
- **Rejection counting relies on a string.** "Input validation error" is what the SDK 0.2.189 server returns. If the wording changes, `report_rejections` will read 0 without failing. Neither live run had a rejection, so the real message is still unconfirmed.
- **The model hint on errors is a text heuristic** (deviation 6). At worst it misses or shows an unhelpful hint.
- **Pro usage limits.** A scan that hits a limit ends as `error` with the SDK's message.
- **Windows binary block (spec Risk 10): didn't happen.** The bundled `claude.exe` ran without trouble.
- **Built-in Claude Code skills and plugins are still listed in the session's init metadata** (R1, run 2). They can't be called: there's no `Skill` tool, and only our four tools are allowed. Whether their names reach the model's context isn't visible from the transcript. If that ever matters, Claude Code's `--restricted` mode (seen in its help text) is worth evaluating in a later spec.
- **Run-to-run variance.** The two runs found different bugs (B01 against B07), so a single run is a weak measurement.

## Live runs (approved, 2026-12-08)
### Run 1
**The command:**
```
uv run auditor scan samples/loans/repo --max-budget 0.25
```
It ran on `claude-haiku-5-5` at effort `medium`, through my Claude Code login (`apiKeySource: none`, Claude Code 2.1.332), with no key variables set.

**The numbers:**

| | |
|---|---|
| Status | `completed`, exit 0 |
| Turns | 12 |
| Duration | 26.4 s |
| Tokens | 44,592 in: 8 uncached, 25,252 cache reads and 19,332 cache writes. 4,631 out. |
| Estimated cost | **$0.0066**, not a charge. That's under the spec's $0.01–0.04 guess, and 2.6% of the $0.25 cap. |
| Tool calls | `list_files` 1, `read_file` 9, `report_findings` 1. No `grep`. |
| Tool errors / report rejections | 0 / 0 |
| Findings | **9 reported, 9 kept, 0 dropped** |

The agent listed the files and read all nine non-config files once each, in one pass. It reported once, with every quote exact, so the checker had nothing to drop.

**Against the answer key, by eye** (scoring proper is 006):

| Key | Result | Finding |
|---|---|---|
| B01 fine off-by-one | **hit** | `lending.py:81` (bug, low) |
| B02 mutable default | **hit** | `models.py:18` (bug) |
| B03 SQL injection | **hit** | `catalogue.py:27` (security, high) |
| B04 unsalted MD5 | **hit** | `members.py:41` (security, high) |
| B05 bare except reports success | **hit** | `export.py:26` (error_handling, high) |
| B06 not-found turned into None | **near miss** | `lending.py:63`, filed as a *bug* in `renew_all`. The model saw the problem from the caller's side: it "ignores the return value and increments the count anyway". The 004 report predicted exactly this. |
| B07 file opened without `with` | **missed** | The export finding is about the bare `except`, and never mentions that `out.close()` is skipped when a write fails. |
| B08 check after `return` | **near miss on lines** | `lending.py:103`, dead_code. The evidence starts on the `return` (103) and runs through the dead check (104–105). The key's range is 104–105. |
| B09 test with no assertion | **hit** | `test_lending.py:57` |
| B10 `is not None` on a list | **hit** | `test_catalogue.py:27`, matched at 26 |
| Decoys D01–D03 | **none flagged** | |

That's 7 clear hits, 2 near misses and 1 miss, with no false positives and no decoys flagged. Both near misses are useful input for 006. B06 argues for a second entry or a looser match. B08 suggests 006 should match on the evidence's *span* overlapping the key's range, not just its first line.

**Two things the run showed about the SDK:**
- **The stream includes message types the fakes don't produce:** five `thinking_tokens` `SystemMessage`s and a `RateLimitEvent`. `run_scan` ignores them correctly, because it only reacts to assistant, user and result messages.
- **The init message lists more than our tools.** See review finding R1.

## Review finding R1, from the live run: claude.ai connectors and plugin skills still load
The init `SystemMessage` showed:
- `tools`: exactly our four, so the isolation the model sees held;
- `mcp_servers`: `auditor` (connected), plus my account's **claude.ai connectors**, "claude.ai Claude Docs" (pending) and "claude.ai Spotify" (needs-auth);
- `skills`, `slash_commands` and `agents` from my user-level Claude Code install.

None of these could be used. The model's tool list was our four, it called only those, and `dontAsk` denies anything not in `allowed_tools`. But `setting_sources=[]` doesn't stop claude.ai connectors loading. If one finishes connecting mid-run, its tools could appear in the model's context. That breaks the spec's isolation promise ("a scan must not inherit how *I* use Claude Code"), even though nothing could run.

**The fix (you approved fixing it in 005, with a re-run).** `build_options` now also sets:
- `strict_mcp_config=True`. This is a first-class SDK option that passes `--strict-mcp-config`; the CLI's help says it skips MCP servers from other configs.
- `env={"ENABLE_CLAUDEAI_MCP_SERVERS": "false"}`. The CLI's text says this turns off "automatic loading of claude.ai connectors".
- `skills=[]`. The SDK documents this as the way to suppress every skill from the listing; its default, `None`, means "the CLI's own defaults".

`test_options_isolate_the_agent` pins all three. Run 2 checked the result.

### Run 2, to confirm the fix
Same command and settings.

**The numbers:** `completed`, exit 0, 12 turns in 24.3 s. Tokens were 43,041 in (10 uncached, 30,429 cache reads, 12,602 cache writes) and 4,505 out. The estimate was **$0.0052**. Tool calls were the same as run 1, with 0 rejections. **9 reported, 9 kept, 0 dropped.**

**The init message now lists `mcp_servers: [auditor]` only.** The connectors are gone.

**The `skills` listing in the init metadata hasn't changed, despite `skills=[]`.** All four plugins in it are `builtin` (`cc-plugin-*@builtin`), so these come with Claude Code itself rather than my settings. None of them can be called: there is no `Skill` tool, and the model's tool list is still exactly our four. I've kept `skills=[]`, because it's the documented switch and costs nothing. The remaining listing is noted under Risks.

**Against the key, by eye:**

| Key | Run 1 | Run 2 |
|---|---|---|
| B01 fine off-by-one | hit | **missed** |
| B02–B05 | hit | hit |
| B06 not-found turned into None | near miss (`renew_all`, as a bug) | the same near miss; cited at line 60, matched at 63 |
| B07 file opened without `with` | missed | **hit** (`export.py:16`, resource_leak) |
| B08 check after `return` | near miss (103) | the same near miss (103) |
| B09 | hit | hit |
| B10 | hit | hit; cited at line 25, matched at 26 |
| Decoys | none flagged | none flagged |

**Both runs scored 7 hits, but not the same 7.** Run-to-run variance is real even on a ten-bug sample. 006 and 008 will need several runs per setting to say anything with confidence.

Run 2 also showed the checker's ±3-line window at work. Two of its findings cited a line just above where their quote starts (60 for 63, and 25 for 26), and both were kept at the right line.

## Decisions needing approval
**Answered 2026-12-08: all recommendations accepted (deviation 1 confirmed; deviations 2-7 accepted; the three points go into the 006 spec).**
1. **Deviation 1:** count rejected `report_findings` calls rather than individual malformed findings (the strict schema). You chose this on 2026-12-08; please confirm it for the record.
2. **Deviations 2 to 7.** **Recommend accepting them all.** They're small, and each one either closes a gap (the second key variable, the connectors) or fills in something the spec left open (refusal's exit code, the test plugin).
3. **For spec 006, from the runs.** These are noted here so 006's spec can decide them:
   - match on the evidence's span overlapping the key's range, not just its first line (B08);
   - decide whether B06's caller-side finding counts (the 004 report expected this);
   - make several runs per setting, because of the variance.

   **Recommend** taking all three into the 006 spec rather than changing anything now.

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
