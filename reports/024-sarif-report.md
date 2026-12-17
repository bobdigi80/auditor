# Report: 024 SARIF output
Date: 2026-12-16

## Summary
Every scan now writes `report.sarif`: the kept findings in SARIF 2.1.0. It has one rule per category, one result per kept finding (level, message, the quote's region and snippet), and the run's facts in the invocation. Paths are repo-relative and there's no `originalUriBaseIds`, so the file holds no local path. Microsoft's reference validator, Sarif.Multitool 5.10.0, passed it with 0 errors and 0 warnings: the snapshot, three edge-case samples, and a file built from this morning's live run. One warning it raised along the way is fixed.

There's a new ADR (ADR-025), no new project dependency, no recording stale, the `report.md` and `report.html` snapshots unchanged, and nothing run live.

## Added
- `src/auditor/sarif.py`: `render_sarif` (plain dicts) and `sarif_json` (the file's text), `RULES` (six rule texts we wrote), `LEVELS`, the schema URI.
- `markdown.clean_text` (was `reporting._md_text`) and `findings.quote_lines` (was `html_report._quote_lines`), both moved and now shared.
- `tests/test_sarif.py` (20 tests: the log and driver, ordering, levels, region and snippet, percent-encoding, no absolute path, hostile text raw and JSON-escaped, the invocation, unfinished scans, the file's ending, the snapshot) and `tests/snapshots/report.sarif`.
- ADR-025.

## Changed
- `reporting.write_run` writes `report.sarif`.
- `reporting.render_report` calls `clean_text`. `clean_text` tests by Unicode category (`Cc` or `Cf`) instead of 023's regex plus `Cf`. C0, DEL and C1 are exactly `Cc`, and the bidi controls are `Cf`, so the two drop the same characters, and `test_report_md.py` passes unchanged.
- `html_report._code` uses `findings.quote_lines`.
- `tests/test_cli_scan.py` and `tests/test_eval.py`: the run folders list `report.sarif`.
- README (a "Findings in VS Code" section, the run folder's contents), architecture (components, the data flow, a SARIF section), PLAN (the spec table, SARIF marked done, two new backlog items), the handoff's mention of `_md_text`.

## Deviations from spec
1. **Rules have no `name`.** The spec didn't mention one. I first gave each rule a PascalCase name, and Sarif.Multitool warned (SARIF1001) that a rule's name must differ from its id: "Bug" matched "bug". The readable name is the `shortDescription`, so `name` is left out, and a test pins that.
2. **Sarif.Multitool 5.10.0, not "latest 4.x".** 5.10.0 is what `dotnet tool install` gave. Its licence is MIT, confirmed from the package's nuspec. I installed it with `--tool-path` into the session scratchpad, not `--global`, so nothing on your machine changed.
3. **One build commit, not separate move and feature commits.** `reporting.py` carries both the `clean_text` rename and the SARIF write, so splitting them would have left a commit that doesn't run. The validator fix is its own commit.
4. **The VS Code check (Q4) is waiting for you.** I can't see your editor. The file to open is ready (see "How to see it working").

## Acceptance criteria
- [x] Every scan run folder and every live eval run folder holds `report.sarif`: `test_a_completed_scan_writes_the_run_and_exits_0`, `test_a_live_eval_scores_each_run_and_records_it`.
- [x] Version, `$schema`, one run, the driver and six rules: `test_the_log_is_sarif_2_1_0_with_one_run`, `test_the_driver_names_auditor_and_has_one_rule_per_category`.
- [x] One result per kept finding in order, none for dropped, with rule, level, message, location and snippet: `test_one_result_per_kept_finding_in_severity_file_line_order`, `test_each_result_carries_its_rule_level_and_message`, `test_severity_maps_to_a_sarif_level` (3 cases), `test_the_region_spans_the_quote_with_the_snippet`.
- [x] `endLine` from the quote, blank lines at either end trimmed: `test_the_region_spans_the_quote_with_the_snippet`, `test_blank_lines_around_a_quote_are_not_counted`.
- [x] Percent-encoded paths: `test_a_path_with_a_space_and_non_ascii_is_percent_encoded`.
- [x] No absolute path and no `originalUriBaseIds`: `test_no_absolute_path_and_no_original_uri_base_ids`.
- [x] Hostile text gone, raw and JSON-escaped, from a finding that is *kept* (023's lesson): `test_hostile_text_is_gone_raw_and_escaped`.
- [x] An unfinished scan gives `executionSuccessful` false: `test_an_unfinished_scan_is_not_successful` (5 statuses).
- [x] The invocation's facts: `test_the_invocation_carries_the_runs_facts`.
- [x] The snapshot: `test_matches_the_snapshot`.
- [x] `pytest` (821 passed, 10 skipped), `ruff check`, `ruff format --check` and `pyright` (0 errors) pass. The recordings replay unchanged, and the `report.md`, `report.html` and comment snapshots didn't move.

## Review findings (REVIEW_CHECKLIST.md)
- **The validator found one fault the tests couldn't:** rule `name` equal to `id` (SARIF1001), fixed in its own commit. Every file then validated with 0 errors and 0 warnings:
  - the snapshot;
  - a hostile sample (escape codes, a bidi override, a path with a space and `ï`, a two-line quote);
  - a capped run;
  - a run with no findings;
  - this morning's live run (8 results).

  The remaining notes are advisory:
  - SARIF2002: message ids instead of text, which doesn't fit model-written text;
  - SARIF2003: version-control provenance, which would put the repo's remote in the file;
  - SARIF2009: `AUD001`-style rule ids, where the spec chose the category names;
  - SARIF2011 and SARIF2012: a context region and help links, now a backlog item.
- **Deliberate breaks (as in 013, 016 and 023):** each failed tests, and `sarif.py` was restored byte for byte.
  - `low` → `warning`: 1 fails;
  - dropped findings emitted as results: 2 fail;
  - the absolute root in `originalUriBaseIds`: 2 fail;
  - the snippet without `clean_text`: 1 fails.
- **P3 (model output):** only checker-kept findings become results, and all model text and evidence go through `clean_text`. JSON escaping handles the rest.
- **S7 and privacy:** no absolute path, and no repo remote. A test checks both slash styles and the JSON-escaped form of the root. The live run's file has no local path.
- **D1 and D6:** `render_sarif` is pure, with a `ScanResult` in and a dict out. The shared helpers moved rather than being copied.
- **D7:** Sarif.Multitool is MIT, and it's a tool used once by hand, not a project dependency.
- **P2:** no live calls. The live run's file was built from its saved `result.json`.

## Risks and concerns
- **No schema check in CI.** A format change is caught by the snapshot and the structural tests, not by the schema. Re-running Sarif.Multitool by hand after any change to `sarif.py` is cheap.
- **GitHub code scanning has its own rules** (fingerprints, rule `help`, `security-severity`). This file is only validated against the SARIF standard; the upload spec would check GitHub's side.
- **The snippet is the quote, not whole lines.** A quote can start mid-line (`WHERE title LIKE ...`), while the region covers whole lines. The validator accepted it; a viewer shows the snippet as given.
- **Viewers need the repo open.** With no `SRCROOT` value, a viewer resolves paths against the open workspace (Q2).

## Decisions needing approval
**Answered 2026-12-16:** CI passed on PR #28, merged as `bdbe0d0`.
1. Deviations 1–4 are accepted.
2. The VS Code check (Q4) wasn't reported before the merge, so it's still open. **Passed 2026-12-17:** SARIF Viewer v3.4.5 on the demo copy of loans showed the 8 results, and their links opened the files.
3. Next: `auditor runs` / `show` (spec 025), as recommended.

1. **Accept deviations 1–4?** **Recommend yes.** 1 follows the reference validator, 2 is the version that exists, 3 keeps every commit runnable, and 4 is your check to do.
2. **Q4, the VS Code check.** Install the SARIF Viewer extension (or tell me to run `code --install-extension MS-SarifVSCode.sarif-viewer`). Then open the demo folder and its `report.sarif` (below), and check that the 8 findings list and that one opens at its line. **Recommend yes, before merging.**
3. **Next.** (a) Upload `report.sarif` to GitHub code scanning (it needs `security-events: write` and code scanning on, both repo settings); (b) `auditor runs` / `show`; (c) the snapshot banner and other small items. **Recommend (b),** unless you want the findings in GitHub's Security tab.

## How to see it working
Free, from the clone:
```
uv run pytest tests/test_sarif.py -v
```
- `tests/snapshots/report.sarif`: the pinned file. Its paths are relative to `samples/loans/repo`.
- **The VS Code check (Q4):** this morning's live run now has a `report.sarif`, built from its saved `result.json` (no new run). Open the folder `...\scratchpad\demo\loans` in VS Code (the full path is in the session's final message), then open `.auditor\runs\20261216-1949-loans\report.sarif`. The SARIF Viewer should list 8 results under 6 rules, and clicking one should open its file at the line.
- To validate a file yourself: `dotnet tool install Sarif.Multitool --tool-path <a scratch folder>`, then `<that folder>/sarif validate report.sarif --output out.sarif`.

## Python notes
- **Plain dicts for output-only JSON** (`dict[str, Any]`): for a large external format that's only written, a nested dict literal reads like the JSON it makes, and a snapshot pins the shape. In C# you'd reach for anonymous types or `JsonObject` (`System.Text.Json.Nodes`) for the same job. Pydantic models earn their keep when data comes *in* and needs validating.
- **`json.dumps(..., ensure_ascii=False)`** writes `ï` as `ï` rather than `ï`, which keeps the file readable. It's `JsonSerializerOptions.Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping`. Control characters are still escaped either way, which is why the hostile test also checks the escaped forms.
- **`typing.Any` in tests:** `json.loads` returns `Any`, which pyright's strict mode accepts. Reading the file back as JSON, as a real consumer would, gave untyped but honest tests, with no `# type: ignore` anywhere. In C# it's like asserting on a `JsonDocument` instead of a typed model.
- **`unicodedata.category` instead of a regex:** `Cc` is exactly C0, DEL and C1, and `Cf` covers the bidi controls, so one category test replaces a hand-written character range. It's `char.GetUnicodeCategory(c) is UnicodeCategory.Control or UnicodeCategory.Format`.
- **A comprehension with a one-item inner loop** (`for name, description in [RULES[category]]`) binds a name inside a comprehension: Python's version of LINQ's `let`.
- **`enum` iteration order:** `for category in Category` follows definition order, so `ruleIndex` can come from `enumerate(Category)`. C#'s `Enum.GetValues` is ordered by value, not by declaration, a small difference that matters if you lean on it.
