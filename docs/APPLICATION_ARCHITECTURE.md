# Application architecture

Status: **mostly target design**. Built so far: the package skeleton and CLI entry point (001), and the repo tools (002). Each section is corrected as the specs that build it land; the spec that introduces a component is noted against it.

## Purpose
A CLI agent that audits a code repository and reports findings that have been checked against the code, plus an evaluation harness that measures it against repos with known, planted bugs.

## Components

```
auditor/                 (Python package, src layout: src/auditor/)
  cli.py                 typer app: `--version` (built, 001); `scan`, `eval` (005, 006)
  tools/                 read-only repo tools, confined to one root       002 (built)
    sandbox.py           RepoRoot: resolves and checks every path against the root
    files.py             list_files, read_file(path, start, end), grep(text): literal search
  findings.py            pydantic models: Finding, Category, Severity, ScanResult        003
  checker.py             verify(findings, repo) -> kept + dropped-with-reason             003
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

## Data model (target, settled in spec 003)
- **Finding**: `file` (repo-relative path), `line` (1-based), `category`, `severity` (low / medium / high), `evidence` (exact quote from the code), `explanation`, `suggested_fix`.
- **ScanResult**: kept findings, dropped findings with reasons, model, turns, tokens in/out, cost, duration.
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
