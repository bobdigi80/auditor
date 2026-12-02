# 002: Repo tools
Status: Built (2026-12-02). Approved 2026-12-02; Q1–Q3: recommendations accepted (literal grep, fixed ignore list, proposed limits).

## Goal
Build the three read-only tools the agent will use to explore a repository (`list_files`, `read_file` and `grep`), all confined to one root directory, with tests that try hard to escape it. No AI in this spec: the tools are plain functions, and spec 005 exposes them to the model.

## Scope
- `RepoRoot`: fixes the root directory and resolves every requested path against it, rejecting anything that leaves it (P1, ADR-004)
- `list_files`, `read_file` and `grep`, returning typed results (D1)
- Limits on output size so a single call can't flood the model's context
- Skipping of directories that aren't source (`.git`, `.venv`, `node_modules`, `bin`, `obj` and so on) and of binary files
- A `ToolError` exception carrying a short, model-readable message
- Tests, including path-traversal and symlink-escape attempts

## Out of scope
- Exposing the tools to the model: tool definitions, rendering results as text for the model, and the agent loop (005)
- `.gitignore`-aware filtering (see Q2)
- Regex search (see Q1)
- Running code, writing files, network access (ADR-004; never in this spec)
- A CLI command for the tools. Possibly a debug command later; not needed now

## Design

### Module layout
```
src/auditor/tools/
  __init__.py       re-exports RepoRoot, ToolError and the three tools
  sandbox.py        RepoRoot, ToolError, ignore rules, binary detection
  files.py          list_files, read_file, grep and their result types
tests/tools/
  conftest.py       a `repo` fixture that builds a small fake repo in tmp_path
  test_sandbox.py
  test_list_files.py
  test_read_file.py
  test_grep.py
```

