# 016: Harden the tools for untrusted repos
Status: Built (2026-12-10). Approved 2026-12-10, as drafted: Q1–Q3 recommendations stand (in-process only, no Docker; refuse every hard-linked file; a walk cap of 20,000 entries).

## Goal
Close the two confinement gaps the 002 report left open (a hard link to a file outside the repo, and a path swapped for a link between the check and the read), so the tools stay confined to the target repo when that repo was written by someone else. Spec 010's GitHub Action scans other people's pull requests, so it needs this first.

## Scope
- **One safe way to open a file.** Every byte the tools read goes through one new function, which:
  - resolves and checks the path as today;
  - opens it;
  - proves that the open handle is the file the check approved.
- **Hard links refused.** A file with more than one link is treated as not there: `list_files` and `grep` skip it, and `read_file` refuses it with a clear message.
- **A cap on how much a walk visits** (Q3), so a repo with hundreds of thousands of files can't stall `list_files` or `grep`.
- Tests for each gap, including a deterministic test of the race through a seam.
- Docs: ADR-018 (extends ADR-004), architecture, README (security notes), PLAN (the backlog item done), journal and handoff.

## Out of scope
- **A Docker sandbox** for the whole scan (Q1).
- **Prompt injection.** Code in the scanned repo can tell the model what to say. The tools are read-only, and the checker verifies every quote, so injected text can't read outside the repo or invent evidence. It can still shape a finding's free text (title, explanation, fix). That matters when 010 posts findings publicly, so it belongs in spec 010, where the comment is rendered (see Risks).
- Running code from the target repo (still the backlog's Docker item).
- Any change to the tool descriptions, the prompts or the output of a successful call. So the agent hash doesn't change and no recording goes stale.

## Design

### The gaps, concretely
1. **Hard link.** `repo/notes.txt` is a hard link to `C:\Users\someone\secrets.txt`. It's an ordinary file inside the root, so `resolve` accepts it, and `read_file` returns the secret. Making one needs write access to the repo and the same volume. A cloned repo can't carry hard links (git doesn't store them), but a repo extracted from an archive, or prepared on the scanning machine, can.
2. **Swap between check and read.** `resolve("src/app.py")` checks the path; then, before `read_bytes`, another process replaces `src` with a symlink or junction to a folder outside. The read follows it. The agent can't write, so this needs a second, hostile process on the machine.
3. **Walk size.** `_walk` visits every file under the root before `MAX_PATHS` cuts the list. On a huge repo, each tool call can take minutes.

### `open_checked` (in `tools/sandbox.py`)
```python
def open_checked(self, relative: str) -> CheckedFile   # RepoRoot method
```
1. `target = self.resolve(relative)`: the existing checks.
2. Open `target` for reading (binary).
3. `fstat` the open handle. Refuse if it isn't a regular file, or if `st_nlink > 1`: "'notes.txt' has other hard links, so it might be a file outside the repository. It's skipped."
4. **Re-resolve** `relative` (the path may have changed since step 1) and `stat` the result. The handle's `(st_dev, st_ino)` must equal the re-resolved path's, and the re-resolved path must still pass every check in `resolve`. Otherwise refuse with "'src/app.py' changed while it was being read."
5. Return a `CheckedFile`: the display path, the size from `fstat`, and the bytes, read from the **handle**, never from the path again.

Why this closes the race: whatever the path pointed at in between, the bytes come from the handle, and step 4 proves the handle is the file that the path inside the root now names. A swap before step 2 opens the outside file, and step 4 sees a different identity or a path outside. A swap after step 2 doesn't affect what the handle reads. This works the same on Windows and Linux, with no `O_NOFOLLOW` (which Windows doesn't have). I checked on this machine that Python fills `st_ino`, `st_dev` and `st_nlink` from both `os.stat` and `os.fstat` on NTFS, and that `os.link` needs no special privilege.

### Callers
- `load_text_lines` (`read_file` and the checker) reads through `open_checked`.
- `grep` reads each walked file through `open_checked`. Refused files count as skipped, as today's oversized ones do.
- `list_files` and `_is_binary_or_unreadable` check the binary sniff through `open_checked` too. A file refused for any reason isn't listed, as an unreadable file isn't today.
- `_walk` keeps its directory rules (don't enter symlinked or junctioned folders). It now stops after `MAX_WALK_FILES` entries and reports that it stopped (Q3).

### Output
- Successful calls are byte-for-byte unchanged, so all 36 recordings replay as they are.
- New `ToolError` messages, written for the model with no absolute path, for a hard-linked file, a file that changed mid-read and a walk that hit its cap.
- `list_files` and `grep` already report `truncated`. A walk cap sets it and adds "stopped after visiting 20,000 files; narrow the path or pattern".

## New dependencies needing approval
None.

| Package | Version | Licence | Why |
|---|---|---|---|

## Live API use and cost
None. The tool output for every committed recording is unchanged, and replaying them is the regression test.

## Acceptance criteria
- [ ] A hard link inside the repo to a file outside it is refused by `read_file` and the checker, and is absent from `list_files` and `grep` (tested on Windows and Linux; `os.link` needs no privilege).
- [ ] A hard link between two files inside the repo is refused too, with the same message (nothing can tell the two cases apart).
- [ ] The swap race is closed: a test hook between check and open replaces a folder with a link to outside, and the read is refused. A hook after the open does the same, and the read returns the original bytes, not the outside file's. Symlink cases skip without the privilege; junction cases run on Windows.
- [ ] The walk stops at `MAX_WALK_FILES` and says so (tested with a lowered cap).
- [ ] Every read path in `tools/` and the checker goes through `open_checked`. A test fails if `tools/files.py` or `checker.py` calls `read_bytes`, `read_text` or `open` directly.
- [ ] All 36 recordings replay unchanged, the agent hash is unchanged, and the snapshot has no diff.
- [ ] ADR-018; architecture, README, PLAN, journal and handoff updated.
- [ ] pytest, ruff and pyright pass; CI green, where CI runs the symlink tests this machine skips.

## Test plan
- Tests first in `tests/tools/test_sandbox.py` and the tool tests:
  - hard links (outside and inside the repo);
  - `CheckedFile` contents and size;
  - refusal messages with no absolute path;
  - the walk cap, using a monkeypatched `MAX_WALK_FILES`.
- **The race, deterministically:** `open_checked` gets a private hook point between its steps (a module-level `_between` function, a no-op in production, monkeypatched in tests), so a test can swap the path at exactly the dangerous moment. No threads and no sleeps.
- The read-path test: an AST scan of `tools/files.py` and `checker.py` for direct file reads.
- The committed recordings replay (existing test) and the agent hash pin (existing test).
- Deliberate breaks:
  - skip the identity comparison in step 4: the race test must fail;
  - drop the `st_nlink` check: the hard-link tests must fail;
  - read from the path instead of the handle: the "hook after the open" test must fail.

## Risks and open questions
- **Q1. Docker.** PLAN's backlog item named a network-less Docker sandbox as the likely fix. Options:
  - (a) **in-process only** (this spec);
  - (b) also run whole scans in a container;
  - (c) container only.

  **Recommend (a).** The two gaps are fixable where they live, and testable on this machine. Docker would add a daemon dependency and container auth for the Claude Code subprocess, and slower tests, without closing anything (a) leaves open. In 010 the GitHub Actions runner is already a throwaway VM. Docker stays in the backlog for its real job: running a target's tests.
- **Q2. Hard links between two files inside the repo** get refused too, because a link count can't say where the other link is. Options:
  - (a) refuse every file with `st_nlink > 1`;
  - (b) allow them when the scan is of our own samples.

  **Recommend (a).** Git checkouts don't create hard links, tool caches that do (`node_modules`, `.venv`) are in ignored folders already, and one rule is easier to trust than a mode.
- **Q3. Walk cap.** Options:
  - (a) `MAX_WALK_FILES = 20_000` entries visited per call, reported as truncation;
  - (b) a time limit;
  - (c) no cap.

  **Recommend (a).** It's deterministic, so tests and recordings can't vary with machine speed. 20,000 is 20 times `MAX_PATHS`, and far beyond any sample (the largest, rooms, has 25 files).
- **Risk: prompt injection in 010.** Out of scope here, but it's the next thing an untrusted repo can do. When 010 posts findings, the comment should escape Markdown, strip mentions and links from model text, and show evidence only as code blocks. I'll put this in PLAN against 010.
- **Risk: a filesystem without stable inode numbers** (some network shares report 0) would make every identity check pass trivially. Mitigation: if `fstat` reports `st_ino == 0`, refuse with a clear message rather than pass. It doesn't apply to NTFS, ext4 or the Actions runners.
- **Risk: the gotcha from 002.** Windows symlink tests skip here without Developer Mode, so CI (Linux) is the only place they run. Junction tests cover the Windows side.
