# Report: 002 Repo tools
Date: 2026-12-02

## Summary
The agent's three read-only tools are built: `list_files`, `read_file` and `grep`. All three go through `RepoRoot`, which refuses any path that would leave the repository. There's no AI yet; these are plain functions, and spec 005 hands them to the model.

There are 71 tests, most of them trying to escape the root. On this Windows machine, 66 pass and 5 are skipped: those 5 need symlinks, which Windows only allows with Developer Mode, and they run in CI on Linux.

Writing the tests caught one real bug: results came back in a different order on Windows and Linux.

## Added
- `src/auditor/tools/sandbox.py`: `RepoRoot` (`resolve`, `display`, `path`), `ToolError`, `IGNORED_DIRS`, `is_ignored_dir` and `is_binary`.
- `src/auditor/tools/files.py`: `list_files`, `read_file` and `grep`, plus:
  - the result types `FileList`, `FileExcerpt`, `GrepResult` and `GrepMatch`;
  - `split_lines`;
  - the limits, as module constants.
- `src/auditor/tools/__init__.py`: re-exports the public names.
- `tests/tools/`: a `repo` fixture that builds a fake repo in `tmp_path`, with a file just outside it to aim at. Test files: `test_sandbox.py`, `test_list_files.py`, `test_read_file.py` and `test_grep.py`.
- `tests/__init__.py` and `tests/tools/__init__.py`: these make the test folders packages, so the test modules can share helpers from `conftest.py`.

## Changed
- `docs/APPLICATION_ARCHITECTURE.md`: the tools are marked built, and a new "Repo tools" section describes them as built.

## Deviations from spec
1. **A Windows junction test was added.** It isn't in the spec. Symlink tests are skipped on Windows without Developer Mode, but a junction (Windows' own kind of directory link) needs no special rights. So a Windows-only test makes a junction that points outside the repo. It checks that `resolve` rejects the junction and that `list_files` and `grep` don't walk into it. I proved the test works: with the junction check removed, it fails.
2. **Ignored directories are matched case-insensitively on every OS.** So `.GIT/config` is rejected, and `Bin/` is skipped as well as `bin/` (Visual Studio uses both spellings). On Linux this also skips a folder genuinely named `Build`, which seems the right trade-off for an audit tool.
3. **A file with an ignored directory's name is allowed.** The ignore rule only applies to directories, so a script named `build` can still be read.
4. **An empty file reads as zero lines** (`start=1`, `end=0`, `total_lines=0`) rather than an error. The spec didn't cover empty files.
5. **"1 MB" is 1 MiB** (1,048,576 bytes). The value is the `MAX_FILE_BYTES` constant.
6. **`split_lines` is public.** It splits on `\n` only. Python's `str.splitlines` also splits on form feeds and Unicode line separators, so a few files would get line numbers that disagree with editors. The checker in spec 003 should use this same function, so line numbers agree.

## Acceptance criteria
- [x] **`RepoRoot` refuses a missing root and a root that is a file.** Tests: `test_missing_root_is_refused`, `test_root_that_is_a_file_is_refused`.
- [x] **`resolve` rejects all the listed cases, and no message contains the root's absolute path.**
  - `test_resolve_rejects_escapes_and_ignored_paths` has 18 parametrized cases, adding `src\..\..`, `C:Windows`, `//server/share`, `nul.txt`, `aux ` (trailing space), `.GIT` and `src/../.git/config` to the spec's list.
  - `test_resolve_rejects_the_roots_own_absolute_path` covers the root's own absolute path.
- [x] **A symlink pointing outside is rejected by `read_file`/`resolve` and skipped by `list_files` and `grep`.**
  - Tests: `test_symlink_pointing_outside_is_rejected`, `test_symlinked_directory_pointing_outside_is_rejected`, `test_symlink_into_an_ignored_directory_is_rejected`, and `test_skips_symlinks_that_point_outside` in both the list and grep tests.
  - These are skipped on this machine and run in CI on Linux; see the PR's CI run.
  - The junction test covers the same escape on Windows.
- [x] **`list_files` behaves as specified.** It returns sorted POSIX paths, skips ignored directories and binaries, and applies both kinds of pattern. Past 1,000 files it sets `truncated` and gives the `total`. See all of `test_list_files.py`.
- [x] **`read_file` behaves as specified.** It handles 1-based inclusive ranges, caps at 400 lines, cuts long lines, strips CRLF, and replaces invalid UTF-8. It refuses binary files, files over the size limit and directories, and rejects bad ranges. See all of `test_read_file.py`.
- [x] **`grep` behaves as specified.** It does literal search: `a.b(` matches only itself. It supports `ignore_case`, `path` and `pattern`. It skips binaries and ignored directories, caps at 200 matches, skips and counts files over the size limit, and rejects empty text. See all of `test_grep.py`.
- [x] **Every result type is a frozen dataclass** (D1).
- [x] **`ruff check`, `ruff format --check`, `pyright` (strict) and `pytest` pass** locally (66 passed, 5 skipped) and in CI run 46978921060 on Linux (70 passed, 1 skipped: the Windows-only junction test). All five symlink tests ran and passed in CI.