### RepoRoot (`sandbox.py`)
- `RepoRoot(path)` resolves the root once (`Path.resolve(strict=True)`). The root must exist and be a directory, or the constructor raises `ToolError`.
- `root.resolve(relative: str) -> Path` is the only way a tool turns a requested path into a real one:
  - Paths are repo-relative, with `/` or `\` separators. `""` and `"."` mean the root.
  - Rejected with `ToolError` before touching the disk: absolute paths, drive letters (`C:`), UNC paths (`\\server`), NUL characters, and Windows reserved device names (`CON`, `NUL`, `COM1` and so on).
  - The joined path is resolved with symlinks followed, then must satisfy `resolved.is_relative_to(root)`. Anything outside, including through `..`, a symlink or a Windows junction, is rejected. The error message never shows the resolved outside path, only the path as requested.
  - Paths inside an ignored directory (below) are rejected too, so the model can't read `.git/config` by naming it.
- `root.display(path: Path) -> str` turns a real path back into a repo-relative POSIX path (`src/app/main.py`) for results.

### Ignore rules and binary files
- **Ignored directories** (a fixed set, matched by name at any depth): `.git`, `.hg`, `.svn`, `.venv`, `venv`, `__pycache__`, `node_modules`, `bin`, `obj`, `dist`, `build`, `.idea`, `.vs`, `.vscode`, `.pytest_cache`, `.ruff_cache`, `.mypy_cache`, `.tox`, `coverage`, `htmlcov`.
- **Binary files:** a file is binary if its first 8 KB contain a NUL byte. Binary files are left out of `list_files` and `grep`, and `read_file` refuses them.
- **Symlinks while walking:** `list_files` and `grep` don't follow symlinked directories, and skip symlinked files that point outside the root.

### Tools (`files.py`)
All three are functions taking a `RepoRoot` first (D6: passed in, no globals). Results are frozen dataclasses (D1).

**`list_files(root, path=".", pattern=None) -> FileList`**
- Recursively lists files under `path`, as sorted repo-relative paths.
- `pattern` is an optional glob. A pattern with no `/` matches the file name at any depth (`*.py` finds `a/b/c.py`), as in git and ripgrep. A pattern containing `/` matches the whole repo-relative path (`src/**/*.cs`), using `PurePosixPath.full_match` (new in Python 3.13). Checked while writing this spec: on its own, `full_match("*.py")` does *not* match `a/x.py`, hence the rule.
- Limit: 1,000 paths. `FileList` has `paths: tuple[str, ...]`, `truncated: bool` and `total: int`, so the model knows when to narrow its search.

**`read_file(root, path, start=1, end=None) -> FileExcerpt`**
- Returns lines `start` to `end` inclusive, 1-based, matching the line numbers people and findings use.
- At most 400 lines per call. If more were asked for, `end` is cut down and `truncated` is set.
- Files over 1 MB are refused (S6). Text is decoded as UTF-8 with invalid bytes replaced, so a stray byte never crashes a scan.
- Lines longer than 1,000 characters are cut, with `…` appended.
- `FileExcerpt` has `path`, `start`, `end`, `total_lines`, `lines: tuple[str, ...]` and `truncated`.
- Errors: missing file, a directory instead of a file, binary, too large, `start` below 1 or past the end, `end` before `start`.

**`grep(root, text, path=".", pattern=None, ignore_case=False) -> GrepResult`**
- **Literal** text search (see Q1), line by line, across text files under `path`, optionally filtered by `pattern` as in `list_files`.
- Each match: `path`, `line` (1-based) and the line text, cut as in `read_file`.
- Limit: 200 matches. `GrepResult` has `matches`, `truncated` and `files_searched`.
- Files over 1 MB are skipped, and counted in `files_skipped`.
- Empty `text` is a `ToolError`.

### Errors
`ToolError(Exception)` with a message written for the model to read and act on, e.g. `"Path 'src/missing.py' does not exist."` or `"'../etc' is outside the repository."` Unexpected errors (`PermissionError` and other OS errors) are caught at the tool boundary and turned into a `ToolError` with the requested path, never the absolute path (O2, S7).

## New dependencies needing approval
None. The standard library only (`pathlib`, `dataclasses`, `os`).

## Live API use and cost
None.

## Acceptance criteria
- [ ] `RepoRoot` refuses a missing root and a root that is a file.
- [ ] `resolve` rejects each of: `../outside.txt`, `src/../../outside.txt`, an absolute path, `C:\Windows`, `\\server\share`, a path with a NUL, `CON`, and a path inside `.git`. Each case has a parametrized test, and none of the error messages contains the absolute path of the root.
- [ ] A symlink inside the repo that points outside it is rejected by `read_file` and skipped by `list_files` and `grep`. The test is skipped where the OS won't let it create symlinks (Windows without Developer Mode) and runs in CI on Linux.
- [ ] `list_files` returns sorted POSIX paths, skips ignored directories and binary files, applies `pattern` (a name-only `*.py` matches nested files, and a path pattern `src/**/*.cs` matches only under `src`), and reports `truncated` and `total` past 1,000 files.
- [ ] `read_file` returns the right 1-based, inclusive line range with `total_lines`; caps at 400 lines with `truncated`; cuts long lines; refuses binary files, files over 1 MB and directories; handles invalid UTF-8 without crashing; rejects out-of-range `start` and `end`.
- [ ] `grep` finds literal text (including regex metacharacters such as `a.b(`, matched literally) with correct line numbers, supports `ignore_case` and `pattern`, skips binary and ignored files, caps at 200 matches with `truncated`, and rejects empty text.
- [ ] Every result type is a frozen dataclass, and nothing returns a bare dict or tuple of mixed values (D1).
- [ ] `ruff check`, `ruff format --check`, `pyright` (strict) and `pytest` pass locally and in CI.

## Test plan
- **Unit tests only,** on a fake repo built by a `conftest.py` fixture in pytest's `tmp_path`: a few `.py` and `.cs` files, a nested folder, a `.git` folder, `node_modules`, a binary file, a file with invalid UTF-8, a 1,200-line file, and a file over 1 MB generated at test time (never committed).
- `pytest.mark.parametrize` for the path-escape cases.
- Symlink tests use a helper that skips the test if `os.symlink` raises `OSError`.
- No fixtures committed beyond the test code itself.

## Risks and open questions
1. **Q1 Regex in `grep`.** The model supplies the pattern, and Python's `re` module has no timeout, so a pathological pattern could hang a scan (catastrophic backtracking). Options: (a) **literal text only** for now; (b) regex through the third-party `regex` package, which supports a timeout (Apache-2.0); (c) regex with `re` plus a cap on line length, which reduces but doesn't remove the risk. **Recommend (a)**: literal search covers most auditing needs (function names, `TODO`, `password`, `except:`). If the evals in 006/008 show the agent needs regex, add (b) in its own spec.
2. **Q2 `.gitignore` support.** Options: (a) the fixed ignore list above; (b) the `pathspec` package to honour each repo's `.gitignore` (MPL-2.0, a weak copyleft licence that D7 doesn't list as permissive); (c) shell out to `git ls-files` (breaks the no-execute rule in ADR-004). **Recommend (a)**: the sample repos are small and controlled, and the fixed list covers the usual noise. Revisit for 010 if real repos need it.
3. **Q3 Limits.** Proposed: 1,000 paths, 400 lines per read, 1 MB per file, 200 grep matches, 1,000 characters per line. Options: accept these, or set your own. **Recommend accepting them.** They're constants in one place, and the evals will show whether to tune them (D2: not settings until someone needs to change them).
4. Risk: Windows path semantics (case-insensitive, `\` separators, junctions, device names) differ from Linux, where CI runs. Tests run on both: locally on Windows and in CI on Linux. Each OS-specific case is marked and skipped where it can't apply.
