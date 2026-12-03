# Handoff
Updated: 2026-12-03 (late)

## Just completed
- **Spec 004 merged** (PR #4). Its decisions are recorded in the 004 report: all five deviations accepted, and B06's range kept.
- **Spec 005 revised and approved:** the agent runs on the **Claude Agent SDK**, using my Claude Code login (Claude Pro). There's no API key and no spend beyond the subscription. Q1–Q5 were accepted: Haiku is the default, line numbers go in a gutter, findings come back through a `report_findings` tool, the API-key guard is in, and effort is `medium`.
- **Build in progress** on `spec/005-agent-loop`. A WIP commit is pushed. Not built yet: the CLI, the tests and the docs.

## Current state of the build
Written, but not yet run through ruff, pyright or the tests:
- `claude-agent-sdk` 0.2.189 is added to `pyproject.toml` and `uv.lock`. Every licence in its dependency tree is permissive (MIT, BSD-3, Apache-2.0, PSF). For the report, regenerate the list by walking `importlib.metadata` from `claude-agent-sdk`.
- `findings.py`: `ScanStatus`, `TokenUsage` and `ScanResult`.
- `agent/prompts.py`: the system prompt (no paths, no "sample", "planted" or "answer").
- `agent/tools.py`:
  - `AuditTools`, the four SDK tools bound to a `RepoRoot`;
  - the output formats (`  81 | code` gutter);
  - `report_findings_schema()`, the Finding schema with `$defs` moved to the root;
  - `qualified()` and `short_name()`.
- `agent/options.py`: `ScanSettings`, `resolve_model`, and `build_options`. The options are `tools=[]`, `setting_sources=[]` and `permission_mode="dontAsk"`, with `allowed_tools` set to the four `mcp__auditor__*` names.
- `agent/run.py`:
  - `run_scan(root, settings, query=..., on_tool=...) -> ScanRun`;
  - the `QueryFn` seam, which takes `(prompt, options, tools)`;
  - `api_key_variables()`;
  - the status mapping.
- `reporting.py`: `run_folder`, `write_run` (result.json, report.md, messages.jsonl), `summary_lines` and `render_report`.

## Next step
1. **`cli.py`: add the `scan` command.** Read the file first; the last edit failed because it hadn't been read in that session.
   - Imports: `anyio`, `datetime`, `ScanSettings`/`Effort`/`resolve_model`, `run_scan`/`QueryFn`/`api_key_variables`/`sdk_query_fn`, `ScanStatus`, and `run_folder`/`summary_lines`/`write_run`.
   - Options: `--model haiku`, `--effort medium`, `--max-turns 40`, `--max-budget 0.50`, `--out runs`, `--json` and `--allow-api-key`.
   - A module-level `scan_query: QueryFn = sdk_query_fn` that tests replace.
   - Exit codes: 1 for errors, 2 when a cap or `no_report` ends the run, 0 when it completes.
2. **Tests** (spec 005 acceptance criteria):
   - `test_agent_options.py` and `test_agent_tools.py`, using the `repo` fixture and `samples/loans/repo`. Include `jsonschema.validate` against `report_findings_schema()`, with a good report and a bad one.
   - `test_agent_run.py`: a fake `QueryFn` that yields `AssistantMessage`/`UserMessage`/`ResultMessage` (SDK dataclasses) and calls `tools.handlers[...]`. Cover every status.
   - CLI tests: monkeypatch `auditor.cli.scan_query`, check the API-key guard, the run files and the exit codes.
   - A test that fails if `claude_agent_sdk.query` is ever called.
   - For async tests, use anyio's pytest plugin (`@pytest.mark.anyio`; it needs an `anyio_backend` fixture returning "asyncio") or `anyio.run`.
3. **Run** ruff, ruff format, pyright strict and pytest.
4. **Docs:**
   - ADR-010, superseding ADR-002 and ADR-003;
   - PLAN §4 and §5 (005 retitled; 009 becomes "hand-written Messages API loop", moved to "Later / maybe"; prompt caching comes off the backlog);
   - the CLAUDE.md ask-before line;
   - the README (`auditor scan`; it authenticates however Claude Code is set up; others use an API key, per Anthropic's terms);
   - the architecture doc, the report and the journal.
5. **Ask me before the live run.** One `uv run auditor scan samples/loans/repo --max-budget 0.25`, with `ANTHROPIC_API_KEY` unset. It costs no extra money and uses a small slice of my Pro allowance. Then open the PR.

## Deviation to record in the 005 report (found while building)
**The SDK validates every tool call's arguments against the tool's JSON schema before the handler runs** (`jsonschema.validate` in `create_sdk_mcp_server`). One malformed finding therefore rejects the whole `report_findings` call with "Input validation error", and the model resubmits. So we can't count individual malformed findings the way Q3 intended. Instead:
- `ScanResult.report_rejections` counts the rejected report calls, taken from the error `ToolResultBlock`s in the transcript;
- our `parse_findings` and checker still run on whatever was accepted.

This needs my approval in the report. The alternative is a loose `items: object` schema, which keeps per-finding counting but hides the structure from the model.

## Open questions / awaiting approval
- The live run (step 5).
- The deviation above.

## Gotchas discovered
- **uv isn't on PATH in the Claude Code bash shell.** Prefix commands with `export PATH="$(ls -d "$LOCALAPPDATA"/Microsoft/WinGet/Packages/astral-sh.uv_*):$PATH"`.
- **`python` is the Windows Store stub.** Always use `uv run python`.
- **Windows needs Developer Mode for symlinks,** so those tests skip locally.
- **Prove tests by breaking the code;** it found gaps in both 003 and 004.
- **Shell edits of Python strings containing `\n` are fragile,** and so are long bash heredocs with quotes. Use the Edit and Write tools.
- **The CRLF warnings on commit are harmless.**
- **The Agent SDK bundles `claude.exe`** in `.venv/Lib/site-packages/claude_agent_sdk/_bundled/`. If Windows Application Control blocks it, set `cli_path` to the installed Claude Code.
- **A plain-string `system_prompt` replaces Claude Code's own prompt** (the SDK passes it as `--system-prompt`). `tools=[]` becomes `--tools ""`.
- **The SDK raises `ResultError` after yielding an error `ResultMessage`.** `run_scan` catches `ClaudeSDKError` and keeps the result.
