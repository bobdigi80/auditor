# 005: Agent loop and `auditor scan`
Status: Draft

## Goal
Build the agent: a hand-written tool-use loop on the Claude Messages API (ADR-003). It explores a repository with the three read-only tools from spec 002, reports findings through a `report_findings` tool, and passes them through the spec 003 checker. `auditor scan <path>` runs it, with hard caps on turns and cost, and reports tokens and cost on every run. This spec also makes the project's **first live API call**: one scan of `samples/loans/repo`, with your approval.

## Scope
- `src/auditor/agent/`:
  - **`client.py`:** a `MessagesClient` protocol. `AnthropicClient` wraps the SDK; tests use a fake.
  - **`prompts.py`:** the system prompt and the four tool definitions.
  - **`tools.py`:** runs one `tool_use` block against `RepoRoot` and formats the result for the model.
  - **`pricing.py`:** per-model prices and the cost of one response's `usage`.
  - **`loop.py`:** `run_scan(...) -> ScanResult`, with the caps.
- **`ScanResult`** (moved here from 003, per ADR-008) in `findings.py`.
- **`auditor scan`:** writes `runs/<timestamp>-<repo>/` (gitignored) and prints a summary.
- **One live run,** recorded in the report: Haiku 5.5 on `samples/loans/repo`. See "Live API use and cost".
- **Dependency:** the `anthropic` SDK. See "New dependencies".

## Out of scope
- Scoring against the answer key, and record/replay of responses in CI. Both are 006. This spec saves each run's raw responses so 006 can turn them into recordings, but no test replays them.
- Comparing Haiku with Sonnet, or running with and without checker feedback. That's 008. `--model` exists so 008 can use it, but this spec makes only the one live Haiku run.
- Telling the model why a finding was dropped and letting it retry (008).
- Streaming, the tool runner, the Agent SDK (009), and server-side tools.

## Design

### Models and prices
I confirmed these on the Anthropic pricing page on 2026-12-03, per ADR-002. They live in `pricing.py`, with that date.

| Model | ID | Input | Output | Cache read | Cache write (5 min) |
|---|---|---|---|---|---|
| Claude Haiku 5.5, prompt ≤ 100K tokens | `claude-haiku-5-5` | $0.10 | $0.50 | $0.01 | $0.125 |
| Claude Haiku 5.5, prompt > 100K tokens | `claude-haiku-5-5` | $0.50 | $2.50 | $0.05 | $0.625 |
| Claude Sonnet 5.5 | `claude-sonnet-5-5` | $2.00 | $10.00 | $0.10 | $2.50 |

All prices are USD per million tokens.
- A request's prompt length is its input tokens, cache reads and cache writes added together. On Haiku, that length decides which tier the whole request is billed at.
- `--model` accepts `haiku` or `sonnet`, or one of these two IDs. Any other model is refused, because its cost couldn't be reported (P4).

API rules that shape the design. I checked them against the current API reference, not from memory:
- **Thinking.** Both models think adaptively by default. Thinking can't be given a budget (`budget_tokens` returns a 400); `output_config.effort` controls it instead. The responses' `thinking` blocks are passed back unchanged, so the loop appends `response.content` whole.
- **Sampling.** `temperature`, `top_p` and `top_k` aren't sent: on these models, non-default values return a 400.
- **Tool choice.** Sonnet 5.5 rejects forced tool choice (`any` or a named tool) with a 400, so both models use `tool_choice: auto`. The prompt says when to call `report_findings`.
- **Content blocks.** These are read by `type`, never by position. A response can start with a `thinking` block.

### The loop (`loop.py`)
`run_scan(root, client, settings) -> ScanResult`:
1. **First request.** The system prompt, the four tools, and one user message: "Audit this repository." It sends no path, so no absolute path leaks (O2), and nothing about samples or answer keys (spec 004, Q4).
2. **Each turn:**
   - call `client.create(...)`;
   - add the response's `usage` to the running totals, and price it (`pricing.py`);
   - append `response.content` as an assistant message.
3. **Branch on `stop_reason`:**
   - **`tool_use`:** run every `tool_use` block, then send all the results in one user message (parallel calls are allowed).
     - If one of the blocks is `report_findings`, its `findings` array becomes the raw findings and the loop ends with status `completed`. Navigation calls in the same turn are ignored.
     - A `ToolError` becomes a `tool_result` with `is_error: true` and the error's message. That message never contains an absolute path (ADR-004).
   - **`end_turn` without a report:** send one nudge, "Call report_findings with your findings, or with an empty list if you found none." If the next turn also ends without a report, stop with status `no_report`.
   - **`max_tokens`:** stop with `truncated`.
   - **`refusal`:** stop with `refused`, recording `stop_details.category`.
   - **`pause_turn`:** append the response and continue. It doesn't happen without server-side tools, but it's handled.
   - **Anything else:** stop with `api_error`.
