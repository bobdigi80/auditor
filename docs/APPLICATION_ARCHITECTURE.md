# Application architecture

Status: **partly built**. Built so far: the package skeleton and CLI entry point (001), the repo tools (002), the findings schema, checker and `verify` command (003), the first sample repo with its answer key (004), the agent with `scan` (005), the eval runner with `eval` (006), the C# sample with difficulty on planted bugs (007), the implied-rules sample with bug proofs (012), checker feedback with `auditor compare` (008), feedback on by default (013), the public-repo setup (011), known extras in answer keys (015), tools hardened for untrusted repos (016), the PR-comment Action (010), one decoder for file text that drops a leading BOM (017), `also` on extras, in any file (018), the PR comment updating only its own (019), and one comment per scanned folder (020). Each section is corrected as the specs that build it land; the spec that introduces a component is noted against it.

## Purpose
A CLI agent that audits a code repository and reports findings that have been checked against the code, plus an evaluation harness that measures it against repos with known, planted bugs.

## Components

```
auditor/                 (Python package, src layout: src/auditor/)
  cli.py                 typer app: `--version` (001), `verify` (003), `scan` (005), `eval` (006), `compare` (008), `comment` (010), `find-comment` (019), `folder-key` (020)
  tools/                 read-only repo tools, confined to one root       002 (built)
    sandbox.py           RepoRoot: resolves and checks every path against the root
    files.py             list_files, read_file(path, start, end), grep(text): literal search
  findings.py            pydantic models: Finding, Category, Severity, CheckResult       003 (built)
  checker.py             check(root, raw) -> CheckResult: kept + dropped-with-reason     003 (built)
  agent/                 the agent, on the Claude Agent SDK (ADR-010)                005 (built)
    tools.py             AuditTools: the 4 tools as in-process SDK MCP tools; output formats
    options.py           ScanSettings, resolve_model, build_options (the isolation rules)
    prompts.py           SYSTEM_PROMPT and USER_PROMPT
    run.py               run_scan(root, settings, query=...) -> ScanRun; the QueryFn seam
  reporting.py           run files (005); write_eval, eval_summary_lines, render_eval (006)
  comment.py             render_comment, escape_text, scanned_paths: the PR comment (010); folder_key, marker_for, find_own_comment (019, 020)
  markdown.py            code_block, code_span: fences and code spans text can't close early (moved out of comment.py in 023); clean_text: model text without control or format characters, for report.md and report.sarif (024)
  sarif.py               render_sarif, sarif_json: report.sarif, the kept findings in SARIF 2.1.0 (024, ADR-025)
  runs.py                runs_folder, list_runs, find_run, run_lines, run_records, result_json: auditor runs / show (025)
  evals/                 evaluation harness                                          004, 006 (built)
    answer_key.py        AnswerKey, PlantedBug and Extra (with `also`), Decoy, Location, Place (018); load_answer_key
    score.py             score_run (ADR-011 matching) -> RunScore; summarise -> SampleSummary
    recordings.py        Recording; from_messages (scrubbed), save, load, replay_query, agent_hash
    runner.py            run_eval(samples, settings, mode=replay|live, runs, record) -> EvalResult
    compare.py           load_eval, config_label, compare_markdown: one table across eval results (008)
samples/<name>/          repo/ (the scanned root) + answer_key.toml (+ proofs/ for C#) beside it   004, 007, 012, 015
tests/                   pytest; tests/recordings/<sample>/ holds committed recordings  001+
```

