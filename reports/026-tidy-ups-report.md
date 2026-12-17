# Report 026: Tidy-ups: a snapshot banner, SARIF context regions and rule help links
Spec: `specs/026-tidy-ups.md` · Branch: `spec/026-tidy-ups` · Built 2026-12-17

## Summary
Three backlog items, with no model run and no cost:
- `report.sarif` now gives each result the code around its quote (`contextRegion`).
- Each rule now links to a new README section for its category (`helpUri`).
- The pinned `report.html` snapshot now says it's a test page.

Sarif.Multitool still reports 0 errors and 0 warnings, and its context and help-link notes are gone. A deliberate break showed that nothing tested whether `scan` hands the repo to the SARIF writer. A new scan-level test does now. 870 passed, 10 skipped. No recording went stale.

## Added
- `sarif._context_region`: the code `CONTEXT_LINES` either side of the region, clamped to the file, read through `load_text_lines` (the checked read) and passed through `clean_text`. It returns `None` with no root or an unreadable file.
- A `helpUri` per rule: `https://github.com/bobdigi80/auditor#<category>`.
- README: a "Finding categories" section, with one `###` heading per category, its description and an example from the loans sample.
- Tests (12):
  - `test_sarif.py`: context present and exact; clamped at both ends; absent without a root; absent when the file has gone; hostile file text removed; one shared `CONTEXT_LINES`; every `helpUri` fragment is a README heading's anchor; the anchor function itself.
  - `test_html_report.py`: the snapshot rewrite needs its markers; a real page has no banner; the snapshot says it's a test page.
  - `test_cli_scan.py`: a scan's `report.sarif` has context and no local path.

## Changed
- `render_sarif(result, root=None)` and `sarif_json(result, root=None)`. `reporting.write_run` passes the root it already had, so `scan` and live eval runs both get context.
- `CONTEXT_LINES` moved from `html_report.py` to `findings.py`, beside `quote_lines`.
- `test_matches_the_snapshot` (HTML) builds the pinned copy through `as_snapshot`. It swaps in `<root>` and adds the banner and title, and asserts `<body>` and `<title>` each occur exactly once first.
- The SARIF snapshot test and the no-absolute-path test now write with a root, as `scan` does.
- Snapshots, as predicted before regenerating:
  - `report.html`: one banner line and the title;
  - `report.sarif`: six `helpUri`s and three `contextRegion`s.