4. **Caps,** checked before every request. Every cap ends the run cleanly, with the findings so far, which is none until `report_findings` is called:
   - `max_turns` (default 40) ends the run with `turn_cap`.
   - `max_cost_usd` (default $0.50) ends it with `cost_cap`. Before each request, the loop works out the worst case for that request: the last request's prompt length plus 4,000 tokens of growth, at the full uncached input price, plus `max_tokens` of output. If the spend so far plus that worst case would pass the cap, it stops. So a run cannot go over its cap.
   - `max_prompt_tokens` (default 100,000) ends the run with `context_cap` if the last request's prompt reached it. That keeps Haiku in its cheaper tier, and stops a run that's reading too much.
   - Every request sets `max_tokens` = 16,000, non-streaming.
5. **API errors.** The SDK already retries 429, 5xx and connection errors twice (D4: bounded). A typed `anthropic.APIError` that survives that stops the run with `api_error` and a one-line reason. A missing API key stops it before any request (D5).
6. **The checker.** Finally, `checker.check(root, raw_findings)` runs, giving kept and dropped findings (P3).

### Tools shown to the model (`prompts.py`, `agent/tools.py`)
The three navigation tools map directly onto spec 002:
- `list_files(path?, pattern?)`;
- `read_file(path, start?, end?)`;
- `grep(text, path?, pattern?, ignore_case?)`.

Their input schemas are written by hand, with `additionalProperties: false`.

`report_findings({"findings": [Finding, ...]})` uses `Finding.model_json_schema()` from the spec 003 snapshot, wrapped in an object (Q3 covers `strict`).

**Tool results are plain text,** formatted for the model:
- **`read_file`** puts line numbers in a gutter that is visibly separate from the code (Q2). It ends with how many lines the file has, and whether the excerpt was cut:
  ```
  loans/lending.py, lines 79-83 of 125
    79 | def overdue_fine(due_on: date, returned_on: date) -> int:
    80 |     """The fine for a book returned on `returned_on`, capped at MAX_FINE_PENCE."""
  ```
- **`list_files`:** one path per line, then "(showing N of M)" when the list is cut.
- **`grep`:** `path:line: text` per match, then counts.

### The prompt
The system prompt is fixed text, so it's the same on every request and can be cached. It covers:
- **The role:** an auditor of an unfamiliar repository, using read-only tools.
- **The six categories,** each with one line on what counts.
- **The evidence rules, written from ADR-008:**
  - quote the code exactly, whole lines where possible;
  - never include the `NN | ` gutter;
  - at least 6 non-space characters;
  - cite the line where the quote starts.
- **What to report:** real problems with a concrete consequence; no style nits; no speculation without evidence.
- **How to finish:** call `report_findings` once, at the end.

### Prompt caching
The request sets top-level `cache_control: {"type": "ephemeral"}` (Q4). This is automatic caching: each turn reuses the previous turn's prefix (tools, system prompt and history). `usage.cache_read_input_tokens` and `usage.cache_creation_input_tokens` are priced as above.

### Client seam (`client.py`, D3)
```python
class MessagesClient(Protocol):
    def create(self, **params: Any) -> anthropic.types.Message: ...
```
- `AnthropicClient` calls `anthropic.Anthropic().messages.create(**params)`.
- `FakeClient(responses)` in `tests/` returns pre-built `Message` objects (built with `Message.model_validate`) and records every request, so tests can check what was sent.
- No test reaches the network (P2), and CI has no key.

### `ScanResult` (`findings.py`)
A frozen pydantic model:
- `check: CheckResult`;
- `status` (`completed`, `no_report`, `turn_cap`, `cost_cap`, `context_cap`, `truncated`, `refused`, `api_error`) and `status_detail`;
- `model` and `effort`;
- `turns`;
- `usage`: input, output, cache-read and cache-write tokens;
- `cost_usd`;
- `duration_s`;
- `started_at`;
- `tool_calls`: a count per tool;
- `invalid_tool_inputs`: navigation calls whose input failed the schema.

