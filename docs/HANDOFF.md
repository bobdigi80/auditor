# Handoff
Updated: 2026-12-08

## Just completed
- **Spec 005 built** on `spec/005-agent-loop`, and a PR is open to `main` (not merged). Report: `reports/005-agent-loop-report.md`.
  - `auditor scan` runs the agent on the Claude Agent SDK through my Claude Code login: no API key, no spend.
  - 253 tests (73 new), with ruff, ruff format, pyright strict and pytest all green.
  - ADR-010 supersedes ADR-002 and ADR-003. PLAN, README, architecture and CLAUDE.md are updated.
- **Two approved live runs on `samples/loans/repo`,** both on Haiku: completed, 12 turns, about 25 s, estimates of $0.0066 and $0.0052. Each kept 9 findings and dropped 0. Each had 7 clear hits, but a different 7 (B01 in run 1, B07 in run 2). Both had near misses on B06 and B08, and neither flagged a decoy. The runs are in `runs/` (gitignored).
- **Run 1 found an isolation gap (R1).** `setting_sources=[]` doesn't stop the account's claude.ai connectors loading. The fix is `strict_mcp_config=True`, `ENABLE_CLAUDEAI_MCP_SERVERS=false` and `skills=[]`, approved and verified by run 2.

## Open questions / awaiting approval (in the 005 report and PR)
1. **Confirm deviation 1:** count rejected `report_findings` calls (the strict schema), not individual malformed findings.
2. **Accept deviations 2–7.** Recommended.
3. **Points for 006** (recommend taking all three into the 006 spec):
   - span-overlap matching (B08 was quoted from the `return` line, one above the key's range);
   - whether B06's caller-side finding counts;
   - several runs per setting, because of the variance.
4. **Review and merge the PR.**

## Next step
- **After the merge:** record your decisions in the 005 report (on `main`).
- **Then draft spec 006,** the eval runner: `auditor eval` scoring precision and recall against the answer key, recordings replayed in CI, and how many live runs it uses.
  - **Recordings must be scrubbed before they're committed.** `messages.jsonl` holds the init message's absolute `cwd`, session ids and the tool, skill and plugin lists.
  - **Consider recording through the `QueryFn` seam:** replay a saved message list as a fake `query`.

## Gotchas discovered
- **uv isn't on PATH in the Claude Code bash shell.** Prefix commands with `export PATH="$(ls -d "$LOCALAPPDATA"/Microsoft/WinGet/Packages/astral-sh.uv_*):$PATH"`.
- **`python` is the Windows Store stub.** Always use `uv run python`.
- **Long bash heredocs with quotes fail in this shell** ("unexpected EOF"). Write a script to the scratchpad and `uv run python` it, or use the Edit and Write tools.
- **Windows needs Developer Mode for symlinks,** so those tests skip locally.
- **Prove tests by breaking the code.** This time 15 of 16 mutations were caught; the 16th made no difference to behaviour. Never mutate the `no_real_model` guard: disabling it would start Claude Code for real.
- **The CRLF warnings on commit are harmless.**
- **`setting_sources=[]` isn't full isolation.** claude.ai connectors need `strict_mcp_config` and `ENABLE_CLAUDEAI_MCP_SERVERS=false`. Built-in skills and plugins still appear in the init metadata, but they can't be called; see PLAN's backlog item on `--restricted`.
- **Read the init `SystemMessage` after any change to the options.** It lists the tools, MCP servers, skills and plugins the session actually loaded.
- **The SDK stream also yields `SystemMessage` `thinking_tokens` and `RateLimitEvent`s.** `run_scan` ignores them; the fakes don't produce them.
- **The SDK checks every tool call's input against its JSON schema** before our handler runs. A malformed report is rejected whole.
- **The SDK raises `ResultError` after yielding an error `ResultMessage`.** `run_scan` catches `ClaudeSDKError` and keeps the result.
- **A plain-string `system_prompt` replaces Claude Code's own prompt,** and `tools=[]` becomes `--tools ""`.
- **The bundled `claude.exe` ran fine on this machine.** If Windows Application Control ever blocks it, set `cli_path` to the installed Claude Code.
