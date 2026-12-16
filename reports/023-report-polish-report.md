# Report: 023 Report polish
Date: 2026-12-16

## Summary
Four small follow-ups to 021 and 022:
- the terminal's `report:` line now names `report.html`;
- `scan --no-links` writes a `report.html` with no VS Code links, so it holds no absolute path but keeps the code around each finding;
- the Action uploads `report.html` with `report.md` and `result.json`, and scans with `--no-links`;
- `report.md` is safe to `cat`: control, bidi and format characters are removed from model text, the quoted code and the checker's detail, and its code fences and spans can't be closed early by backticks.

There are no new dependencies, no ADR (Q4), no recording went stale, the `report.html` and PR comment snapshots didn't move, and nothing ran live.

## Added
- `src/auditor/markdown.py`: `code_span` and `code_block`, moved unchanged from `comment.py`.
- `reporting._md_text` and `_unprintable`: text for `report.md`, with line breaks kept except in one-line fields.
- `scan --no-links` (`cli.NoLinksOption`), and `links` on `reporting.write_run` and `html_report.render_html` (keyword-only, default `True`).
- Tests:
  - `tests/test_report_md.py` (7): hostile kept and dropped findings, fences, line breaks, a backtick in a file name, ordinary text unchanged;
  - `tests/test_markdown.py` (3): the helper tests, moved from `test_comment.py`;
  - in `test_html_report.py` (2): `links=False` keeps the code and drops the path; links stay on by default;
  - in `test_cli_scan.py` (2): `--no-links` end to end with the fake query, and links without it;
  - in `test_workflows.py` (2): the artefact's three files, and `--no-links` in the Action's scan.
- `reports/023/no-links.png`: a `--no-links` page in headless Edge.

## Changed
- `cli.scan`: `report:` names `report.html`; `--open` opens the same path.
- `reporting.render_report`: titles, explanations, fixes, evidence, `file:line`, and the dropped findings' titles and details go through `_md_text`; evidence through `code_block`, `file:line` through `code_span`.
- `html_report._card`: a link only when there's a root **and** `links`.
- `comment.py`: imports the two helpers from `auditor.markdown`.
- `action.yml`: `--no-links` on the scan, and `report.html` in the upload list.
- `tests/test_cli_scan.py`, `tests/test_terminal_output.py`: the `report:` line ends `/report.html`.
- README, `docs/APPLICATION_ARCHITECTURE.md`, `docs/PLAN.md` (the spec table, and three backlog items marked done), the spec's status.

## Deviations from spec
1. **The fence helpers moved to a new module** instead of being imported from `comment.py`. This was found while drafting, and the approved spec already says so. I note it here because the first draft had it the other way round. `comment` imports `reporting`, so `reporting` importing `comment` would have made a cycle.
2. **The title test uses a tab, not a line break.** The findings schema already refuses a title with a line break, so the first version of the hostile finding was dropped as *invalid*. That made the "no control characters" test pass before any fix, for the wrong reason. The tests now assert that the hostile finding is kept (or, for the dropped test, dropped by the checker rather than the schema). See Review findings.
3. **Two build commits, not three.** Splitting `reporting.py` between "report.md safe" and "`--no-links`" would have left a commit that doesn't run (`write_run` passes `links=`), so they went in together.