### CLI: `auditor scan PATH`
```
auditor scan PATH [--model haiku|sonnet|<id>] [--effort low|medium|high]
                  [--max-turns 40] [--max-cost 0.50] [--max-prompt-tokens 100000]
                  [--out runs] [--json]
```
- `--effort` defaults to `medium`.
- The API key comes from `ANTHROPIC_API_KEY`. With a gitignored `.env`, run `uv run --env-file .env auditor scan ...`, which needs no new package (Q5). A missing key exits with 1 and says how to set it, before any request is made.
- **Progress:** one line per turn on stderr, giving the turn, the tool calls and the running cost.
- **The summary:**
  ```
  completed in 14 turns, 1m 52s
  tokens: 182,340 in (141,200 cached), 9,810 out   cost: $0.0213 (claude-haiku-5-5, effort medium)
  findings: 9 kept, 2 dropped   report: runs/20261203-2140-loans/report.md
  ```
- **Writes to `runs/<UTC yyyymmdd-HHMM>-<repo folder name>/`:**
  - `result.json`, the `ScanResult`;
  - `report.md`: the kept findings grouped by severity, then the dropped findings with their reasons, then the numbers;
  - `responses.jsonl`: each raw response, in order, for 006 to turn into recordings.
- **Exit codes:**
  - 0 when the run completes, whatever was found;
  - 2 when a cap or `no_report` ends the run (the result files are still written);
  - 1 for a bad path, a missing key or an API error.

## New dependencies needing approval
| Package | Version | Licence | Why |
|---|---|---|---|
| `anthropic` | latest 2.x at build time (2.17.0 on PyPI today) | Apache-2.0 per PyPI today; re-checked from the installed package's metadata at build (D7) | The official SDK for the Messages API: typed requests and responses, typed errors, bounded retries. Required by ADR-002 and ADR-003. |

Its dependencies (httpx and others) come in with it. The build lists them and their licences in the report. No `python-dotenv` (Q5).

## Live API use and cost
**What:** one `auditor scan samples/loans/repo` on `claude-haiku-5-5`, at effort `medium`, with the cap at `--max-cost 0.25`. It runs only after this spec is approved and once these are in place:
- the API key is in `.env`;
- the monthly spend limit is set in the Claude Console.

**Estimate.** The sample is about 450 lines, roughly 6,000 tokens of code. A plausible run looks like this:
- 10–20 turns;
- prompts growing from about 3,000 to 30,000 tokens;
- about 250,000 input tokens in total across the turns, mostly cache reads after the first few;
- 10,000–25,000 output tokens, counting thinking.

| Case | Cost |
|---|---|
| No cache hits at all | 250K × $0.10/M + 25K × $0.50/M ≈ **$0.04** |
| Expected, with caching | **about $0.01–0.02** |
| Hard limit | $0.25 cap; the run can't spend more |

For comparison, the same run on Sonnet 5.5 would cost about $0.30–0.75. It isn't part of this spec.

## Acceptance criteria
- [ ] **`pricing.py` prices a response correctly** from its `usage`:
  - the Haiku tier switches at exactly 100,000 prompt tokens, counting cache reads and writes;
  - cache reads, cache writes and output are each priced at their own rate;
  - Sonnet is priced at its rates;
  - an unknown model is refused.
- [ ] **Request shape.** Using `FakeClient`:
  - every request carries the system prompt, the four tools, `tool_choice` auto, top-level `cache_control`, `max_tokens` 16,000 and the chosen model and effort;
  - no request carries `temperature`, `top_p`, `top_k` or `thinking.budget_tokens`;
  - the first user message contains no absolute path, and none of the words "sample", "planted" or "answer".
- [ ] **The loop handles each stop reason:**

  | Scripted conversation | Expected status |
  |---|---|
  | A tool call, then `report_findings` | `completed`, with the findings checked |
  | Parallel tool calls | one user message carrying all the results, in order |
  | A `ToolError` (escape path, missing file) | `is_error` result, no absolute path |
  | `end_turn` without a report | one nudge, then `no_report` |
  | `max_tokens` | `truncated` |
  | `refusal` | `refused`, with its category |
  | `pause_turn` | continues |
- [ ] **The caps work, and none is passed:**
  - the turn cap ends the run on the turn limit;
  - the cost cap stops before a request whose worst case would pass it;
  - the context cap stops after a prompt reaches the limit.

  In each case the totals reported equal the sum of the scripted `usage`.
- [ ] **Thinking blocks are passed back unchanged.** A scripted response that starts with a `thinking` block is appended whole and then handled by `type`.
- [ ] **Tool output formats are pinned.** `read_file`'s gutter format and `list_files`/`grep` output are fixed by tests.
- [ ] **The report schema matches.** `report_findings`'s schema contains `Finding.model_json_schema()` and matches the 003 snapshot.
- [ ] **`auditor scan` with a fake client:**
  - writes `result.json` (which parses back into a `ScanResult`), `report.md` and `responses.jsonl`;
  - prints the summary;
  - exits with 0, 2 or 1 as above.
