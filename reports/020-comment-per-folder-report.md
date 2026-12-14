# 020: One Auditor comment per scanned folder — report
Spec: `specs/020-comment-per-folder.md` (approved 2026-12-14; Q1–Q4 recommendations accepted). Branch: `spec/020-comment-per-folder`.

## Summary
- Each scanned folder now gets **its own comment, scratch folder and artefact**, all named by one key: a slug of the path plus 8 hex digits of its SHA-256 (`examples/pr-demo` → `examples-pr-demo-2ba35ff6`).
- **Whole-repo scans are byte-for-byte as before:** the same marker, the same comment and the same `auditor-report` artefact. The comment snapshot didn't move.
- The lookup now compares the **whole first line** with the folder's marker, so one folder's comment can't match another's.
- For a folder, the heading names it: `## Auditor: 2 verified findings in `examples/pr-demo``.
- This fixes three problems, as the spec said:
  - the shared comment;
  - the shared scratch folder, where a second scan could post the first's `result.json`;
  - the shared artefact name, which `upload-artifact` refuses the second time.
- There were no live runs, no new dependencies and no hand demo (Q4). ADR-022 was added.
- **Checks:** 734 tests (27 new). Locally, 725 passed and 9 skipped (the usual Windows skips). ruff, ruff format and pyright strict are clean.

## Added
- In `comment.py`:
  - `folder_key`;
  - `marker_for`;
  - `_folder`, the one path normaliser, now shared with `scanned_paths`.
- `auditor folder-key PATH_PREFIX`. It prints the key, or `repo` for the whole repo.
- The `--path-prefix` option on `auditor find-comment` (default: the whole repo).
- A "Name this scan" step in `action.yml`.
- **ADR-022.**
- **Tests:**
  - `tests/test_comment.py`, 24:
    - the whole repo has no key (6 spellings);
    - spellings of one folder share a key;
    - the slug-and-hash form;
    - five folders whose slugs collide get five keys;
    - a symbol-only folder is its hash;
    - the 40-character cut never leaves `--`;
    - **500 seeded hostile paths:** every key matches `[A-Za-z0-9]+(-[A-Za-z0-9]+)*`, is at most 49 characters, is a valid artefact name, and makes a valid HTML comment;
    - no folder's marker is a prefix of another's;
    - the heading names the folder, and a hostile folder name stays in a code span;
    - whole-repo comments are unchanged (3 spellings);
    - model text can't forge a folder marker;
    - each folder finds its own comment;
    - the marker must be the whole first line;
    - the CLI: `folder-key`, `find-comment --path-prefix`, and `comment --path-prefix`.
  - `tests/test_workflows.py`, 3:
    - each scan has its own scratch folder;
    - each uploads its own artefact;
    - `find-comment` is told the folder.

## Changed
- `render_comment` takes `folder` (default `"."`), and the comment starts with `marker_for(folder)`.
- `find_own_comment` takes `folder`, and matches on the first line, not `startswith`.
- `auditor comment --path-prefix`, which already existed for the changed files, now also picks the marker and the heading.
- `action.yml`:
  - every `OUT` is `${{ runner.temp }}/auditor/${{ steps.key.outputs.key }}`;
  - the scan step creates it;
  - the post step passes `--path-prefix "$PATH_PREFIX"`;
  - the artefact's name and paths use the key.
- `test_the_command_writes_the_comment` now expects `folder="demo"`, since it passes `--path-prefix demo`. It's the one existing test whose expectation changed.
- Docs:
  - architecture (PR comments, the CLI list, the module list);
  - README (a "Scanning more than one folder" example, and `folder-key` in the command reference);
  - PLAN (the 020 row, and the backlog item done);
  - the spec's status, the journal and the handoff.

