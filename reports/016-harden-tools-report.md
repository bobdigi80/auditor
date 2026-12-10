# 016: Harden the tools for untrusted repos — report
Spec: `specs/016-harden-tools.md` (approved 2026-12-10; Q1–Q3 recommendations accepted). Branch: `spec/016-harden-tools`. PR #14.

## Summary
- Every file the tools and the checker read now goes through `RepoRoot.read_checked` (ADR-018). It:
  1. checks the path;
  2. opens the file;
  3. proves the open file is the one the path names now (same device and file id);
  4. reads from the open file only.
- **Both gaps from the 002 report are closed in-process,** with no Docker (Q1):
  - a hard link to a file outside the repo is refused, and so is any other hard-linked file (Q2);
  - a folder swapped for a link between the check and the read is caught.
- **A third gap, found while building:** on Linux and macOS, `read_file` on a named pipe would have blocked forever. Files are now opened non-blocking, and anything that isn't a regular file is refused.
- Walks stop after 20,000 files and tell the model to narrow the path or pattern (Q3).
- **Successful tool output is unchanged.** All 36 recordings replay as before, the score snapshot has no diff, and the agent hash is pinned and unchanged. No live runs.
- **Checks:**
  - Locally: 575 tests pass and 9 skip. The skips are the 5 symlink tests, the loans race proof, 2 swap tests Windows can't stage (see deviation 1) and the named-pipe test. ruff and pyright strict are clean.
  - CI (Linux): 582 pass and 2 skip, the Windows-only junction tests. All 17 hardening tests ran there.

## Added
- `RepoRoot.read_checked(relative, *, max_size=None, head=None) -> CheckedFile` (path, size, data), with `FileTooLarge(ToolError)`.
- `sandbox._between(step)`: a private no-op seam called at "opening", "opened" and "checked", so tests can swap a path at an exact moment, with no threads and no sleeps.
- `files.MAX_WALK_FILES = 20_000` and `files.walk_stopped_note()`. `FileList` and `GrepResult` gain `walk_stopped`, defaulting to `False`, so every existing result and output is unchanged.
- New refusal messages, written for the model and never holding an absolute path:
  - "has more than one hard link, so it could be a file from outside the repository. It can't be read."
  - "changed while it was being read."
  - "isn't a regular file."
  - "can't be checked on this file system."
- `tests/tools/test_hardening.py`, 17 tests:
  - 3 for hard links (outside the repo, inside it, and through the checker);
  - 4 for the checked read (contents, size limit, no file ids, named pipes);
  - 4 for the swap race (before the open, after the open, out and back, after the check);
  - 2 for the walk cap;
  - 3 that scan the source for direct file reads;
  - 1 for the default hook.
- ADR-018.

## Changed
- `load_text_lines` (`read_file` and the checker) and `grep` read through `read_checked`. `list_files` sniffs for binaries through it too.
  - `grep` counts a refused file as skipped.
  - `list_files` leaves a refused file out.
- `_walk` returns a `_Walk` (files, stopped) from a generator that yields once per file visited.
- `format_file_list` and `format_grep` add the walk note only when a walk stopped. "No files found." gets the note too.
- `sandbox.is_binary` was removed; nothing used it any more.
- Docs: README (how the tools are confined), architecture ("Checked reads"), PLAN (the backlog item done, the 016 row), journal and handoff.

## Deviations from spec
1. **Three hook points, and one sentence of the spec corrected.** The spec said a swap "after the open" would still read the original bytes. In fact a swap after the open but before the second check is refused, which is correct. Only a swap after the check reads the original bytes, and that's the test that proves reads come from the open file. So the hook has three steps: "opening", "opened" and "checked".
   - **On Windows,** an open file pins the folders above it, so the after-open swaps can't be staged at all. Those 2 tests skip here, saying why, and run in CI on Linux.
2. **The out-and-back test was added after a deliberate break failed nothing.** Switching off the identity comparison failed no test, because every planned swap test left the path pointing outside the repo, and the second path check alone caught that. The identity check only matters when the path is put back before the second check. `test_a_swap_out_and_back_is_caught_by_the_file_identity` stages exactly that. It runs on Windows, and fails when the identity check is off. (The handoff gotcha "a deliberate break that fails nothing is a finding" applied.)
3. **The walk cap sets `walk_stopped`, not `truncated`.** `truncated` keeps its meaning (the list or the matches were cut at their limit). A separate flag means an output line appears only when the cap is hit, so nothing existing changes.
4. **Named pipes** (the third gap above). Open flags include `O_NONBLOCK`, and step 3 refuses anything that isn't a regular file.
5. **`agent/tools.py` is in the direct-read scan too,** beside `tools/files.py` and `checker.py`, since it's the other module that handles tool input.
6. **Break 3 was shown in a Linux container.** Its test can't run on Windows, so I ran the hardening tests on a copy of the repo with the break in place, in Docker (`ghcr.io/astral-sh/uv:python3.13-bookworm-slim`), with the local repo mounted read-only. This was verification only: no dependency, file or setting was added to the project.

