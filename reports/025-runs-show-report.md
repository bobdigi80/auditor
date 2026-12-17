# Report: 025 `auditor runs` and `auditor show`
Date: 2026-12-16

## Summary
Two read-only commands for the scans a repo already has:
- `auditor runs` lists them newest first: id, start time (UTC), status, model, kept and dropped counts, estimated cost.
- `auditor show` prints one again, the latest by default, exactly as `scan` printed it. Both go through one shared function, and a test checks the output line for line. `--open` opens its page.

Because a repo can plant a `result.json` in its own `.auditor/` folder, every file is size-capped and validated, links are refused or skipped, run ids can't climb out of the runs folder, and everything printed is made safe. Building that found a real gap: the summary lines `scan` prints never made the *model name* safe. That's harmless when the name comes from our own settings, not when it comes from a planted file. Every summary line is now made safe, so `scan`, `show`, `report.md` and the page header all gain from it.

There are no new dependencies, no ADR (Q3), no recording stale, all snapshots unchanged, and nothing run live. On this morning's demo run, `show` reprinted the original output exactly.

## Added
- `src/auditor/runs.py`:
  - `RunSummary`, `RunError`, `runs_folder`, `load_result`, `list_runs`, `find_run`;
  - `run_lines` (the table), `run_records` and `result_json` (ASCII-only JSON);
  - `MAX_RESULT_BYTES` (10 MB).