## Deviations from spec
1. **The scan step runs `mkdir -p "$OUT"` first.** The spec said "the scan step creates the folder". `auditor scan` makes its run folder with `parents=True`, but an explicit `mkdir` keeps `OUT` existing even if the scan dies before writing. Otherwise the next step's `> "$OUT/changed.txt"` would fail with a confusing message.
2. **The artefact name is chosen by a GitHub expression:** `steps.key.outputs.key == 'repo' && 'auditor-report' || format('auditor-report-{0}', ...)`. It's in `with:`, not `run:`, so the env-only rule holds, and a test pins the exact text. It's still logic that only a live run will exercise. The alternative was to print the artefact name from Python as a second output. I chose the standard `&&`/`||` idiom as the smaller change. It's safe here because `'auditor-report'` is never empty.
3. **`folder_key` encodes with `surrogatepass`.** On Linux, Python turns undecodable bytes in arguments into lone surrogates, and a strict UTF-8 encode would crash on them. It doesn't change any key a real path produces.

## Acceptance criteria
| Criterion | Proved by |
|---|---|
| `folder_key`: whole repo `""`; equal spellings; collisions kept apart; `_` is its hash | `test_the_whole_repo_has_no_key` ×6, `test_spellings_of_one_folder_share_a_key`, `test_folders_whose_slugs_collide_get_different_keys`, `test_a_folder_with_no_letters_or_digits_is_its_hash_alone`, `test_a_key_is_a_readable_slug_and_a_hash`, `test_a_long_folder_name_is_cut` |
| Hostile paths: alphabet, ≤ 49, valid artefact name | `test_every_key_is_safe_in_a_comment_a_file_name_and_an_artefact_name` (500 seeded paths plus each piece alone) |
| `marker_for(".") == MARKER`; folder form; no prefix | `test_the_whole_repo_has_no_key`, the hostile-path test, `test_no_folders_marker_is_a_prefix_of_anothers` |
| `render_comment`: marker, heading only for a folder, whole repo unchanged and snapshot unmoved | `test_a_folder_comment_starts_with_its_marker_and_names_the_folder`, `test_a_folder_name_in_the_heading_is_code`, `test_a_whole_repo_comment_is_unchanged` ×3, `test_matches_the_snapshot` (unchanged; `tests/snapshots/comment.md` has no diff) |
| A folder marker can't be forged | `test_model_text_cant_forge_a_folder_marker` |
| `find_own_comment` across folders; first line; `\r` | `test_each_folder_finds_its_own_comment`, `test_the_marker_must_be_the_whole_first_line`; the 019 author and malformed-item tests still pass |
| CLI | `test_the_folder_key_command`, `test_find_comment_is_told_the_folder`, `test_the_command_marks_the_comment_for_its_folder` |
| `action.yml` | `test_each_scan_has_its_own_scratch_folder`, `test_each_scan_uploads_its_own_artefact`, `test_find_comment_is_told_the_folder` (workflows), `test_no_expression_is_spliced_into_a_shell_script[action.yml]`, `test_the_marker_lives_in_python_only` |
| ADR-022 and docs; README still says not run live | ADR-022; architecture, README (the "Not yet run live" note kept), PLAN, journal, handoff |
| pytest, ruff, pyright | 725 passed, 9 skipped; ruff and format clean; pyright 0 errors |

**Tests first:** `test_comment.py` failed at import (no `folder_key`), and the three workflow tests failed on assertion, before any code was written. After the build, one workflow test failed on a quirk of the test helper: `_steps` yields empty pieces for blank lines between steps. My test now skips them. The older tests never indexed into a step, so they never hit it.

**Deliberate breaks** (by script, with the original bytes written back afterwards and checked):

| Break | Failed |
|---|---|
| `marker_for` ignores the folder | 5: each folder finds its own, the hostile-path test, `find-comment --path-prefix`, the forge test, no-prefix |
| Back to `startswith` | 1: the marker must be the whole first line |
| No hash in the key | 4: slug-and-hash, the long-name cut, collisions, no-prefix |

The `startswith` break fails one test. Following the handoff's rule, I checked whether the behaviour lives in two places. It doesn't: it's one comparison in `find_own_comment`, and that test is dedicated to it.

## Review findings (REVIEW_CHECKLIST.md)
- **S3:** no string-built commands from model or user input:
  - the folder reaches the shell only through `env:` (`PATH_PREFIX`);
  - the key is printed by our own code from `[A-Za-z0-9-]`, so it's safe as a path segment and in an artefact name;
  - the marker never appears in `action.yml`.
