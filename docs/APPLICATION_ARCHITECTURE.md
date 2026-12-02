# Application architecture

Status: **mostly target design**. Built so far: the package skeleton and CLI entry point (001), the repo tools (002), and the findings schema, checker and `verify` command (003). Each section is corrected as the specs that build it land; the spec that introduces a component is noted against it.

## Purpose
A CLI agent that audits a code repository and reports findings that have been checked against the code, plus an evaluation harness that measures it against repos with known, planted bugs.

## Components

```
auditor/                 (Python package, src layout: src/auditor/)
  cli.py                 typer app: `--version` (001), `verify` (003); `scan`, `eval` (005, 006)
  tools/                 read-only repo tools, confined to one root       002 (built)
    sandbox.py           RepoRoot: resolves and checks every path against the root
    files.py             list_files, read_file(path, start, end), grep(text): literal search
  findings.py            pydantic models: Finding, Category, Severity, CheckResult       003 (built)
  checker.py             check(root, raw) -> CheckResult: kept + dropped-with-reason     003 (built)
  agent/                 the hand-written agent loop                                      005
    loop.py              Messages API tool-use loop; caps on turns, tokens, cost
    client.py            thin wrapper over `anthropic`, swappable for a fake or replay
    prompts.py           system prompt and tool definitions
    usage.py             token counting and cost per run
  evals/                 evaluation harness                                               006
    answer_key.py        load and validate a sample repo's YAML key
    score.py             match findings to planted bugs; precision, recall
    recordings.py        record live responses; replay them in tests and CI
samples/                 planted-bug repos, each with answer_key.yaml                     004, 007
tests/                   pytest; tests/recordings/ holds recorded model responses         001+
```

### Data flow: `auditor scan <path>`
1. `RepoRoot(path)` fixes the root. Every tool call goes through it.
2. The agent loop sends the system prompt and tool definitions to Claude, executes the tool calls it asks for, and repeats until the model calls `report_findings` or a cap is hit.
3. `report_findings` input is parsed into `Finding` models (pydantic). Invalid output is rejected, not repaired.
4. `checker.verify` keeps findings whose evidence quote is at the cited file and line, and drops the rest with a reason.
5. The CLI writes a Markdown and JSON report to `runs/<timestamp>/` and prints tokens and cost.

### Data flow: `auditor eval`
For each sample repo: run the scan (live, or replaying recordings), match kept findings to the answer key by file, line range and category, then report precision, recall, invented findings dropped by the checker, tokens, cost and time.

## Data model (Finding and CheckResult built, 003)
- **Finding**: `file` (repo-relative path), `line` (1-based, strict integer), `category` (bug, security, error_handling, resource_leak, dead_code, test_gap), `severity` (low, medium, high), `title` (one line), `evidence` (exact quote, at most 20 lines), `explanation`, `suggested_fix`. Frozen; unknown fields rejected. Its JSON schema is snapshotted in `tests/snapshots/finding.schema.json` and becomes the `report_findings` tool schema in 005.
- **CheckResult**: `kept` (`VerifiedFinding`: the finding, normalised `file`, `matched_line`) and `dropped` (`DroppedFinding`: `index`, `reason`, `detail`, the finding or None if invalid). Reasons: invalid, file_rejected, line_out_of_range, evidence_too_short, evidence_not_found, duplicate.
- **ScanResult** (005): the CheckResult plus model, turns, tokens in/out, cost, duration. Moved from 003, because those numbers come from the agent loop.
- **AnswerKey entry**: id, file, line range, category, description.

## External dependencies
- **Claude API** (Anthropic): the only external service. Used only by `scan` and live `eval` runs, never in tests or CI.

## Configuration
- `ANTHROPIC_API_KEY` from the environment or a gitignored `.env`.
- Model, caps (turns, tokens, cost) as CLI options with safe defaults.

## Build and CI (built, 001)
- uv project, `src/` layout, built with `uv_build`; `uv.lock` committed. Python 3.13 managed by uv.
- `auditor` console script → `auditor.cli:app`; `python -m auditor` also works.
- Checks: ruff (lint and format), pyright strict, pytest with warnings as errors. GitHub Actions runs all four on pushes to `main` and on PRs, with read-only permissions and SHA-pinned actions.
- `.githooks/pre-commit` runs gitleaks on staged changes and fails closed.

## Repo tools (built, 002)
- `RepoRoot(path)` resolves the root once. `resolve(relative)` is the only way a tool turns a requested path into a real one. It rejects:
  - absolute paths, drive letters, UNC paths, NUL characters and Windows device names, before touching the disk;
  - anything that resolves outside the root (`..`, symlinks, junctions);
  - anything inside an ignored directory.
- Ignored directories are a fixed set (`.git`, `node_modules`, `bin`, `obj`, `.venv` and others), matched by name at any depth and case-insensitively. A file is binary if its first 8 KB contain a NUL byte.
- `list_files(root, path, pattern)`, `read_file(root, path, start, end)` and `grep(root, text, path, pattern, ignore_case)` return frozen dataclasses (`FileList`, `FileExcerpt`, `GrepResult` of `GrepMatch`).
- Paths in results are repo-relative POSIX strings, sorted by string, so results are in the same order on Windows and Linux.
- Limits are module constants in `tools/files.py`: 1,000 paths, 400 lines per read, 1 MiB per file, 200 matches, 1,000 characters per line.
- `split_lines` splits on `\n` only and strips `\r`. The checker (003) should use the same function, so line numbers agree.
- Walking never enters symlinked or junctioned directories. A symlinked file is kept only if `resolve` accepts its target.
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
