# 017: Strip a leading UTF-8 BOM, and keep recording paths relative — report
Spec: `specs/017-utf8-bom.md` (approved 2026-12-14; Q1–Q2 recommendations accepted). Branch: `spec/017-utf8-bom`.

## Summary
- File text is now decoded in one place, `tools/files.decode_text`, using Python's `utf-8-sig` codec. A file that starts with a UTF-8 BOM reads exactly like the same file without one, in `read_file`, `grep` and the checker.
- `EvalRun.recording` and the "no recordings" problem never contain an absolute local path. The default output (`tests/recordings/<sample>/<file>`) is unchanged.
- **The spec's main premise was partly wrong** (deviation 1). The checker already kept a quote of line 1 of a BOM file. What the fix really changes is what the model sees: `read_file` and `grep` showed it an invisible `\ufeff` at the start of line 1.
- No live runs and no re-recording. The agent hash is unchanged, all 36 recordings replay unchanged, and `recordings.scores.json` has no diff.
- **Checks:** 661 tests (652 passed and 9 skipped locally, the usual Windows skips). ruff, ruff format and pyright strict are clean.

## Added
- `decode_text(data: bytes) -> str` in `src/auditor/tools/files.py`.
- `_relative`, `_label` and `_folder_label` in `src/auditor/evals/runner.py`.
- `tests/tools/test_bom.py` (10 tests, counting parametrised cases). It covers:
  - `read_file` on a BOM file;
  - `grep` on line 1 of a BOM file;
  - the checker keeping a quote of line 1;
  - a BOM after the start of a file being kept;
  - only one leading BOM being dropped;
  - UTF-16 still being binary;
  - bad bytes still being replaced;
  - a source scan proving nothing else in `tools/files.py`, `checker.py` or `agent/tools.py` calls `.decode(`.

  All BOM bytes are written by the tests into `tmp_path` (Q1).
- 3 tests at the end of `tests/test_eval.py`:
  - a recording outside the working directory is `loans/<file>` in both live and replayed `eval.json`, and neither file nor `eval.md` holds the temporary path;
  - a recording inside the working directory is relative to it;
  - the "no recordings" problem names no local path.