- **S6 / P1:** the key is used in a path under `$RUNNER_TEMP`. It can't hold `/`, `\` or `..`, so it can't climb out. The folder itself is still confined by the scan's own path guard, unchanged.
- **S7 / O2:** no secrets. `GH_TOKEN` stays in the steps that run `gh`.
- **P3:** unchanged. Only kept findings are rendered. The marker and the heading's folder come from the workflow's own input, not the model. The folder is shown in a code span all the same.
- **D1:** `folder_key` and `marker_for` return `str`, which is all they are. No tuples or dicts.
- **D2:** no new settings. The key comes from the existing `path` input.
- **ADR-019's untested-live caveat still stands.** The README and ADR-022 say so.

## Risks
- **The new shell lines are untested live:** the "Name this scan" step, and the artefact-name expression (deviation 2). The Python they call is tested, and a test pins the text of each.
- **Folder comments made under 019** carry the bare marker, which now means the whole repo. The next scan of that folder on that PR adds a new comment. Only the demo comment on closed PR #16 is affected.
- **Renaming the scanned folder** gives it a new key, so it gets a new comment, and the old one stays. That's expected, but worth knowing.

## Decisions needing approval
**Answered 2026-12-14:** CI passed on PR #22.
1. Deviations 1–3 are accepted.
2. Next: not yet decided.

1. **Accept deviations 1–3?** **Recommend yes.** All three are small, and 2 is pinned by a test.
2. **Next.** The free backlog is now empty except the rooms capacity hole, which needs a run to report it first. The options:
   - (a) the Sonnet effort sweep (live: I'd estimate the usage first);
   - (b) a post: a draft, or a journal angle;
   - (c) the rooms capacity hole (live, to see whether any model reports it).

   **Recommend (b).** It's free, and there are four drafts waiting.

## How to see it working
```
uv run pytest tests/test_comment.py -k "folder or marker or first_line" -v
uv run auditor folder-key examples/pr-demo     # examples-pr-demo-2ba35ff6
uv run auditor folder-key .                    # repo
uv run auditor comment runs/<scan>/result.json --path-prefix examples/pr-demo --out c.md
#   c.md starts: <!-- auditor:pr-comment folder=examples-pr-demo-2ba35ff6 -->
#                ## Auditor: 2 verified findings in `examples/pr-demo`
```

## Python notes
- **`hashlib.sha256(data).hexdigest()`** hashes bytes and returns lowercase hex. It's `Convert.ToHexStringLower(SHA256.HashData(bytes))` in .NET. Python strings aren't bytes, so `path.encode("utf-8")` comes first, just as `Encoding.UTF8.GetBytes` would.
- **`PurePosixPath`** is path arithmetic with no file system: it never touches disk. It normalises `./a/b/` to `a/b`, which is why one function can serve the key, the heading and `scanned_paths`. .NET's nearest is `Path.GetRelativePath` and friends, but those follow the OS's separator. `PurePosixPath` always uses `/`, whatever machine it runs on.
- **`random.Random(20)`** is a seeded generator of its own, so the hostile-path test makes the same 500 paths on every run. It's `new Random(20)` in C#. The module-level `random.choice` shares one global generator, which a seeded test shouldn't touch.
- **`str.removeprefix` / `str.removesuffix`** (3.9+) drop an exact prefix or suffix if it's there. Unlike `strip`, they don't treat the argument as a set of characters. `"abc-->".rstrip("->")` would also eat a trailing `-` of the text. There's no single .NET method; you'd write `s.EndsWith(x) ? s[..^x.Length] : s`.
- **`re.ASCII`** makes `\w`, `\d` and friends match ASCII only. The slug's pattern is an explicit `[^A-Za-z0-9]`, so the flag is belt and braces here. It's like `RegexOptions.ECMAScript` in .NET.
- **`errors="surrogatepass"`** (deviation 3) lets `encode` write lone surrogates instead of raising. Python decodes undecodable bytes in Linux file names into those (PEP 383). .NET has no direct equivalent, because its strings never decode file names that way.