- Docs: architecture (the SARIF section, the snapshot banner), PLAN (026's row, and three backlog items marked done or added), README ("Findings in VS Code" mentions the context, the help links, and that a shared file now holds a few lines of code per finding), spec status `Built`.

## Deviations from spec
1. **SARIF2012 isn't fully gone.** The spec said SARIF2011 and SARIF2012 would disappear. In 024, SARIF2012 raised two notes per rule: `ProvideHelpUri` and `ProvideFriendlyName`. The help-URI note has gone. The friendly-name note asks for a Pascal-case `name` on each rule, which 024 deliberately left out (SARIF1001: "Bug" matched `bug`), so it remains. Report 024 had described SARIF2012 as help links only. Rule names are now a separate backlog item.
2. **One extra test, in `test_cli_scan.py`.** The spec's test plan didn't list it. A deliberate break showed it was needed (see the review findings).

## Acceptance criteria
| Criterion | Proved by |
|---|---|
| The snapshot shows the banner first in its body; its title starts `TEST SNAPSHOT: `; a real page has neither | `test_the_snapshot_says_it_is_a_test_page`, `test_a_real_page_has_no_banner` |
| The rewrite fails if `<body>` or `<title>` isn't found exactly once | `test_the_snapshot_rewrite_needs_its_markers` |
| Every result written with a root has a `contextRegion` containing its region, within the file, with the file's lines as its snippet | `test_each_result_has_the_code_around_it`, `test_the_sarif_has_the_code_around_each_finding_and_no_local_path` |
| Clamped near the top and bottom of a file | `test_the_context_is_clamped_to_the_file` |
| No root or an unreadable file: no `contextRegion`, and the rest unchanged | `test_no_context_without_a_root`, `test_no_context_when_the_file_cannot_be_read_now` |
| Hostile file text in the context is gone, raw and escaped (the hostile line is asserted inside the context first) | `test_hostile_file_text_around_the_quote_is_gone` |
| One `CONTEXT_LINES` | `test_both_reports_use_one_context_size` |
| Every rule's `helpUri` is `...#<category>` and a README heading's anchor | `test_every_rule_links_to_its_readme_heading` |
| Still no absolute path, with a root | `test_no_absolute_path_and_no_original_uri_base_ids`, the scan-level test |
| Sarif.Multitool: 0 errors, 0 warnings; SARIF2011 and SARIF2012 gone | By hand, below; partly met (deviation 1) |
| ruff, format, pyright strict, full pytest; no recording stale | 870 passed, 10 skipped; ruff and pyright clean; no recording touched |

## Review findings (REVIEW_CHECKLIST.md)
- **Deliberate breaks** (the break script, original bytes written back each time):

  | Break | Tests failed |
  |---|---|
  | no start clamp | 1 |
  | no end clamp | 4 |
  | context snippet without `clean_text` | 1 |
  | a README heading renamed | 1 |
  | `helpUri` without the fragment | 2 |
  | banner insertion removed | 1 |
  | `html_report` keeps its own `CONTEXT_LINES` | 1 |
  | **`write_run` drops the root** | **0 at first; 1 after the new scan-level test** |

  The last row was a real gap. Every SARIF test called `sarif_json` directly, so `scan` could silently have written files with no context at all.
- **Two of my own tests were wrong at first, and were fixed before the code.** "Context after the quote" can't hold for `members.py:41`, which is that file's last line, so the test now asks for one mid-file result with the full context instead. And the hostile test quoted `x = 1`, which the checker drops as too short, so the hostile finding never reached the writer. The handoff's rule applied again: assert the hostile input arrives before asserting it's clean.
- **Sarif.Multitool 5.10.0** (installed outside the repo in 024):
  - the new snapshot: 0 errors, 0 warnings;
  - a file built from the demo copy's live-run `result.json` with its root, 8 context regions: 0 errors, 0 warnings.

  The remaining notes are SARIF2002, SARIF2003 and SARIF2009 (as in 024), plus SARIF2012's friendly-name note (deviation 1).
- **P1 and S6:** context is read only through `load_text_lines`, so it goes through `RepoRoot.read_checked`, with exactly the checks the checker and `report.html` get (ADR-018).
- **P3 and S7:** file content is untrusted, so the context snippet goes through `clean_text`, like the evidence. The file still holds no absolute path. It now holds up to 6 extra lines of repo code per finding (README says so).
- **D1 and D6:** `root` is passed in, with no global. `render_sarif` is still pure given its inputs, apart from the checked read.
- **D7:** no new dependency.
- **P2:** no live calls.

## Risks and concerns
- **Help links point at `main`'s README.** Renaming a heading would break links in files already written. The anchor test stops that from happening unnoticed in this repo.
- **A shared `report.sarif` now carries more code:** the quote plus up to 6 lines around it, rather than the quote alone. That's fine for my own repos. Anyone sharing a scan of private code should know, and README says so.
- **The context is read when the file is written, not when the finding was checked.** A file edited between the check and the write would show newer lines. That's the same as `report.html`, and the window is milliseconds.

## Decisions needing approval
**Answered 2026-12-17:** CI passed on PR #30, merged as `9b8c999`.
1. Deviations 1–2 are accepted.
2. The SARIF Viewer check wasn't reported before the merge, so it's still open.
3. Next: a pause.

1. **Accept deviations 1–2?** **Recommend yes.** 1 corrects a misreading in report 024 and leaves a separate, advisory item. 2 is a test the spec's own break plan called for.
2. **The SARIF Viewer check.** VS Code has the demo copy of loans open, with its 024 `report.sarif` and the new `report-026.sarif` from the session scratchpad. Do the 8 results show, does one open at its line, and is the code context visible in a result's details? Your answer goes in the handoff.
3. **Next.** Candidates from the backlog:
   - (a) a pause: the daily-use run and its tidy-ups are done;
   - (b) uploading SARIF to GitHub code scanning (repo settings first);
   - (c) a per-repo config file;
   - (d) live eval work, such as the rooms capacity hole or the Sonnet effort sweep (costed first).

   **Recommend (a),** or (b) if you want findings in GitHub's Security tab.

## How to see it working
Free, from the clone:
```
uv run pytest tests/test_sarif.py tests/test_html_report.py -v
```
- `tests/snapshots/report.sarif`: look for `contextRegion` and `helpUri`.
- `tests/snapshots/report.html`: open it, and the banner tells you it's a test page.
- After merging, `uv tool upgrade auditor`. Every scan's `report.sarif` then has context. In the SARIF Viewer, a result's details show the code around it, and a rule's help link opens its README section on GitHub.

## Python notes
- **A default argument for a new dependency** (`root: RepoRoot | None = None`): existing callers keep working, and the one that has a root passes it. It's an optional parameter in C#. Python's catch is never to use a *mutable* default (`[]`, `{}`), because it's created once and shared between calls. `None` is the safe idiom.
- **The walrus operator** (`if (context := _context_region(...)) is not None:`) assigns and tests in one expression. C# gets the same with a pattern, `if (_ContextRegion(...) is { } context)`.
- **Moving a constant to share it:** a module-level `CONTEXT_LINES` in `findings.py`, imported by both reports. Python has no `const`, so the upper-case name is the convention that says "don't reassign". `is` in the test checks that both modules hold the same object, not two equal 3s, like `ReferenceEquals`.
- **Slicing is half-open and zero-based** (`lines[start - 1 : end]` for 1-based lines `start..end`), like C#'s ranges `lines[(start - 1)..end]`. Out-of-range slices clamp instead of throwing, which is why the explicit `min`/`max` matters for the reported line numbers, not for the slice.
- **A local import with an alias** (`from auditor import sarif as sarif_module`) avoids hiding the test module's own `sarif` helper. It's a `using` alias.