### Data flow: `auditor scan [path]`
1. `RepoRoot(path)` fixes the root (the current folder if no path is given). Every tool call goes through it. If `ANTHROPIC_API_KEY` or `ANTHROPIC_AUTH_TOKEN` is set, the CLI stops with exit 1 unless `--allow-api-key` is given.
2. `run_scan` builds the options and calls the `QueryFn` (by default the SDK's `query`, which starts the bundled Claude Code CLI on the local login) with the prompt "Audit this repository.". The SDK owns the loop: it runs our tool handlers in-process and stops when the model finishes or `max_turns` / `max_budget_usd` is hit.
3. The SDK checks each tool call's input against its JSON schema; a `report_findings` call that fails is rejected whole and counted (`report_rejections`). An accepted call stores the raw list (the last call wins).
4. From the final `ResultMessage`: status, turns, token usage and the estimated cost. `checker.check` then validates each raw finding against `Finding` (invalid ones dropped, never repaired) and verifies its quote, even when a cap ended the run.
5. The CLI writes `result.json`, `report.md`, `report.html` (022), `report.sarif` (024) and `messages.jsonl` to `<out>/<UTC yyyymmdd-HHMM>-<folder>/` and prints the summary. `<out>` is `--out`, or by default `<root>/.auditor/runs` (021, ADR-023): `reporting.ensure_output_folder` creates `.auditor/` with a `.gitignore` of `*` (exclusive create), before the run starts. It refuses a link (symlink or junction) at `.auditor`, `.auditor/runs` or `.auditor/.gitignore`, a non-folder at either folder name, and a non-file at the `.gitignore`, since a scanned repo could commit any of them to redirect the writes. The terminal gets the summary lines, one line per kept finding (`reporting.finding_lines`: severity, then file, then line, cut to the terminal's width, or not at all when stdout isn't a terminal), the dropped count and the path of `report.html` (023); `--open` then launches it, and `--no-links` passes `links=False` to `write_run`. Every piece of model text printed goes through `reporting.safe_text` (control characters, DEL and bidi overrides become `?`, line breaks a space), and the CLI's callback sets stdout and stderr to write `?` for characters their encoding lacks (`tolerate_unencodable`). It exits 0 (completed), 2 (cap, refusal or no report) or 1 (error). `eval` still defaults to `runs/`.

### Data flow: `auditor runs` and `auditor show` (built, 025)
1. `runs.runs_folder` gives `--out` as it is, or `<repo>/.auditor/runs` after `reporting.check_output_folder` (the same link checks as `ensure_output_folder`, ADR-023, creating nothing).
2. `runs.list_runs` reads each folder's `result.json` through `load_result`: the folder and file must be real (not links), the file at most `MAX_RESULT_BYTES` (10 MB), and it must validate as a `ScanResult`. Anything else is skipped and counted. Runs sort newest first by `started_at`, then id.
3. `runs.find_run` takes `latest`, an id (no `/`, `\` or `..`, so it can't climb out of the runs folder), or a path to a run folder (anything with a separator or `..`).
4. `runs` prints `run_lines` (a table, every cell through `safe_text`) or `run_records` (ASCII-only JSON). `show` prints through `cli.print_result`, the same function `scan` ends with, so the two print the same lines, or `result_json` (ASCII-only). `--open` launches `cli.report_file`: `report.html`, or `report.md` for a run from before 022. Neither command writes anything.
5. Since 025 `reporting.summary_lines` passes every line through `safe_text`. The model, effort and status detail come from `result.json`, which `show` may read from a repo that planted it.

### Data flow: `auditor eval` (built, 006)
1. Each named sample (default: every `samples/<name>/` with an `answer_key.toml`) is checked and its key loaded before anything runs.
2. **Replay** (the default, free): every recording under `tests/recordings/<sample>/` made with the requested model and effort is played back through `run_scan` with `replay_query`. The real tool handlers run again and must give the recorded outputs, and the recording's `agent_hash` must match the current prompts and tools; otherwise it's stale and the sample reports a problem.
3. **Live** (`--live`, uses Claude; the API-key guard applies): `run_scan` N times (`--runs`, default 3). With `--record`, each run is scrubbed into a recording and saved.
4. Each run's kept findings are scored against the key (ADR-011), and the runs of a sample are summarised: recall and precision (mean, low, high), per-bug and per-decoy "k of N", category agreement, checker drops, tokens, estimated cost and time.
5. The CLI writes `runs/<UTC yyyymmdd-HHMM>-eval/` (`eval.json`, `eval.md`, and each live run's scan files in `<sample>-<n>/`), prints the summary, and exits 1 if any sample had a problem (no recordings, stale, unsaved) or a run ended in `error`.

## Data model (Finding and CheckResult built, 003)
- **Finding**: `file` (repo-relative path), `line` (1-based, strict integer), `category` (bug, security, error_handling, resource_leak, dead_code, test_gap), `severity` (low, medium, high), `title` (one line), `evidence` (exact quote, at most 20 lines), `explanation`, `suggested_fix`. Frozen; unknown fields rejected. Its JSON schema is snapshotted in `tests/snapshots/finding.schema.json` and becomes the `report_findings` tool schema in 005.
- **CheckResult**: `kept` (`VerifiedFinding`: the finding, normalised `file`, `matched_line`) and `dropped` (`DroppedFinding`: `index`, `reason`, `detail`, the finding or None if invalid). Reasons: invalid, file_rejected, line_out_of_range, evidence_too_short, evidence_not_found, duplicate.
- **ScanResult** (built, 005): `check` (the CheckResult), `status` (`ScanStatus`: completed, no_report, turn_cap, budget_cap, refused, error) and `status_detail`, `model`, `effort`, `turns`, `duration_s`, `usage` (`TokenUsage`: input, output, cache-read, cache-write), `estimated_cost_usd` (the SDK's estimate, not a charge on a subscription), `tool_calls` (per tool), `tool_errors`, `report_rejections`, `started_at` (UTC ISO 8601).
- **AnswerKey** (built, 004; `also` 006; `difficulty` 007): `sample`, `language`, `bugs` (`PlantedBug`: `id` B01.., `file`, `lines` (inclusive range), `anchor`, `category`, `severity`, `difficulty` (`textbook` or `subtle`; optional, but on every bug or none), `description`, `also` (alternative `Location`s, each `lines` + `anchor`, plus an optional `file` when the place is in another file, 018)) `decoys` (`Decoy`: the same without category, severity or `also`) and `extras` (`Extra`, 015: `id` E01.., `file`, `lines`, `anchor`, `category`, `severity`, `description`, `found_in`, and `also` since 018, ADR-020; no `difficulty`). `entry.locations` gives `Place`s (file, lines, anchor), the main range first, with every file filled in. In TOML they are `[[bug]]`, `[[decoy]]` and `[[extra]]` tables. Ids are unique, and no two places of different entries (or of one entry) may overlap in the same file, across all three kinds. See "Sample repos" below and ADR-009.

## PR comments (built, 010)
- **Flow:** the `audit` label on a same-repo PR starts `.github/workflows/audit-pr.yml`.
  1. It checks out the default branch into `tool/` and the PR head into `target/`, both with `persist-credentials: false`.
  2. It runs the composite action `./tool` (`action.yml` at the repo root), which:
     - installs Auditor (`uv sync --locked --no-dev`);
     - names the scan (020, ADR-022): `auditor folder-key <path>` prints the folder's key, or `repo` for the whole repo. Every later step's `OUT` is `$RUNNER_TEMP/auditor/<key>`, so two scans in one job never read each other's `result.json`;
     - scans `target/<path>` with `--allow-api-key`, the key only in that step's `env`;
     - lists the changed files with `gh pr diff --name-only`;
     - runs `auditor comment` (with `--json-out`);
     - with `code-scanning: "true"` (027, ADR-026; off by default): `auditor sarif --path-prefix <path> --root target/<path>` writes `code-scanning.sarif` with paths from the repo root, and `github/codeql-action/upload-sarif` (pinned) uploads it with category `auditor/<key>` and `checkout_path` at `target/`, on the job's own token. No `ref` or `sha`, so a pull request's results go to its merge ref;
     - finds Auditor's own comment (019, ADR-021): `gh api --paginate` lists the PR's comments, and `auditor find-comment --author <comment-author>` prints the id of the newest one by that author whose first line is the scanned folder's marker (`--path-prefix <path>`). If there is one, it's updated with `gh api --method PATCH --input comment.json`; otherwise `gh pr comment --body-file` creates one;
     - uploads `report.md`, `result.json`, `report.html` and `report.sarif` (14 days; the scan passes `--no-links`, 023), as `auditor-report` for the whole repo or `auditor-report-<key>` for a folder;
     - fails if the scan errored.
  3. Fork PRs get a notice job instead.
- **`auditor comment RESULT_JSON [--changed FILE] [--path-prefix P] [--run-url URL] [--out FILE] [--json-out FILE]`:**
  - every comment starts with its folder's marker, `marker_for(path_prefix)` (020, ADR-022). The whole repo keeps `MARKER` (`<!-- auditor:pr-comment -->`, 019); a folder's is `<!-- auditor:pr-comment folder=<key> -->`;
  - `folder_key` is a slug of the normalised path (up to 40 characters of `[A-Za-z0-9]`, runs of anything else as one `-`) plus the first 8 hex digits of its SHA-256: `[A-Za-z0-9-]` only, never `--`, at most 49 characters, and `""` for the whole repo;
  - for a folder, the heading names it in a code span;
  - `--json-out` also writes `{"body": ...}` for the PATCH;
  - `scanned_paths` maps repo-relative changed files into the scanned folder;
  - `render_comment` writes a header (model, status, turns, tokens, estimated cost, feedback mode, checker drops) and the kept findings, changed files first, by severity;
  - findings elsewhere go in a collapsed `<details>`;
  - "N more not shown" past 60,000 characters;
  - a footer, with a run link only if it's a GitHub Actions run URL.
- **Escaping (ADR-019):** `escape_text` and `code_block` are described there. Tests pin a snapshot (`tests/snapshots/comment.md`) and a hostile fixture.
- **Workflow tests** (`tests/test_workflows.py`, text checks over every workflow and `action.yml`):
  - every `uses:` pinned to a SHA or a local path;
  - no `pull_request_target` or `workflow_run`;
  - no `${{` inside `run:`;
  - the label and fork conditions, minimal permissions (`security-events: write` since 027) and the two checkouts;
  - the key only in the scan step;
  - the post step uses `find-comment` and the PATCH, never `--edit-last`, and the marker string lives only in Python (019);
  - a "Name this scan" step comes before the scan, every `OUT` sits under its key, `find-comment` gets `--path-prefix`, and the artefact's name depends on the key (020);
  - code scanning is off by default, both its steps are gated on the input, the upload is pinned, keyed by folder and comes after the comment, and this repo turns it on (027).
- **`auditor find-comment COMMENTS_JSON --author LOGIN [--path-prefix P]`** (019, 020): `comment.parse_comment_pages` reads back-to-back JSON arrays with `JSONDecoder.raw_decode`, and `find_own_comment` picks the id. It compares the whole first line (one trailing `\r` allowed) with the folder's marker, so one folder's comment can't be taken for another's.
- **`auditor folder-key PATH_PREFIX`** (020): prints `folder_key`, or `repo` for the whole repo. It prints the id or nothing and exits 0, or 2 on input that isn't pages of objects.

## External dependencies
- **Claude, through the Claude Agent SDK** (`claude-agent-sdk`, MIT; ADR-010). The SDK runs its bundled Claude Code CLI as a subprocess, authenticated by the local Claude Code login. It's the only external service, used only by `scan` and live `eval` runs, never in tests or CI.

## Configuration
- No API key locally: the SDK uses the local Claude Code login. The PR-comment Action is the exception: it scans on an `ANTHROPIC_API_KEY` repository secret (010, ADR-019). A set `ANTHROPIC_API_KEY` / `ANTHROPIC_AUTH_TOKEN` stops a scan unless `--allow-api-key`.
- CLI options with defaults: `--model haiku` (`claude-haiku-5-5`; `sonnet` gives `claude-sonnet-5-5`; or a full ID), `--effort high` (since 032, ADR-027; `ScanSettings.effort`), `--max-turns 40`, `--max-budget 0.50` (on the SDK's estimate), `--checker-feedback/--no-checker-feedback` (on; 008, default since 013), `--out runs`, `--json`. Every scan default is read from `ScanSettings` (`cli.DEFAULTS`), and `--model`'s from `options.DEFAULT_MODEL_ALIAS`, so the CLI can't drift from them (013, 011).

## Build and CI (built, 001)
- uv project, `src/` layout, built with `uv_build`; `uv.lock` committed. Python 3.13 managed by uv.
- `auditor` console script → `auditor.cli:app`; `python -m auditor` also works.
- Checks: ruff (lint and format), pyright strict, pytest with warnings as errors. GitHub Actions runs all four on pushes to `main` and on PRs, with read-only permissions and SHA-pinned actions. It installs the .NET 10 SDK (`actions/setup-dotnet`) for the C# sample's test (007).
- `.githooks/pre-commit` runs gitleaks on staged changes and fails closed.
- **Public repo (011, ADR-016).**
  - MIT `LICENSE`, declared in `pyproject.toml` (`license`, `license-files`, `[project.urls]`), so the sdist and the wheel carry it.
  - `tests/test_public_ready.py` scans every tracked text file (`git ls-files`). It fails on an email address that isn't example data or the GitHub noreply address, a home-directory path naming a real-looking user, a tracked `runs/` or `.env` file, or a file over 1 MiB.
  - GitHub: secret scanning with push protection, and Dependabot alerts. `main` is protected against force-push and deletion only.

## Repo tools (built, 002)
- `RepoRoot(path)` resolves the root once. `resolve(relative)` is the only way a tool turns a requested path into a real one. It rejects:
  - absolute paths, drive letters, UNC paths, NUL characters and Windows device names, before touching the disk;
  - anything that resolves outside the root (`..`, symlinks, junctions);
  - anything inside an ignored directory.
- Ignored directories are a fixed set (`.git`, `node_modules`, `bin`, `obj`, `.venv`, Auditor's own `.auditor` (021) and others), matched by name at any depth and case-insensitively. A file is binary if its first 8 KB contain a NUL byte.
- `list_files(root, path, pattern)`, `read_file(root, path, start, end)` and `grep(root, text, path, pattern, ignore_case)` return frozen dataclasses (`FileList`, `FileExcerpt`, `GrepResult` of `GrepMatch`).
- Paths in results are repo-relative POSIX strings, sorted by string, so results are in the same order on Windows and Linux.
- Limits are module constants in `tools/files.py`: 1,000 paths, 400 lines per read, 1 MiB per file, 200 matches, 1,000 characters per line.
- `split_lines` splits on `\n` only and strips `\r`. The checker (003) should use the same function, so line numbers agree.
- **One decoder (017).** `decode_text(data)` is the only place file bytes become text: `load_text_lines` (so `read_file` and the checker) and `grep` both call it. It decodes with `utf-8-sig`, which drops a UTF-8 BOM at the very start of a file and nowhere else, and replaces bad bytes. A BOM file reads exactly like the same file without one. UTF-16 and UTF-32 files hold NUL bytes, so they stay binary. A test scans `tools/files.py`, `checker.py` and `agent/tools.py` for any other `.decode(` call.
- Walking never enters symlinked or junctioned directories. A symlinked file is kept only if `resolve` accepts its target. A walk visits at most `MAX_WALK_FILES` (20,000) files per call; `FileList` and `GrepResult` then set `walk_stopped`, and the model is told to narrow the path or pattern (016).
- **Checked reads (016, ADR-018).** `RepoRoot.read_checked(relative, max_size=, head=)` is the only way the tools and the checker read a file. It returns a `CheckedFile` (display path, size and bytes).
  1. It resolves the path, then opens it (binary, non-blocking).
  2. It refuses anything that isn't a regular file, has more than one hard link, or reports file id 0.
  3. It resolves the path again and requires the same device and file id as the open handle. A mismatch gives "changed while it was being read".
  4. It reads from the handle only. `max_size` raises `FileTooLarge` before reading.

  `grep` counts refused files as skipped; `list_files` leaves them out. The private no-op `sandbox._between(step)` is the seam tests use to swap a path between steps. A test scans `tools/files.py`, `checker.py` and `agent/tools.py` for any other file read.
- Every failure is a `ToolError` whose message is written for the model, and never contains an absolute path.

## Checker (built, 003)
- `check(root, raw)` validates each raw item as a `Finding` (invalid ones are dropped, never repaired), then verifies each valid one. Kept and dropped findings both stay in input order.
- **Verification:**
  1. The file is loaded with `load_text_lines`, the same function `read_file` uses, so line numbers always agree.
  2. Evidence and code are normalised: each line stripped, and runs of whitespace collapsed to one space.
  3. Evidence with fewer than 6 non-space characters is dropped as too short.
  4. The quote must start within ±3 lines of the cited line; the nearest match wins.
     - A one-line quote may be part of a line.
     - In a multi-line quote, the first line may be the end of a code line and the last the start of one, but every line between must match whole.
  5. A second finding with the same file, matched line and category is dropped as a duplicate.
- An `evidence_not_found` detail says where else in the file the quote appears, if anywhere. That's for spec 008's checker-feedback experiment.
- `WINDOW = 3` and `MIN_EVIDENCE_CHARS = 6` are module constants in `checker.py`.
- `auditor verify REPO FINDINGS [--json]` runs the checker on a JSON list of findings. `examples/verify-demo/` is a tiny buggy app with a findings file that exercises every reason. `examples/` and `samples/` are excluded from ruff, because their bugs are deliberate.

## Sample repos (built, 004)
- A sample is `samples/<name>/repo/`, the root the agent scans, plus `samples/<name>/answer_key.toml` beside it. Being outside the root, the key is unreachable through the tools; `tests/test_sample_loans.py` proves it with `read_file("../answer_key.toml")`, `list_files` and `grep`. `sample_paths(dir)` fixes the convention in one place.
- **`samples/loans`**: a lending-library service (catalogue, members, loans and fines, CSV export) in stdlib Python with SQLite, about 330 lines plus its own 14 tests. It has 10 planted bugs covering all six categories, 3 decoys and 1 known extra (015).
- **`samples/invoicing`** (007): an invoicing service in C# on .NET 10 (a class library on `Microsoft.Data.Sqlite`, about 680 lines, plus an xUnit v3 project of 27 tests). 10 planted bugs, 5 `textbook` and 5 `subtle`, the subtle ones breaking billing rules written in its README; 2 decoys and 2 known extras (015: D03 was retired to E01, because the catch it called correct misses an overflow). Files are UTF-8 without a BOM, with LF endings. `global.json` opts `dotnet test` into Microsoft Testing Platform, which xUnit v3 needs on the .NET 10 SDK.
- **`samples/rooms`** (012): meeting-room booking in C# on .NET 10 (about 590 lines plus 16 xUnit tests). Its README states no rules: each of the 7 `subtle` bugs breaks a rule implied by a name, a passing test or a sibling method, and the key's description cites it (`intent:`). 3 `textbook` controls. 3 decoys, each using a bug's pattern where it's correct. 7 known extras (E01–E04 from 015, E05–E07 from 031), each proved in `proofs/ExtraProofs.cs`.
- **Bug proofs** (012): `samples/<name>/proofs/`, beside `repo/` and so out of the agent's reach, is an xUnit project referencing the sample's library. Each planted bug has a test named `Bnn_...` asserting the wrong behaviour; a bug no test can observe has a skipped test with an `n/a:` reason. Every C# sample has one (invoicing too). Known extras (015) are proven the same way, in `proofs/ExtraProofs.cs` (`Enn_...`); a Python sample's in `tests/test_extras_<name>.py` (`test_Enn_...`). A race no test can make happen has a skipped `n/a:` test.
- **Integrity tests** run on every `pytest`. The shared ones are in `tests/test_samples.py`, parametrised over every sample with a key (007):
  - each `anchor` is on the first line of its range, so moved code fails loudly;
  - a finding quoting each anchor is kept by `checker.verify`;
  - the key can't be read, listed or grepped through the tools, and none of its descriptions appear in the repo;
  - no comment, name or file in the sample contains a give-away word (`bug`, `todo`, `planted`…);
  - no file starts with a BOM;
  - for samples with `proofs/`: every bug and extra id has exactly one proof test, skipped ones give an `n/a:` reason, and the proofs pass (`tests/dotnet.py` runs `dotnet test` for all C# checks); for a Python sample, every extra has exactly one `test_Enn_` in `tests/test_extras_<name>.py`.
  - anchors, the checker and the out-of-reach checks cover extras as well as bugs and decoys (015).

  Per sample (`test_sample_<name>.py`): the key's shape, and the sample's own test suite passing in a subprocess. For invoicing that's `dotnet test --artifacts-path <tmp>`, so no `bin/` or `obj/` lands in the repo; it skips without the .NET SDK, but fails if `CI` is set. The planted bugs are the kind tests miss.
- Samples are excluded from ruff and are outside pyright's `include` and pytest's `testpaths`. Each sample has its own `pyproject.toml`, so its tests run in isolation.

## Agent (built, 005)
- **Isolation, in `build_options`** (pinned by tests): `tools=[]` (no built-in Claude Code tools), `mcp_servers={"auditor": <in-process server>}`, `allowed_tools` = exactly the four `mcp__auditor__*` names, `permission_mode="dontAsk"`, `setting_sources=[]` (none of the user's settings, CLAUDE.md, hooks or plugins), `strict_mcp_config=True` and `env={"ENABLE_CLAUDEAI_MCP_SERVERS": "false"}` (no other MCP servers, and none of the account's claude.ai connectors, which `setting_sources=[]` doesn't cover), `skills=[]`, our plain-string system prompt (no Claude Code preset), `cwd` = the root, and the model, effort and caps from `ScanSettings`.
- **Tools** (`AuditTools`, bound to one `RepoRoot`): async handlers over the 002 functions, returning text. `read_file` shows `  81 | code` under a header like `loans/lending.py, lines 79-83 of 125`; `list_files` prints one path per line; `grep` prints `path:line: text` and a summary. A `ToolError` comes back with `is_error: True`; its message never has an absolute path. `report_findings` takes `{"findings": [Finding, ...]}`, whose schema is the snapshotted Finding schema with `$defs` moved to the root.
- **Prompts:** no paths and nothing about samples, planted bugs or answer keys; tests check the prompt, the first message and the tool descriptions.
- **Statuses** from the final `ResultMessage`: `stop_reason == "refusal"` gives refused; `error_max_turns` turn_cap; `error_max_budget_usd` budget_cap; `success` with a report completed, without no_report; anything else, or no result at all, error with a one-line detail. The SDK raises after yielding an error result; `run_scan` keeps the result.
- **Testing seam:** `QueryFn = (prompt, options, tools) -> AsyncIterator[Message]`. Tests pass `tests/agent/fakes.py:FakeQuery`, which yields the SDK's own message dataclasses and calls the real handlers; the CLI's `scan_query` is monkeypatched. An autouse fixture fails any test that reaches the SDK's real `query`.

## The HTML report (built, 022)
- **`html_report.render_html(result, root, summary, *, links=True)`** returns one self-contained page; `reporting.write_run` writes it as `report.html` beside `report.md`, for `scan` and each live eval run (both pass their `RepoRoot`). `summary` is `summary_lines(result)`, so the page and the terminal state the same facts. The module imports nothing from `reporting`, which imports it.
- **The page:** a header of facts; severity and category filters (a `<section hidden>` the script reveals, so without JavaScript every card shows); one card per kept finding in `findings.by_severity` order, carrying `data-severity`, `data-category` and `data-file`; "Dropped by the checker", open by default, with each finding's title (or "invalid finding"), cited place, reason and detail; and the run details. Light and dark themes follow `prefers-color-scheme`.
- **Code in context:** each card reads its file through `load_text_lines` (the checker's checked read, ADR-018) and shows `CONTEXT_LINES` (3) before the matched line to 3 after the quote's last line, clipped to the file, with the quoted lines in `<mark>`. Every row is a block, so there are no stray blank lines. If the file can't be read (or there's no root), the card shows the quote alone, with a note.
- **Links:** `vscode_link(root, file, line)` gives `vscode://file/<absolute path>:<line>`, percent-encoded, from the root and the checker's verified path. The page therefore holds the scanned folder's absolute path (spec 022, Q2). With `links=False` (`scan --no-links`, 023) each `file:line` is plain `<code>`, the code context stays, and the page holds no absolute path.
- **`report.md` (023):** `markdown.clean_text` (`reporting._md_text` until 024) drops C0 and C1 controls, DEL and Unicode format characters (bidi included) from model text, the quoted evidence and the checker's detail, keeping line breaks except in one-line fields (titles, dropped entries). Evidence goes in `markdown.code_block` and `file:line` in `markdown.code_span`, so backticks can't close them. Markdown in model text still renders (spec 023, Q1).
- **Untrusted text (ADR-024):** every inserted value goes through `_e` (`html.escape(..., quote=True)`); the script only toggles `hidden` and sets `textContent`; the one `<style>` and one `<script>` are module constants, allowed by their SHA-256 hashes in a `Content-Security-Policy` `<meta>` that starts `default-src 'none'`. In headless Edge, an injected inline script was refused while the page's own ran (report 022).
- **Terminal (022):** `cli.terminal_width()` is the terminal's width when stdout is a terminal, else `None`, and `finding_lines` cuts nothing for `None`.

## SARIF (built, 024; context and help links, 026; code scanning, 027)
- **`sarif.render_sarif(result, root=None)`** returns the SARIF 2.1.0 log as plain dicts; `sarif_json(result, root=None)` makes it the file's text (indented, UTF-8, one trailing newline), and `reporting.write_run` writes it as `report.sarif`, with its `RepoRoot`, for `scan` and each live eval run.
- **One run.** The driver is `Auditor` with the package version and six rules, one per `Category`, in enum order. Rule texts are ours (`RULES`), never the model's. Rules carry no `name`: Sarif.Multitool's SARIF1001 wants a name that differs from the id, and "Bug" matched "bug". Each rule's `helpUri` (026) is `https://github.com/bobdigi80/auditor#<category>`, the README's "Finding categories" heading for it; a test checks every fragment is a README heading's anchor.
- **Results:** one per kept finding, in `findings.by_severity` order. `ruleId` is the category, `level` is `error`, `warning` or `note` for high, medium or low, `message.text` is the title, explanation and "Fix: ..." as paragraphs, and there's one location: the percent-encoded repo-relative path with `uriBaseId: "SRCROOT"`, and a region from the matched line to the quote's last line (`findings.quote_lines`, shared with `report.html`) with the evidence as its snippet. Dropped findings are never results; their count is in the invocation (spec 024, Q3).
- **Context (026):** with a root, each location also has a `contextRegion`: `findings.CONTEXT_LINES` (3, shared with `report.html`) either side of the region, clamped to the file, read through `load_text_lines` (the checked read) and passed through `clean_text`, since file content is untrusted too. With no root, or a file that can't be read now, there's no `contextRegion`, and nothing else in the log changes.
- **The invocation:** `executionSuccessful` is true only for a completed scan; `properties` carry the status, model, effort, turns, duration, tokens, estimated cost, checker feedback and the kept and dropped counts.
- **No absolute paths:** there's no `originalUriBaseIds`, so `SRCROOT` has no value in the file, and a viewer resolves paths against the open workspace (Q2). Model text and evidence go through `markdown.clean_text`.
- **Checked:** structural tests and a snapshot (`tests/snapshots/report.sarif`); and once by hand, Microsoft's Sarif.Multitool 5.10.0 (`sarif validate`) passed the snapshot, a hostile sample, a capped run and an empty one with 0 errors and 0 warnings. Its remaining notes are advisory (see report 024). After 026 it passed again, with SARIF2011 (context) and SARIF2012's help-link note gone (report 026).
- **For GitHub code scanning (027, ADR-026):**
  - `render_sarif(..., path_prefix="")` and `sarif_json(..., path_prefix="")` prefix each `uri` with the scanned folder; `repo_prefix` normalises it (`./a/b/`, `a\b` → `a/b`; `""` and `.` are the whole repo) and raises `ValueError` for an absolute path, a drive or a `..` part. `scan`'s `report.sarif` keeps the empty prefix (paths relative to the scanned folder, which the VS Code viewer needs).
  - `auditor sarif RESULT_JSON --out FILE [--path-prefix P] [--root DIR]` writes it from a saved `result.json` (shared `cli._read_result` with `comment`; failures exit 1).
  - Every rule has `help.text` (the description and the README URL) and `help.markdown` (the description and a link); GitHub requires `help.text`.
  - `security` results carry `properties["security-severity"]`: `8.0`, `5.5` or `2.0` for high, medium or low (`SECURITY_SEVERITY`), and the `security` rule has `properties.tags: ["security"]`. Other categories show by `level`.
- **Snapshot banner (026):** `tests/snapshots/report.html` carries a "Test snapshot" banner and a `TEST SNAPSHOT: ` title, added by the snapshot test (`as_snapshot`). Real pages never have them.

## Eval (built, 006)
- **Matching (ADR-011):** a kept finding's span is `matched_line` over its quote's lines (`checker.evidence_line_count`). It's at an entry when one of the entry's places is in the finding's file (018) and the span overlaps the entry's range or an `also` range; the largest overlap wins, ties to the earlier range. Outcomes are hit, duplicate, decoy, near_miss (within `WINDOW` of a bug), unlisted and extra (015, ADR-017: at a known extra); only hits count for recall, decoys, near misses and unlisted findings count against precision, and extras count neither way. `RunScore.extras_hit` and `SampleSummary.extra_hits` (k of N) report them; `eval.md` adds an Extra column and table, and the CLI summary an "extras found" line, when the key has extras. Category is recorded, not required. When a key marks difficulty, recall is also split by it (`SampleSummary.recall_by_difficulty`, 007); `eval.md` gains a Difficulty column and the CLI summary a line per difficulty.
- **Models:** `RunScore` (scored findings, bugs and decoys hit, outcome counts, recall, precision, category agreement, checker drops by reason, invented drops), `SampleSummary` (spreads, per-bug and per-decoy counts, statuses, total usage and estimated cost, mean duration), `EvalRun`, `SampleEval` (with a `problem`), `EvalResult`. `EvalRun.recording` is relative to the working directory, or `<sample>/<file>` when the recording is outside it, so `eval.json` never holds an absolute local path (017); the "no recordings" problem names its folder the same way.
- **Recordings:** `Recording` = `meta` (sample, model, effort, caps, `recorded_at`, auditor / SDK / Claude Code versions, `agent_hash`), `events` (`text`, `tool_use` with the short tool name, `tool_result`) and the final `result`. Saving drops system messages, rate-limit events, thinking and ids, and refuses any string that looks like a local path (drive letter, UNC, home directory, the sample's absolute path). Files are `tests/recordings/<sample>/<model>-<UTC yyyymmdd-HHMM>-<n>.json`.
- **Replay:** `replay_query` yields the recorded messages as SDK dataclasses and re-runs each tool call through the real handler (except calls the SDK rejected live), raising `RecordingStale` on any difference.
- **Checker feedback (008, ADR-014; on by default since 013, ADR-015):** with `ScanSettings.checker_feedback` (default `True`; `AuditTools`, `agent_hash` and `recordings_for` take it as a required keyword, while `RecordingMeta`, `ScanResult` and `EvalResult` default to `False` because that describes files written before 008), `report_findings` runs `checker.check` on the first report and, if anything would be dropped, replies with one line per drop (index, title, reason, detail) and invites one complete resubmission; the second report is accepted plainly. Off, nothing changes (pinned agent hash). `ScanResult` records `checker_feedback`, `feedback_given`, `dropped_before_feedback`; `RecordingMeta.checker_feedback` and the `-fb` file suffix keep the modes' recordings apart, and `recordings_for` filters on it. Scan summaries, eval headers and the "no recordings" problem always name the mode (`reporting.feedback_label`).
- **`auditor compare EVAL_JSON...`:** a Markdown table with a row per configuration (model, effort and feedback: `config_label` gives `sonnet-5-5 high + feedback`, the effort always shown since 028) and sample (recall, by difficulty, precision, decoys, invented drops, findings fed back, turns, tokens, estimated cost), and a per-sample grid of bugs by configuration with "k of N", plus Extras (a column, and a grid when a key has them; 015). Reads files only.
- **CI:** `tests/test_committed_recordings.py` replays every committed recording in its own model, effort and feedback mode, checks it for local paths, and compares the scores to `tests/snapshots/recordings.scores.json` (regenerate with `UPDATE_SNAPSHOTS=1`). A second test scores each recording with and without its key's extras and asserts the same recall and bugs hit (015).