## Changed
- `load_text_lines` and `grep` call `decode_text` instead of each calling `data.decode("utf-8", errors="replace")`.
- `EvalRun.recording`'s docstring now says what it holds.
- Docs: the architecture (status line, a "One decoder" bullet under repo tools, `EvalRun.recording` under eval models), PLAN (spec 017 row, both backlog items marked done, with the BOM item's wrong claims corrected), the spec's status, the journal and the handoff. README is unchanged: it mentions neither behaviour.

## Deviations from spec
1. **The checker already kept a quote of line 1 of a BOM file.** The spec's goal and one acceptance criterion said that quote "fails today", and the test written first was meant to prove it. It passed before the fix.
   - `_quote_starts_at` (`checker.py:167`) joins the quote's lines and the code's lines and does a substring match. Under ADR-008, a quote's first line need only be the *end* of a code line, and `using System;` ends `\ufeffusing System;`. Line 1 can only ever be a quote's first line, so the BOM never got in the way.
   - The PLAN backlog item (from spec 007, Q5) made that claim, and I copied it into the spec without testing it.
   - I stopped and raised it, and you chose to build as scoped. The checker test stays as a guard and says in its docstring that it passed before 017.
   - The real effect is on the model's view. `read_file` and `grep` showed `\ufeff` on line 1 (both tests failed before the fix), and the model had no way to know the character was there.
2. **The "no recordings" message names its folder as `<sample>/ under --recordings-dir`** when the folder is outside the working directory. The spec said the message "gets the same treatment" as file labels. Applied to a folder, `<sample>/<file name>` would have given `loans/loans`, so the folder gets its own wording.
3. **A test bug, fixed before the commit:** the UTF-16 test first grepped for `hello`, which the conftest repo's `main.py` also contains. It now uses words found nowhere else.

## Acceptance criteria
| Criterion | Proved by |
|---|---|
| `read_file` on a BOM file: line 1 without `\ufeff`, same line count | `test_read_file_drops_a_leading_bom` |
| `grep` finds line 1 of a BOM file, as line 1, with no `\ufeff` | `test_grep_finds_line_one_of_a_bom_file` |
| The checker keeps a quote of line 1 ("fails today": **not met**, see deviation 1) | `test_the_checker_keeps_a_quote_of_line_one` (passes, before and after) |
| A `\ufeff` after the start is kept | `test_a_bom_after_the_start_is_kept`, `test_only_one_leading_bom_is_dropped` |
| UTF-16 with a BOM is still binary | `test_a_utf16_file_is_still_binary` |
| Only `decode_text` decodes file data | `test_file_text_is_decoded_in_one_place` ×3 |
| Agent hash unchanged; 36 recordings replay unchanged; no snapshot diff | `test_without_feedback_the_agent_hash_is_unchanged` and the other hash pins; `tests/test_committed_recordings.py`; `git status` shows nothing under `tests/snapshots/` |
| No absolute path with an outside `--recordings-dir`; default unchanged | `test_a_recording_outside_the_working_folder_is_named_by_sample_and_file`, `test_the_no_recordings_problem_names_no_local_path`, `test_a_recording_inside_the_working_folder_is_relative_to_it` |
| Docs updated | architecture, PLAN, spec, journal, handoff (README not affected) |
| pytest, ruff, pyright pass | 652 passed, 9 skipped; ruff and format clean; pyright 0 errors |

**Tests first:** before the fix (with `decode_text` in place but still plain `utf-8` and unwired), 9 of the new tests failed. Two of those failures were my UTF-16 test bug (deviation 3) and an assertion that also caught the `report:` line naming `--out`, which I narrowed to the problem line.

**Deliberate breaks** (each made by a script that saves and writes back the original bytes):
| Break | Tests that failed |
|---|---|
| `decode_text` back to plain `utf-8` | 4: the read, grep, one-BOM and bad-bytes tests |
| `grep` decoding on its own again | 2: the grep test and the one-decoder source scan |
| `_label` back to `path.as_posix()` | 2: both recording-label tests |

Each break failed more than one test, so the behaviour doesn't live in two places (the 013 lesson). The checker test fails under none of them, which is deviation 1 again.

## Review findings (REVIEW_CHECKLIST.md)
- **P1 / S6:** unchanged. Every read still goes through `RepoRoot.read_checked`, and `test_no_module_reads_a_file_directly` still passes. Decoding happens after the checked read.
- **P2:** no test calls a model. The eval tests use the fake agent, and the replay is guarded by `refuse_agent`.
- **P3:** unchanged. The checker sees the same text the model does, which is now a little cleaner.
- **S7 / O2:** improved. `eval.json`, `eval.md` and the problem message no longer hold an absolute path from `--recordings-dir`. The `report:` line still prints the `--out` path, which the user chose. That goes to the terminal, not to a file.
- **D1:** `decode_text` returns a plain `str`, which is right for a decoder. The labels are strings, as `EvalRun.recording` already was.
- **D6:** `_relative` reads `Path.cwd()`, which is process state. It's the same base that `RECORDINGS_DIR` (a relative path) already depends on, so this adds no new global. The test pins it with `monkeypatch.chdir`.
- **Process:** the Write tool turned `"\ufeff"` escapes in my test file into literal invisible BOM characters. My first `sed` fix then wrote `Feff`, because GNU sed reads `\u` in a replacement as "uppercase the next character". A Python script with `chr(92)` fixed it, and a check confirmed no non-ASCII characters were left. The same thing had happened, unnoticed, in the spec itself: its draft and approval commits held 5 invisible BOM characters where the text meant the escape. The build commit fixes them, and a search of `specs`, `reports`, `docs`, `src`, `tests` and the README finds none left. It's in the handoff's gotchas.

## Risks
- **A future sample whose files have a BOM** would now look clean to the model, which is the point. Nothing would flag that the sample has one: `tests/test_samples.py` already refuses BOMs in samples, so this can only happen if that rule is relaxed.
- **`_relative` depends on the working directory.** Running `auditor eval` from a subfolder gives labels relative to that subfolder. That's the same base `--recordings-dir`'s default already assumes.

## Decisions needing approval
**Answered 2026-12-14:** PR #17 merged.
1. Deviations 1–3 are accepted.
2. Next: `also` locations on known extras (spec 018).

1. **Accept deviations 1–3?** **Recommend yes.** Deviation 1 was already decided when you chose to build as scoped; this records it. Deviations 2 and 3 are small.
2. **Next item.** Options:
   - (a) **marker-based PR-comment lookup** (approved for the backlog). It's free to build, but like the rest of the Action it can't be tried live without an API key;
   - (b) **`also` locations on known extras.** It's an answer-key schema change, re-scored from recordings, with no live runs;
   - (c) **the Sonnet effort sweep.** This is live use of your Pro allowance. I'd estimate it in the spec before asking.

   **Recommend (b).** It's free, and it fixes a scoring wrinkle that is on the record (invoicing E02 counting as a near miss of B09).

## How to see it working
```
uv run pytest tests/tools/test_bom.py -v        # the BOM behaviour
uv run auditor eval --recordings-dir "$TEMP/rec" --out "$TEMP/out" loans
                                                # with no recordings there: the PROBLEM line says "in loans/ under --recordings-dir."
uv run auditor eval                             # unchanged: recordings named tests/recordings/<sample>/<file>
```

## Python notes
- **The `utf-8-sig` codec** decodes UTF-8 and drops one BOM at the very start, if there is one. Plain `utf-8` keeps it as `\ufeff`. In .NET, `File.ReadAllText` detects and drops a BOM by default (`detectEncodingFromByteOrderMarks`), but `Encoding.UTF8.GetString(bytes)` keeps it. Python makes the choice explicit in the codec's name. `errors="replace"` is like a `DecoderReplacementFallback`.
- **`str.isspace()` is False for `\ufeff`,** so `.strip()` and the regex `\s` leave it alone. That's why a BOM silently survives normalising. .NET's `char.IsWhiteSpace('\ufeff')` is also false.
- **`Path.relative_to(other)` raises `ValueError`** when the path isn't under `other`. .NET's `Path.GetRelativePath` never throws and returns a `..\..\` path instead. Catching the exception to mean "outside" is the Python way of doing it ("easier to ask forgiveness than permission"). Python 3.12 added `walk_up=True` for the .NET behaviour.
- **`a or b` as a fallback:** `_relative(path) or f"..."` returns the right-hand side when the left is `None` (or empty). It's close to C#'s `??`, but it also falls through on `""`, `0` and `[]`, which is fine here because a relative path is never empty.
- **The `ast` module** parses Python source into a syntax tree a test can walk. `test_file_text_is_decoded_in_one_place` uses it to find every `.decode(` call outside `decode_text`. It's like writing a Roslyn analyser as a unit test.
- **`monkeypatch.chdir(path)`** changes the working directory for one test and restores it afterwards. The C# version is `Directory.SetCurrentDirectory` in a try/finally, with the same risk that it's process-wide, which is why pytest owns the undo.