## Acceptance criteria
| Criterion | Proved by |
|---|---|
| A hard link to outside is refused by `read_file` and the checker, and absent from `list_files` and `grep` | `test_a_hard_link_to_a_file_outside_is_refused_everywhere`, `test_the_checker_drops_a_finding_quoting_a_hard_linked_file` (run on Windows and Linux) |
| A hard link between two files inside is refused too | `test_a_hard_link_between_two_files_inside_is_refused_too` |
| The swap race is closed | `test_a_swap_before_the_check_completes_is_refused[opening]` (Windows and Linux), `[opened]` (Linux), `test_a_swap_out_and_back_is_caught_by_the_file_identity` (Windows and Linux), `test_a_swap_after_the_check_still_reads_the_checked_file` (Linux) |
| The walk stops at the cap and says so | `test_a_walk_stops_at_the_cap_and_says_so`, `test_an_uncapped_walk_reports_as_before` |
| Every read goes through `read_checked` | `test_no_module_reads_a_file_directly[tools/files.py, checker.py, agent/tools.py]` |
| All 36 recordings replay unchanged, agent hash unchanged, no snapshot diff | `test_committed_recordings.py` (36 replays and the pinned scores), the agent-hash tests in `tests/test_recordings.py`; `git diff main -- tests/snapshots` is empty |
| ADR-018 and docs | This branch |
| pytest, ruff and pyright pass; CI green, including the symlink tests | Local and CI runs above; CI's hardening run is 17 passed, 0 skipped |

**Deliberate breaks:**
1. Identity comparison off: first nothing failed (deviation 2); after the new test, 1 failure.
2. Hard-link check off: 3 failures.
3. Reading from the path instead of the open file: 2 failures, in the Linux container.

Each was undone with a reverse edit and checked with `git status`.

## Review findings (REVIEW_CHECKLIST.md)
- **P1:** confinement is now proved at read time, not only at path-check time. Directory swaps during a walk can at most add names to the candidate list. Each candidate is read through `read_checked` before it's listed or searched, so a name from outside the repo is neither listed nor searched.
- **S6:** size limits are checked on the open file (`fstat`), so a file can't grow between the check and the read.
- **P5:** the tools stay read-only. `os.open` is called with `O_RDONLY` only.
- **O2:** every refusal names the requested path as the model gave it, and never an absolute path. Tested where a refusal can show one.
- **D1:** `CheckedFile` and `_Walk` are frozen dataclasses, not tuples.
- **P2:** no live calls.
- **D7, S10:** no new dependencies.
- Nothing found needing a change.

## Risks
- **A repo that legitimately uses hard links** can't be read through those files. Git never creates them, and the tool caches that do are in ignored folders, so this should be rare (Q2's trade-off).
- **The after-open race tests can't run on Windows.** That's because the attack can't happen there in that form, but it means only CI exercises them. If CI ever stopped running on Linux, they'd go quiet. Mitigation: the out-and-back test, which covers the identity check, runs on both.
- **File systems without stable file ids** (some network shares) are refused outright, rather than trusted.
- **Prompt injection** is still open, by design. It's the backlog item against 010.

## Decisions needing approval
**Answered 2026-12-10: all recommendations accepted.** Auditor PR #14 and portfolio PR #26 are merged; the live case study shows the re-scored precision (checked: rooms reads "Haiku 0.67 and 0.84. Sonnet 0.87 and 1.00.").
1. Deviations 1–6 are accepted.
2. Next: draft spec 010, the PR-comment GitHub Action, including the comment escaping from the backlog.

1. **Accept deviations 1–6?** **Recommend yes.** Deviation 1 corrects the spec's own wording; the rest add tests or narrow behaviour.
2. **What next?** Options:
   - (a) draft spec 010, the PR-comment GitHub Action, including the comment escaping from the backlog;
   - (b) the Sonnet effort sweep (live runs, about $1–2 estimated);
   - (c) the BOM fix (re-records everything).

   **Recommend (a).** Hardening was 010's prerequisite.

## How to see it working
```
uv run pytest tests/tools/test_hardening.py -rs     # 14 run on Windows, 3 skip with reasons
uv run auditor eval                                 # all 9 Haiku feedback recordings replay unchanged
```
To see a refusal yourself, make a hard link with `New-Item -ItemType HardLink -Path samples\loans\repo\x.txt -Target <a file outside>`, run `uv run python -c "from auditor.tools import RepoRoot, read_file; read_file(RepoRoot('samples/loans/repo'), 'x.txt')"`, then delete `x.txt`. Don't commit it.

## Python notes
- **`os.open` and `os.fdopen`** are the low-level open (a raw file descriptor, like `File.OpenHandle` returning a `SafeFileHandle` in .NET) and the wrapper that turns it into a normal file object (like wrapping the handle in a `FileStream`). The flags are ints OR-ed together. `getattr(os, "O_BINARY", 0)` is the Python way to use a flag only where the platform has it: Windows has `O_BINARY`, POSIX has `O_NONBLOCK`.
- **`os.fstat(fd)` and `stat.S_ISREG`** read the open file's metadata: `st_dev`, `st_ino` and `st_nlink` are the volume, file id and link count. .NET's nearest is `GetFileInformationByHandle` through P/Invoke; Python returns it from one cross-platform call, including on NTFS.
- **A module-level function as a test seam.** `sandbox._between` is a no-op that tests replace with `monkeypatch.setattr(sandbox, "_between", hook)`. In C# you'd inject an `Action<string>` or an interface. Python lets a test rebind a module's global, because the call looks the name up at run time. It's idiomatic for a private seam, as long as the production default is a no-op.
- **`ast.parse` and `ast.walk`** read Python source as a syntax tree, like a small Roslyn analyser. `test_no_module_reads_a_file_directly` uses it to forbid `open`, `read_bytes` and `read_text` calls in three modules.
- **A generator yielding a sentinel.** `_candidates` yields `None` for every file visited and the `Path` for each one kept, so `_walk` can count visits without the generator knowing the cap. The C# equivalent would be an `IEnumerable<Path?>` with `yield return null`.
- **`getattr(os, "mkfifo")` in a test** with a `# noqa: B009`. Pyright checks the code as Windows code here, and Windows has no `os.mkfifo`. Calling it through `getattr` keeps the type checker quiet, and the `skipif` stops it running there.