- [ ] **Missing key.** `auditor scan` with no key exits with 1 before any request, with a message saying how to set the key.
- [ ] **No network in tests.** No test reaches the network. A test fails if `anthropic.Anthropic` is constructed during the run (P2).
- [ ] **All checks pass.** `ruff check`, `ruff format --check`, `pyright` (strict) and `pytest` pass locally and in CI.
- [ ] **The live run is recorded** in the report, after approval:
  - status, turns, tokens, cost and duration;
  - kept and dropped findings;
  - a note of which planted bugs it appears to have found. That note is by eye; scoring is 006.

## Test plan
- **Unit tests** for `pricing.py`, the tool formatting, and `prompts.py` (its schema).
- **Loop tests** with `FakeClient`, using a small helper that builds `Message` objects (text, `tool_use`, `thinking` and `usage`). They run against the `repo` fixture from spec 002 and against `samples/loans/repo`.
- **CLI tests** with typer's `CliRunner`, injecting `FakeClient` through a module-level factory that the test replaces (D6).
- No recordings yet (006). The live run happens by hand, once, after approval.

## Risks and open questions
1. **Q1: The default model.** Options: (a) Haiku 5.5, with Sonnet 5.5 through `--model`; (b) Sonnet 5.5 as the default. **Recommend (a).** ADR-002 says to start cheapest. Haiku is 20× cheaper on both input and output, and 008 measures whether Sonnet is worth the difference.
2. **Q2: How `read_file` shows line numbers.** Options:
   - (a) a right-aligned gutter, `  81 | code`, plus the prompt rule;
   - (b) JSON (`{"start": 79, "lines": [...]}`);
   - (c) no numbers, only "lines 79–83" in the header.

   **Recommend (a).** The model needs line numbers to cite lines, and (c) makes it count. A gutter is what models see most often. The checker will drop any quote that includes `81 | `, and 006 can count how often that happens. I'm not proposing a checker rule that strips gutters: changing the checker's rules needs its own spec.
3. **Q3: `strict: true` on the tools.** Options: (a) off; (b) on for every tool. **Recommend (a) for now.** With strict mode on, the API guarantees schema-valid tool input, so invalid findings would never reach our validation. The number of malformed findings the model produces is itself worth measuring (spec 003 drops them one at a time, and the eval counts them). Strict mode also limits which schema keywords can be used (lengths and patterns), so the `Finding` schema might need changes. Revisit in 008 as one of the compared settings.
4. **Q4: Prompt caching now.** Options: (a) automatic caching from the start; (b) leave it in PLAN "Later / maybe". **Recommend (a).** An agent loop resends the whole history every turn, so without caching, input cost grows with the square of the number of turns. With caching, most of each prompt is a cache read at a tenth of the price. It's one request field, the cost code has to price the cache fields anyway, and the backlog item comes off PLAN.
5. **Q5: Loading `.env`.** Options: (a) `uv run --env-file .env`, with no new package; (b) the `python-dotenv` package (BSD-3-Clause). **Recommend (a).** uv already does it, and the key never passes through our code. The README documents the command.
6. **Q6: Effort.** The default is `medium`, Haiku 5.5's own default, set explicitly. `low` is cheaper but may skim; `high` costs more thinking tokens. 008 is where to sweep it; `--effort` exists for that.
7. **Q7: A turn with both navigation calls and `report_findings`.** Options: (a) end the run on `report_findings` and ignore the navigation calls; (b) run the navigation calls and send their results back first. **Recommend (a).** Reporting means the model is done, and (b) adds a turn just to say "stop". It's rare, and `tool_calls` counts it.
8. **Risk: the worst-case cost guard may stop a run early** if the cap is tight, because it assumes the whole prompt is uncached and the whole `max_tokens` is used. That's deliberate (P4: a cap that can be passed isn't a cap). The run says which cap stopped it, and the cap is an option.
9. **Risk: price drift.** Prices are constants with the date they were checked. If the API's billing changes, the reported cost will be wrong, not the run's actual spend. Before each comparison (008), check `pricing.py` against the pricing page again.
10. **Risk: refusals.** "Find security weaknesses in this code" is ordinary defensive work, but safety classifiers could still occasionally refuse. A refusal is recorded with its category and the run stops. If it happens on the samples, we'll look at the prompt wording before considering a fallback model.
