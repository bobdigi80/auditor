# 037: Rebuild a past run's reports
Status: Approved (2026-12-20). All open questions: recommendations accepted.

## Goal
Runs from before spec 022 have no `report.html`, and runs from before 024 have no `report.sarif`. Every run since has its reports in the form of the day it ran. Add `auditor rebuild`, which writes a past run's reports again from its `result.json`, with today's renderers and the repo's code as it is now, so any past run can be opened in the browser or a SARIF viewer.

## Scope
1. **`auditor rebuild [RUN]`**: `RUN` as in `auditor show` (`latest` by default, a run id, or a run folder's path), with `--path` (the repo, default `.`), `--out` (the runs folder), `--no-links` and `--open`.
   - It writes `report.md`, `report.html` and `report.sarif` into the run folder.
   - **It only adds missing reports by default.** A report that's already there is kept and listed as kept. `--force` replaces them too.
   - It never touches `result.json` or `messages.jsonl`.
2. **Code that has moved.** `report.html` and `report.sarif` show the code around each finding, read from the repo now. Before showing it, the quote is checked against the file again at the finding's matched line. If it's no longer there, that finding shows the quote alone with a note: "the file has changed since this run, so this is the quote as the model gave it". `report.html` already falls back to the quote when the file can't be read; this adds a second reason, and SARIF leaves out the context region in the same case.
3. Docs: README's commands section, the architecture's CLI and run-folder sections, PLAN (backlog item done), the journal.

## Out of scope
- Re-checking findings with the checker or changing which findings were kept. The rebuilt reports show the run's own kept and dropped findings, as recorded.
- Rebuilding `eval` runs (`eval.md`, and 036's `eval.html`).
- Any change to `show` or `runs`, which stay read-only (025, Q1).

## Design
- **A new command in `cli.py`**, built on `runs.find_run` (so `result.json` is size-capped and validated, and linked folders are refused, as for `show`) and on `reporting`'s renderers. A new `reporting.write_reports(folder, result, root, *, links, force) -> list[tuple[str, str]]` returns each report's name and what happened to it (`written`, `replaced`, `kept`). `write_run` uses the same helper, so there's one place that renders the three reports.
- **Writing into a folder a repo could have planted.** The run folder sits inside the scanned repo, so a hostile repo could plant one with a linked `report.html` pointing elsewhere. Before writing:
  - the run folder must not be a link or junction (already checked by `load_result`), and must resolve to a folder directly inside the runs folder, or be the exact path given;
  - each target must not exist, or must be a regular file that isn't a link. A linked target is refused with an error, even with `--force`, and nothing is written for that run.
  - Files are written with a temporary name in the same folder and renamed into place, so a failure leaves the old report whole.
- **The moved-code check** goes in one function used by both renderers: `findings.context_lines(root, item) -> list[tuple[int, str]] | None` returns the numbered lines around the quote, or `None` if the file can't be read or its lines at `matched_line` no longer match the quote under the checker's own comparison (the same normalisation, not a looser one). For a fresh scan the result is unchanged, since the checker has just matched it; the existing snapshots prove that.
- Terminal output: one line per report (`report.html  written`), then the path of `report.html`. Paths and names go through `safe_text`.

## New dependencies needing approval
None.

| Package | Version | Licence | Why |
|---|---|---|---|
| (none) | | | |

## Live API use and cost
None. Tests build run folders from fixtures and committed recordings.

## Acceptance criteria
- [ ] `auditor rebuild` on a run folder holding only `result.json` writes the three reports; their content matches what `scan` would have written for that result and repo (a test compares with `write_run`'s output).
- [ ] Existing reports are kept without `--force` and replaced with it; `result.json` and `messages.jsonl` are byte-for-byte unchanged either way.
- [ ] A finding whose file has changed shows the quote alone with the "file has changed" note in `report.html`, and has no context region in `report.sarif`. A finding whose file is unchanged shows the code as before.
- [ ] Hostile tests, each asserting first that the planted run is found:
  - a linked (junction on Windows, symlink on Linux) `report.html` in the run folder is refused, even with `--force`, and the link's target is unchanged;
  - a run folder that's a link is refused (as `show` refuses it).
- [ ] The existing `report.html` and `report.sarif` snapshots are unchanged.
- [ ] `--open` opens the rebuilt `report.html`; `--no-links` leaves out the VS Code links.
- [ ] ruff, ruff format, pyright strict and the full pytest run pass; no recording goes stale.

## Test plan
Tests first for the moved-code check (unchanged file, changed line, missing file) and for the keep/replace rules. Run folders are built in `tmp_path` from a recorded result. The link tests use `_link_dir` (junctions) locally and file symlinks in CI on Linux. Deliberate breaks:
1. skip the link check on targets: the hostile test fails;
2. make the moved-code check always pass: the changed-file test fails;
3. write without the keep rule: the keep test fails.

## Risks and open questions
- **Q1: keep or replace existing reports by default?** (a) Keep, `--force` to replace; (b) always replace. **Recommend (a).** A report you've shared or annotated shouldn't vanish because you rebuilt a different one, and "missing only" is exactly the pre-022 case.
- **Q2: a new command, or `show --rebuild`?** (a) `auditor rebuild`; (b) a flag on `show`. **Recommend (a).** `show` was made read-only on purpose (025, Q1), and a command that writes should say so in its name.
- **Q3: what to show when the code has moved?** (a) The quote alone with a note, as above; (b) the current code anyway, marked "may have moved"; (c) refuse to rebuild. **Recommend (a).** It never shows code next to a finding it may not be about, and the run's own facts stay visible.
- **Risk: the shared `write_reports` changes `scan`'s output.** The snapshot tests and `test_cli_scan.py` guard it.