## Acceptance criteria
- [x] The last line is `report: <folder>/report.html`; `--json` unchanged; `eval` still names `eval.md`: `test_the_summary_marks_the_cost_as_an_estimate`, `test_the_terminal_lists_the_findings_then_the_report`, and the existing `--json` and eval tests, unchanged and passing.
- [x] `--no-links`: no `vscode://`, no absolute path in either slash style, code context kept: `test_without_links_the_code_stays_and_the_path_goes`, `test_no_links_leaves_the_path_out_of_the_page`.
- [x] Without `--no-links` the page is unchanged: `test_matches_the_snapshot` (the `report.html` snapshot didn't move), `test_links_are_on_by_default`, `test_the_page_links_to_vs_code_without_no_links`.
- [x] The Action uploads three files from the keyed folder and scans with `--no-links`: `test_the_artefact_carries_all_three_reports`, `test_the_action_scan_leaves_links_out_of_the_page`, and the existing `test_each_scan_uploads_its_own_artefact`.
- [x] A hostile kept finding (ESC sequences, BEL, the one-byte CSI, NUL, DEL, a bidi override, a word joiner, four backticks): `test_kept_findings_lose_every_control_bidi_and_format_character`, `test_the_title_stays_on_one_line`, `test_the_evidence_is_one_code_block_whatever_backticks_it_holds` (a five-backtick fence), `test_the_explanation_and_fix_keep_their_line_breaks`.
- [x] A hostile dropped finding is one clean line: `test_dropped_findings_are_one_clean_line_each`.
- [x] A backtick in a file name makes one code span: `test_a_backtick_in_a_file_name_still_makes_one_code_span`.
- [x] `pytest` (801 passed, 10 skipped), `ruff check`, `ruff format --check` and `pyright` (0 errors) pass. The recordings replay unchanged, and the PR comment snapshot didn't move.

## Review findings (REVIEW_CHECKLIST.md)
- **Process catch, tests first:** the first hostile finding had a line break in its title, which the schema refuses, so the checker dropped it as invalid and the report never held its text. Three of the safety assertions would have passed with no fix at all. Running the tests before writing the code showed one passing that shouldn't have. The tests now pin that the finding is kept.
- **Deliberate breaks (as in 013 and 016):** each one was applied, its tests run, and the original bytes restored:
  - `--no-links` removed from `action.yml`: 1 test fails;
  - the character filter turned off: 5 fail;
  - the evidence fenced with a plain three-backtick fence: 1 fails;
  - links shown regardless of `links`: 2 fail.
- **P3 (model output):** model text and repo text reach `report.md` only through `_md_text`, and code only through the fence helpers. Markdown in model text still renders (Q1). That's accepted for a file read on my own machine; the PR comment, which is public, keeps its full escaping.
- **S7 and privacy:** `--no-links` is the way to share a page without a local path. The screenshot shows the loans sample only, and the public-readiness test passes.
- **D1 and D6:** `links` is a keyword-only argument passed down from the CLI, not a global. The helpers moved rather than being copied.
- **P2, D7, S10:** no live calls, no new dependencies.
- **A slip:** the spec's first commit held a runner home path, refused by the public-readiness test. I'd piped that test through `tail`, which hid the failure (the handoff's gotcha). It was fixed in the next commit, and the tests now run as their own step before each commit.

## Risks and concerns
- **Markdown in model text still renders in `report.md`** (Q1, accepted). A link or raw HTML a finding carries would render in a Markdown viewer. VS Code's preview doesn't run scripts by default, and the file is local.
- **`report.md` is written with Windows line endings on Windows** (`write_text` in text mode, unchanged since 005). `cat -v` shows `^M`. That's not from the model, and it's unchanged by this spec.
- **The Action's change is untested live.** An Action change can only be tried after it's merged, and the workflow is label-gated and needs an API key. The text tests pin both lines.
- **Live eval run folders keep their links.** They're on my machine, as the spec says.

## Decisions needing approval
**Answered 2026-12-16:** CI passed on PR #27, merged as `458a2f6`.
1. Deviations 1–3 are accepted.
2. Spec 024: not chosen yet.

After the merge, `uv tool upgrade auditor` rebuilt the installed tool from `458a2f6`, and its `scan --help` lists `--no-links`. That proves the upgrade path the 021 handoff left open.

1. **Accept deviations 1–3?** **Recommend yes.** 1 was in the approved spec already, 2 makes the tests honest, and 3 keeps every commit runnable.
2. **Next: spec 024?** Candidates from the backlog: (a) SARIF output; (b) `auditor runs` / `show`, possibly with rebuilding `report.html` for old runs; (c) the rooms capacity hole or the Sonnet effort sweep (both live, so costed first). **Recommend (a)** if you want Auditor's findings in VS Code's Problems panel and GitHub code scanning, or (b) if you'd rather keep going on daily use.

## How to see it working
Free, from the clone:
```
uv run pytest tests/test_report_md.py tests/test_markdown.py -v
uv run pytest tests/test_html_report.py tests/test_cli_scan.py tests/test_workflows.py -k "links or artefact or report" -v
```
- `reports/023/no-links.png`: a `--no-links` page in headless Edge. Each `file:line` is plain text, and the code and highlighted quote are still there.
- A hostile `report.md` printed with `cat -v` in Git Bash (built from the test's hostile finding) showed no control characters, only Windows' `^M`:
  ```
  **Bad ]0;pwned title here** (bug), `app.py:1`

  `````
  x = 1  # [31mred evil0m ```` end
  `````

  Line one [2J
  Line two 31m
  ...
  - #1 Bad ]0;pwned title here: evidence_not_found. The evidence isn't within 3 lines of line 1 in 'app.py'.
  ```
  The escape sequences lost their ESC and BEL, so what's left is harmless text. The four backticks in the code sit inside a five-backtick fence.

Live (ask first): `auditor scan --no-links --open` in any repo, then check that the page has no links and the terminal's last line names `report.html`.

## Python notes
- **`unicodedata.category(char)`** gives a character's Unicode general category: `"Cc"` for controls, `"Cf"` for format characters (bidi overrides, zero-width joiners, the BOM). It's `char.GetUnicodeCategory()` (`UnicodeCategory.Control`, `UnicodeCategory.Format`) in .NET. Filtering by category rather than a hand list catches characters nobody thought to list.
- **Keyword-only arguments (`*, links: bool = True`)**: everything after a bare `*` must be passed by name, so `render_html(result, root, summary, False)` is a `TypeError`. C# has named arguments but can't force them. It's the Python way of keeping a boolean flag readable at the call site.
- **`dict | dict`** (Python 3.9+) merges two dicts, with the right side winning: `fields | overrides`. It's LINQ's `Concat` plus `ToDictionary`, keeping the last value per key, in one operator. It fixed a `got multiple values for keyword argument` error, which Python raises when the same name arrives both explicitly and through `**kwargs`.
- **`chr(0x1B)` in tests** builds a control character at run time, so the source file holds none. It's `(char)0x1B` in C#. Here it also sidesteps the tools that turn a typed backslash-u escape into the real character (the handoff gotcha).
- **Moving a function to break an import cycle:** Python resolves imports at run time, top to bottom, so `a` importing `b` importing `a` gives a half-initialised module. Moving the shared piece into a third module both can import is the same fix as splitting a shared project out of two .NET projects that would otherwise reference each other.