## Review findings
Checked against `REVIEW_CHECKLIST.md`:
- **Caught while testing: results were ordered differently on Windows and Linux.** `grep` sorted `Path` objects, and Windows compares those case-insensitively, so `src/app/...` came before `src/Program.cs`. `list_files` sorted strings, so the two tools disagreed. Fixed: `grep` now sorts by the repo-relative string too. The order is now the same on every OS, which spec 006's recorded responses will rely on.
- **P1 and S6:** paths are confined and file sizes capped. These are the point of this spec, and the tests above cover them.
- **S3:** model-supplied paths only ever reach the disk through `RepoRoot.resolve`, and searches are literal, so there's no regex built from model input.
- **O2 and S7:** every `ToolError`, including the ones wrapping `OSError`, names only the path as requested, never the absolute path. No secrets anywhere.
- **D1:** all results are frozen dataclasses.
- **D2:** the limits are constants, not settings.
- **D6:** `RepoRoot` is passed in; there are no globals.
- **D7:** no new dependencies.
- **P2:** no API calls.

## Risks and concerns
- **Hard links can't be detected.** A hard link inside the repo to a file outside it looks like an ordinary file. Making one needs write access to the repo and the same volume. The sample repos are written for this project, so this only matters when scanning untrusted repos (spec 010). I've noted it there rather than fixing it now.
- **Race between check and read.** `resolve` checks a path and the tool then reads it. If something replaced part of that path with a symlink in between, the read could follow it. The agent can't write, so only another process could do this. This is the same as above: acceptable for our own samples, and worth revisiting before scanning untrusted repos.
- **Every file is opened to check whether it's binary.** `list_files` opens each file to read its first 8 KB. That's fine for the sample repos, but slower on very large ones.

## Decisions needing approval
**Answered 2026-12-02: both recommendations accepted.**
1. **Accept the six deviations above.** Options: (a) accept them all; (b) reject individual ones; the likeliest is case-insensitive ignore matching (2). **Recommend (a).**
2. **Hard links and the check-then-read race.** Options:
   - (a) add both to `docs/PLAN.md` "Later / maybe" against spec 010 (untrusted repos), with the network-less Docker sandbox as the likely fix;
   - (b) mitigate now, by checking the link count with `st_nlink` and opening files with `O_NOFOLLOW` (which Windows doesn't support).

   **Recommend (a).** The real fix for untrusted repos is the sandbox, not more path checks.

## Python notes
- **`@dataclass(frozen=True)` ≈ a C# `record`** with init-only properties. You get equality, `repr` and immutability for free. That's why the tests can compare a whole `GrepMatch(...)` with `==`.
- **`pathlib.Path` ≈ `System.IO.Path` + `FileInfo`/`DirectoryInfo` in one object.** `/` joins paths (`root / "src"`).
  - `resolve()` ≈ `Path.GetFullPath` plus following links.
  - `is_relative_to` is the "is it under the root?" check. On Windows, `Path` comparisons ignore case, like `StringComparison.OrdinalIgnoreCase`; that's what caused the ordering bug.
- **`PureWindowsPath` / `PurePosixPath`:** path *logic* with no disk access, for either OS, on any OS. That's how the code spots `C:` or `\\server` even on Linux.
- **`os.walk` ≈ `Directory.EnumerateFiles(..., AllDirectories)`,** but you can prune as you go. `subdirs[:] = [...]` changes, in place, the list `os.walk` will descend into. That in-place slice assignment is the idiomatic way to do it.
- **Generators (`yield`) ≈ C# iterators (`yield return`)**, with the same laziness. `_walk` returns an `Iterator[Path]`.
- **`raise ToolError(...) from None` ≈ throwing a new exception without the `InnerException`.** It hides the original `OSError`, which would contain the absolute path, from the model.
- **pytest fixtures ≈ xUnit fixtures**, injected by parameter name: `repo` and `tmp_path` (≈ a fresh temp directory per test, cleaned up for you).
  - `@pytest.mark.parametrize` ≈ `[Theory]` with `[InlineData]`.
  - `pytest.skip()` ≈ `Skip.If` from Xunit.SkippableFact.
- **`str.casefold()` ≈ `ToUpperInvariant()` for comparing text.** It's stricter than `lower()` for some non-English letters, which is why it's the Python idiom for case-insensitive matching.
- **`__all__`** lists a module's public names, like making the rest `internal`. ruff and pyright use it for re-exports.

## How to see it working
```
cd C:\src\auditor
uv run pytest tests/tools -v
uv run python -c "from auditor.tools import *; r = RepoRoot('.'); print(grep(r, 'ToolError', pattern='*.py').matches[:3])"
uv run python -c "from auditor.tools import *; RepoRoot('.').resolve('../portfolio')"   # ToolError: '../portfolio' is outside the repository.
```