- `cli.runs` and `cli.show`; `cli.print_result` (the end of `scan`'s output, now shared) and `cli.report_file` (`report.html`, or `report.md` for a run from before 022).
- `reporting.check_output_folder` (021's link checks, without creating anything) and `reporting.is_link` (was `_is_link`).
- Tests:
  - `tests/test_runs.py` (19): listing, ordering, skipping (no file, bad JSON, wrong shape, over the cap), latest, id and path, unsafe ids, an id that would climb out, linked folders (Windows junctions, so they run here), the table, hostile text;
  - `tests/test_cli_runs.py` (18): both commands end to end, `--out`, `--json`, `--open` with and without a page, exit codes, scan then show giving the same stdout, hostile text in all four outputs, and no file changed.

## Changed
- `cli.scan` ends with `print_result` and `report_file`; its output is unchanged (the existing terminal tests pass as they were).
- `reporting.ensure_output_folder` calls `check_output_folder`. Its message now says "isn't a folder Auditor can use" rather than "can write to", since reading uses it too.
- `reporting.summary_lines` returns every line through `safe_text` (deviation 1).
- README (two lines in "Use it on your own code" and two command-reference sections), architecture (a component line and a data-flow section), PLAN (the spec table, and the backlog item marked done), the spec's status.

## Deviations from spec
1. **`summary_lines` now makes every line safe.** The spec required printed text to go through `safe_text`, and assumed `scan`'s output already did. The hostile-text test showed the model name, effort and status detail weren't, so a planted `result.json` sent an escape code and a bidi override through `show`. For `scan` the model name comes from our own settings, but the status detail can quote an SDK error. The fix is at the source, so `scan`, `show`, `report.md` and the page header are all covered. For ordinary text `safe_text` changes nothing, and no snapshot moved.
2. **The link-check message** reads "isn't a folder Auditor can use; use --out." (was "can write to"), since `runs` and `show` read through the same check. The tests match "isn't a folder", so none changed.
3. **`show` exits 0 whatever the run's status.** The spec didn't say. `show` reports on a past run, so a capped or failed run is shown, not failed, and the status is in the first line.
4. **One build commit,** as in 023 and 024: `cli.py` and `reporting.py` carry the shared pieces and the new commands together.

## Acceptance criteria
- [x] `runs` lists valid runs newest first with all fields, then the count and skipped count: `test_runs_are_listed_newest_first`, `test_the_table_has_a_header_and_a_row_per_run`, `test_runs_lists_a_repos_runs_newest_first`, `test_runs_says_how_many_folders_it_skipped`.
- [x] No `result.json`, an invalid one, or one over 10 MB is skipped and counted: `test_folders_without_a_valid_result_are_skipped_and_counted`.
- [x] No runs: "No runs in <folder>." and exit 0: `test_a_missing_or_empty_runs_folder_has_no_runs`, `test_no_runs_says_so_and_exits_0`.
- [x] `runs --json`: `test_runs_json_lists_the_same_fields`.
- [x] `show` latest, by id and by path, and the same lines as `scan`: `test_latest_is_the_newest_run`, `test_a_run_by_id_and_by_path`, `test_show_by_id_and_by_path`, `test_show_prints_what_scan_printed`.
- [x] `show --open` (page or Markdown) and `show --json`: `test_show_open_launches_the_page_or_the_markdown` (2), `test_show_names_report_md_for_a_run_without_a_page`, `test_show_json_prints_the_validated_result`.
- [x] Unknown or unsafe ids and no runs exit 1, naming the folder: `test_an_unknown_or_unsafe_id_names_the_folder` (5), `test_an_id_never_climbs_out_of_the_runs_folder`, `test_show_an_unknown_run_exits_1_naming_the_folder` (3), `test_show_with_no_runs_exits_1`, `test_latest_with_no_runs_names_the_folder`, `test_a_path_without_a_valid_result_is_refused`.
- [x] Hostile text reaches neither command, in the table, `show`, or either JSON output: `test_hostile_text_in_a_planted_result_never_reaches_the_table`, `test_hostile_text_in_a_planted_result_reaches_neither_command`.
- [x] Linked `.auditor` or `.auditor/runs` refused, a linked run folder skipped: `test_a_linked_output_folder_is_refused` (both modules), `test_a_linked_run_folder_is_skipped`. Windows junctions need no privilege, so these ran here too.
- [x] Read-only: `test_neither_command_changes_any_file` (file list and modification times before and after).
- [x] `pytest` (858 passed, 10 skipped), `ruff check`, `ruff format --check` and `pyright` (0 errors) pass. The recordings and every snapshot are unchanged.

## Review findings (REVIEW_CHECKLIST.md)
- **The catch (P3, S3):** see deviation 1. The planted-file test with a *kept* finding and a hostile model name (023's lesson about checking that hostile input really reaches the code) found that the summary trusted fields it no longer controls.
- **A test that proved nothing, caught before the breaks:** the first "unsafe id" tests passed even with the id check removed, because `runs/../repo` simply didn't exist. `test_an_id_never_climbs_out_of_the_runs_folder` puts a real run beside the runs folder, so `../other/run` *would* reach it without the check.
- **Deliberate breaks:** each failed tests, and each file was restored byte for byte.
  - `safe_text` dropped from the table's model column: 2 fail;
  - the id rule turned off: 2 fail;
  - validation replaced with `model_construct`: 15 fail;
  - `summary_lines` unsafe again: 1 fails;
  - the size cap turned off: 1 fails.
- **P1 and S6:** reads go through link checks and a size cap. A run id is a single folder name, and a path is the user's own argument, as for `verify`.
- **D1 and D6:** `RunSummary` is a frozen dataclass. The commands share `print_result` rather than duplicating the output.
- **P2, D7, S7:** no live calls, no dependencies, no secrets. The hand check used this morning's existing run.

## Risks and concerns
- **A run id is trusted to be a folder name.** On Linux a planted folder name could hold control characters. It's printed through `safe_text`, and `show <id>` only opens a folder directly inside the runs folder.
- **`runs` reads every `result.json`** (at most 10 MB each). A repo with thousands of runs would be slow; a `--limit` can come later.
- **`show` never reads the repo's code.** It reads `result.json` alone, so it shows the run as it was, and the page `--open` launches is the one written at the time.

## Decisions needing approval
**Answered 2026-12-17:** CI passed on PR #29, merged as `f5e0d78`.
1. Deviations 1–4 are accepted.
2. The SARIF Viewer check: extension v3.4.5 installed on Ian's word, 2026-12-17; the result is recorded in the handoff.
3. Next: (a), the small tidy-ups, as spec 026.

1. **Accept deviations 1–4?** **Recommend yes.** 1 closes a real gap at its source, 2 is wording, 3 fits what `show` is for, and 4 keeps commits runnable.
2. **The SARIF Viewer check from 024 is still open.** It needs no merge.
3. **Next.** Candidates:
   - (a) the small items: the snapshot banner, rule help links and `contextRegion` in the SARIF;
   - (b) uploading SARIF to GitHub code scanning (repo settings first);
   - (c) a per-repo config file;
   - (d) live eval work (costed first).

   **Recommend (a)** as a short tidy-up spec, or a pause here: the daily-use run (021–025) is complete.

## How to see it working
Free, from the clone:
```
uv run pytest tests/test_runs.py tests/test_cli_runs.py -v
```
By hand, on this morning's demo copy of loans (its one live run, from the session scratchpad):
```
$ auditor runs
RUN                  STARTED (UTC)     STATUS     MODEL             KEPT  DROPPED  EST. COST
20261216-1949-loans  2026-12-16 19:49  completed  claude-haiku-5-5     8        0    $0.0049

1 run
$ auditor show
completed in 10 turns, 0m 17s
tokens: 41,601 in (27,854 cached), 3,455 out   est. cost $0.0049 (estimate; ...)
findings: 8 kept, 0 dropped
checker feedback: on, nothing to feed back

HIGH    loans/catalogue.py:27       security        SQL injection in search() via string interpolation
...
LOW     tests/test_catalogue.py:26  test_gap        Search test only checks the result is not None
report: .auditor/runs/20261216-1949-loans/report.html
$ auditor show nope
No run nope in .auditor/runs with a valid result.json. `auditor runs` lists them.     (exit 1)
```
The findings match the live scan's own output (in 022's report) line for line, and `git status` in the demo copy stayed clean.

## Python notes
- **`@dataclass(frozen=True)`** for `RunSummary`: an immutable value type with `__init__`, `__eq__` and `__repr__` generated. It's a C# `record` (or `readonly record struct`). There's no validation, which is right here, because the validation happened when `result.json` became a `ScanResult` (pydantic).
- **Exceptions as control flow across a boundary:** `find_run` raises `RunError`, and the CLI turns it into a message and exit code 1. It's the Python habit of "easier to ask forgiveness than permission" (EAFP), where C# code would more often return a `Result`/`TryGet` pattern. `except (OSError, RunError) as err` catches two types in one clause, like C#'s `catch (Exception e) when (e is IOException or RunException)`.
- **`list.sort(key=..., reverse=True)` with a tuple key:** tuples compare item by item, so `(started_at, id)` sorts by time, then by id. It's `OrderByDescending(r => r.StartedAt).ThenByDescending(r => r.Id)` in one key. ISO 8601 strings with the same offset sort correctly as plain strings.
- **`str.rjust` and `str.ljust`** pad to a width: `PadLeft` and `PadRight`. Sizing columns with `max(len(row[i]) for row in rows)` is the usual hand-rolled table; libraries like `rich` do it for you, but a dependency for one table isn't worth it.
- **`json.dumps(..., ensure_ascii=True)`** escapes every non-ASCII character as `\uXXXX`, so the JSON on the terminal is pure ASCII and a planted bidi override arrives as six harmless characters. It's `JavaScriptEncoder.Default`, the safe default in `System.Text.Json`. 024's SARIF file used `ensure_ascii=False` because it's a file to read, not terminal output.
- **`monkeypatch.setattr(module, "NAME", value)`** changes a module constant for one test and puts it back afterwards (the size-cap test). The nearest .NET habit is injecting the limit through options, which would be the better design if the cap ever needed to vary in real use.
