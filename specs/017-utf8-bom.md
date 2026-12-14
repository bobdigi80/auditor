# 017: Strip a leading UTF-8 BOM, and keep recording paths relative
Status: Built (2026-12-14), with one deviation: the checker already kept a quote of line 1 (see the report). Approved (2026-12-14). Q1–Q2: recommendations accepted (BOM fixtures written into `tmp_path`; a recording outside the working directory is labelled `<sample>/<file name>`).

## Goal
Make the tools and the checker treat a file that starts with a UTF-8 byte order mark (BOM) the same as one that doesn't, so a correct quote of line 1 of such a file is kept. BOMs are common in real .NET code. While in this area, fix `EvalRun.recording` so it's never an absolute local path. Both items come from the PLAN "Later / maybe" backlog.

## Scope
- **One decoder for file text.** A new `decode_text(data: bytes) -> str` in `tools/files.py` decodes with Python's `utf-8-sig` codec (errors replaced, as today). That codec drops a BOM only at the very start and leaves everything else as plain UTF-8. `load_text_lines` (used by `read_file` and the checker) and `grep` both call it. Today they each call `data.decode("utf-8", ...)` separately, so the BOM fix would otherwise need to be made twice (the 013 lesson: behaviour in two places).
- **`EvalRun.recording` is always relative.** Today it's `path.as_posix()`, which is absolute when `--recordings-dir` is. After the change it's relative to the working directory when the recording is inside it (so the default `tests/recordings/...` is unchanged), and otherwise `<sample>/<file name>` (Q2). This applies both to replayed recordings and to the ones saved by `--live --record`. The "no recordings in ..." problem message gets the same treatment.
- Docs: architecture (repo tools, eval), README if it mentions either behaviour, PLAN (both backlog items marked done, and the BOM item's "re-records everything" note corrected), journal and handoff. No new ADR: this doesn't change any decision. ADR-008's matching rules are unchanged; only the text they see loses an invisible character.

## Out of scope
- UTF-16 and UTF-32 files (with or without a BOM). They contain NUL bytes, so the binary sniff already refuses them, and that stays true.
- BOMs anywhere other than the start of a file, and other invisible characters (zero-width spaces, non-breaking spaces) in a line or a quote.
- Any change to a prompt or a tool's description, so the agent hash and every recording stay as they are (see Design).
- Answer keys (TOML, ours) and `auditor comment`'s `--changed` file. They're not read through these tools.
- The `docs/results/` tables and older reports, which quote recording paths as they were.

## Design

### Why no recording goes stale
PLAN says the BOM fix "makes every recording stale (a re-record)". That's true only if a scanned file has a BOM. I checked: **no file under `samples/` or `examples/` starts with one** (`grep -rlI $'^\xEF\xBB\xBF' samples examples` finds nothing). So:
- `read_file`, `grep` and the checker give byte-for-byte the same output for every sample file;
- no prompt or tool description changes, so `agent_hash` is unchanged;
- all 36 committed recordings replay with the same tool results and the same scores, and `tests/snapshots/recordings.scores.json` has no diff.

The build proves this with the existing committed-recordings test and an unchanged agent-hash pin. If either moves, I stop and raise it rather than re-recording.

### What the model and the checker see
| File starts with | `read_file` line 1 today | After |
|---|---|---|
| no BOM | `using System;` | `using System;` (unchanged) |
| UTF-8 BOM | `\ufeffusing System;` (an invisible character the model never copies) | `using System;` |

`checker.normalise` doesn't remove `\ufeff`, because Python doesn't count it as whitespace. So a correct quote of line 1 today fails with "quote not at the cited line". After the change it matches. `grep` line numbers and match text follow the same rule. Line counts don't change, because a BOM is never a line of its own.

### Recording labels
A small helper in `evals/runner.py`, `_label(path, sample)`, returns the path relative to `Path.cwd()` when it's inside it, otherwise `f"{sample}/{path.name}"`. It's used for both `EvalRun.recording` assignments and the "no recordings" message. `eval.md`'s table column (`reporting.py:232`) prints whatever is stored, so it follows automatically.

## New dependencies needing approval
None. `utf-8-sig` is in the standard library.

## Live API use and cost
None. Every check uses `tmp_path` fixtures, the fake client or committed recordings.

## Acceptance criteria
- [ ] `read_file` on a file starting with a UTF-8 BOM returns line 1 without `\ufeff`, and the same line count as the file without its BOM.
- [ ] `grep` finds a pattern on line 1 of a BOM file, reports it as line 1 and shows no `\ufeff`.
- [ ] The checker keeps a finding whose evidence quotes line 1 of a BOM file exactly. The same finding fails today (the test is written first and seen to fail).
- [ ] A `\ufeff` anywhere other than the start of a file is kept as it is.
- [ ] A UTF-16 file with a BOM is still refused as binary.
- [ ] `load_text_lines` and `grep` both decode through `decode_text`, and nothing else in `tools/`, `checker.py` or `agent/tools.py` calls `.decode(` on file data. This is a source-scanning test like `test_no_module_reads_a_file_directly`.
- [ ] The agent hash is unchanged, all 36 committed recordings replay unchanged, and `recordings.scores.json` has no diff.
- [ ] With an absolute `--recordings-dir` outside the working directory, `EvalRun.recording` in `eval.json` and the problem message contain no drive letter or absolute path. With the default, `recording` is still `tests/recordings/<sample>/<file>`.
- [ ] Architecture, README (if affected), PLAN, journal and handoff updated.
- [ ] pytest, ruff (lint and format) and pyright pass.

## Test plan
Tests first, as CLAUDE.md asks for tools and the checker. The BOM files are written in `tmp_path` by the tests (`b"\xef\xbb\xbf" + ...`), never committed (Q1). The checker test goes through `checker.check` with a real `RepoRoot`. The recording-path tests drive `run_eval` in replay mode, with a copy of one committed recording in an absolute `tmp_path` directory, and in live-fake mode with `--record`. For the review: a deliberate break (switch `decode_text` back to `utf-8`) must fail the read, grep and checker tests, not just one of them.

## Risks and open questions
- **Q1. Where the BOM fixtures live.** Options:
  - (a) written by the tests into `tmp_path`;
  - (b) a committed fixture file under `tests/fixtures/`.

  **Recommend (a).** Editors and git settings can silently add or strip a BOM in a committed file, and the test would then pass for the wrong reason. Bytes written by the test can't drift.
- **Q2. The label for a recording outside the working directory.** Options:
  - (a) `<sample>/<file name>` (relative to the recordings dir);
  - (b) the file name only;
  - (c) refuse an absolute `--recordings-dir` outside the working directory.

  **Recommend (a).** The sample and file name identify the recording without leaking a local path. (c) would break a legitimate use: replaying into a scratch folder, which the handoff's results-table recipe uses for `--out`.
- **Risk: a future sample with a BOM.** After this, a BOM in a sample would be invisible to the model, which is the point. The pinned agent hash and replay tests would show nothing either, because tool output stays clean.
