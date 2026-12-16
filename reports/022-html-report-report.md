# Report: 022 An HTML report for each scan
Date: 2026-12-15

## Summary
Every scan now writes `report.html` beside `report.md`, and `scan --open` opens it. The page is one self-contained file. It shows:
- the run's facts;
- severity and category filters;
- a card per kept finding with the code around it, the quoted lines highlighted, and a link that opens the file at that line in VS Code;
- the findings the checker dropped, with the reason, open by default so the checker's work is in plain sight.

Everything from the model or the repo is escaped. A Content-Security-Policy allows only the page's own style and script, by hash. In headless Edge, the page's script ran and an injected one was refused. The terminal no longer cuts finding lines when output goes to a file or a pipe (the follow-up from 021's demo).

There are no new dependencies, no recording went stale, and nothing ran live.

## Added
- **`src/auditor/html_report.py`**
  - `render_html(result, root, summary)`, with `vscode_link`, `CONTEXT_LINES` (3) and `CONTENT_SECURITY_POLICY`;
  - the fixed `STYLE` and `SCRIPT` constants, whose SHA-256 hashes make up the policy.
- **`findings.by_severity(kept)`:** the "highest severity first, then file, then line" order, now shared by the terminal and the page. It's a plain function, with no schema change.
- **`cli.terminal_width()`:** the terminal's width, or `None` when stdout isn't a terminal.
- **Tests:** `tests/test_html_report.py` (16) and 4 terminal tests in `tests/test_terminal_output.py` (20 new, 798 in all).
- **Snapshot:** `tests/snapshots/report.html`, with the root's absolute path replaced by `<root>`.
- **ADR-024.**
- **Screenshots** in `reports/022/`: light, dark, a filter in use, and the CSP refusing an injected script.

## Changed
- `reporting.write_run(folder, result, messages, root=None)` also writes `report.html` (LF line endings). `scan` passes its root; the live eval passes the sample's.
- `reporting.finding_lines` takes `width: int | None`; `None` cuts nothing.
- `scan --open` launches `report.html` (Q3).
- **Tests:** `test_cli_scan.py` (the run folder's file list), `test_eval.py` (a live run's folder has `report.html`), and `test_terminal_output.py` (`--open`'s target).
- **README:** `report.html`, its full-path links (Q2), `--open`, and lines not cut in a pipe.
- **Architecture:** a new "The HTML report" section, and step 5 of the scan data flow.
- **PLAN:** the 022 row; the backlog item marked done; four new backlog items.

## Deviations from spec
1. **The CSP allows the script and style by hash, not as `'unsafe-inline'`.** The spec said the policy would allow "only the page's own inline style and script", without saying how. `'unsafe-inline'` would also have let an *injected* inline script run, so it wouldn't be a real backstop. Hashes allow exactly our two blocks. A test checks that the hashes match the constants, and headless Edge confirmed both halves (see "How to see it working").
2. **A one-line wording change to the approved spec.** Q2 gave an example path under `C:/Users/`. The public-readiness test (011) refuses a home-folder path in any tracked file, so the full suite failed on the spec itself. The example is now described in words. CI would have failed on the draft spec commit for the same reason, but it was never run, because no PR was open.
3. **The by-hand check was headless Edge, not a person at a browser.** No browser tool was connected, so I used `msedge --headless --screenshot`. It proved what can be proved without clicking:
   - the script runs under the policy ("3 of 3 shown");
   - a pre-unticked filter hides the right cards ("1 of 3 shown");
   - an injected script is refused;
   - both themes render.

   Clicking a link through to VS Code is left for you (see "How to see it working").
4. **`findings.by_severity`** moved the ordering out of `reporting.py` so both modules can use it without an import cycle. `reporting.py` imports `html_report.py`, which imports nothing from `reporting`. That's why `render_html` takes the summary lines as an argument.

## Acceptance criteria
- [x] `report.html` in every scan folder and every live eval run's folder: `test_a_completed_scan_writes_the_run_and_exits_0` (the file list) and `test_a_live_eval_scores_each_run_and_records_it` (the `loans-1` folder). Replayed evals still write no run folders.
- [x] Each kept finding appears once, in order, with all its details: `test_cards_come_in_severity_then_file_then_line_order`, `test_each_card_carries_its_findings_details`.
- [x] The code window is 3 lines before to 3 after, clipped, with the quote marked: `test_the_code_shows_three_lines_either_side_with_the_quote_marked` (24–31, with 27–28 marked), `test_the_window_is_clipped_at_the_start_of_a_file`.
- [x] An unreadable file shows the quote and says so: `test_an_unreadable_file_shows_the_quote_and_says_so`, `test_without_a_root_the_quote_is_shown_and_there_are_no_links`.
- [x] The VS Code link, including spaces and non-ASCII characters: `test_the_link_opens_vs_code_at_the_line`.
- [x] Dropped findings, including an invalid one: `test_dropped_findings_are_listed_with_the_reason`.
- [x] Hostile text adds no elements, attributes or links, and survives as text: `test_hostile_text_adds_no_elements_attributes_or_links`, `test_hostile_text_survives_as_text`.
- [x] The page fetches nothing, and its CSP starts `default-src 'none'`: `test_the_page_fetches_nothing`, `test_the_policy_hashes_match_the_inline_script_and_style`.
- [x] Without JavaScript every finding shows: `test_without_javascript_every_finding_shows_and_the_filters_hide`.
- [x] The data attributes and filter values match: `test_each_filter_names_a_value_that_occurs`. The headless Edge filter check is in `reports/022/filtered.png`.
- [x] `--open` launches `report.html`: `test_open_launches_the_report_once`.
- [x] Not cut when stdout isn't a terminal, cut when it is: `test_with_no_width_nothing_is_cut`, `test_the_width_comes_from_a_terminal_only`, `test_piped_output_lists_whole_titles`.
- [x] The snapshot pins the page: `test_matches_the_snapshot`.
- [x] Recordings replay unchanged; `pytest` (788 passed, 10 skipped), `ruff check`, `ruff format --check` and `pyright` (0 errors) pass.

## Review findings (REVIEW_CHECKLIST.md)
- **S3/S6:** the only URL built is the VS Code link, from `root.path` and the checker-verified `item.file`, through `urllib.parse.quote`. A dropped finding's cited path is model text and appears only as escaped text, never in a link.
- **P3:** model text reaches the page only through `_e`. The tests check the structure with a hostile title, explanation, fix, evidence and file content.
- **P1:** the code context is read with `load_text_lines`, the checker's checked read, so the page can't read anything the checker couldn't.
- **D1:** `render_html` returns a `str` (a document). The ordering moved to a shared function rather than a second copy.
- **P2, S7, S10, D7:** no live calls, no secrets, no new dependencies. The snapshot holds `<root>` in place of the local path, and the public-readiness test passes.
- **Process catch:** the full suite caught the spec's own example home-folder path (deviation 2), and pyright caught an untyped list in the row builder. Both are fixed.

## Risks and concerns
- **The VS Code link isn't clicked in any test.** The format follows VS Code's documented `vscode://file/<path>:<line>`, and the encoding is tested, but the first real click is yours.
- **`report.html` holds the scanned folder's absolute path** (Q2). It's documented in the README, and `--no-links` is in the backlog.
- **Rows with no newline characters.** Each code line is its own block, so the page shows no stray blank lines. Browsers copy block elements as separate lines, but copying code from the page hasn't been checked by hand.
- **The terminal's `report:` line still points at `report.md`.** `--open` opens `report.html`. Pointing the terminal line at the HTML too may be friendlier, but the spec didn't ask for it.

## Decisions needing approval
**Answered 2026-12-16:**
1. Deviations 1–4 are accepted.
2. The live hand demo: yes, run on `main` after the merge (see "Live hand demo" below).
3. Yes: the `report:` line will name `report.html`, in spec 023.

1. **Accept deviations 1–4?** **Recommend yes.** 1 makes the CSP an actual backstop. 2 is a wording fix forced by the public-readiness test. 3 is the most a session without a browser can do. 4 avoids an import cycle.
2. **Q4, the live hand demo:** one new Haiku scan of loans as the installed tool (about $0.005 estimated, from your Claude Code usage). Then open its `report.html` and click a link through to VS Code yourself. **Recommend yes,** after 021 is merged, so this PR's diff is clean when you look.
3. **Should the terminal's `report:` line name `report.html`?** **Recommend yes,** as a one-line follow-up in the next spec, not here.

## How to see it working
Free, from the clone:
```
uv run pytest tests/test_html_report.py -v
start tests/snapshots/report.html     # the pinned page (links show <root>, so they won't open)
```
Screenshots from headless Edge (`msedge --headless=new --screenshot`):
- `reports/022/light.png` and `reports/022/dark.png`: the page in each theme;
- `reports/022/filtered.png`: "High" unticked before load; the script hides both high cards and says "1 of 3 shown";
- `reports/022/csp-blocks-injected-script.png`: an extra inline script added to a copy of the page, which would have set the counter to "INJECTED RAN". The browser refused it, because its hash isn't in the policy, so the counter still reads "3 of 3 shown".

Live (ask first): `auditor scan --open` in any repo, then click a `file:line` link.

### Live hand demo (Q4, approved 2026-12-16)
I installed `main` (`78f150d`) as a real tool with `uv tool install git+https://github.com/bobdigi80/auditor`, copied `samples/loans/repo` into a fresh `git init` repo in the session scratchpad, and ran `auditor scan --open` there with no API key set:
```
Scanning loans with claude-haiku-5-5 (effort medium; caps: 40 turns, $0.50 est.)...
  ...
completed in 10 turns, 0m 17s
tokens: 41,601 in (27,854 cached), 3,455 out   est. cost $0.0049 (estimate; no charge on a subscription; claude-haiku-5-5, effort medium)
findings: 8 kept, 0 dropped
checker feedback: on, nothing to feed back

HIGH    loans/catalogue.py:27       security        SQL injection in search() via string interpolation
HIGH    loans/export.py:26          error_handling  Bare except swallows export failures and reports success
HIGH    loans/members.py:41         security        Passwords hashed with unsalted MD5
MEDIUM  loans/export.py:16          resource_leak   CSV file not closed when an error occurs
MEDIUM  loans/lending.py:63         bug             renew_all counts failed renewals as successes
MEDIUM  loans/lending.py:103        dead_code       Over-loan check placed after return, so it never runs
MEDIUM  tests/test_lending.py:57    test_gap        Late-return test has no assertion
LOW     tests/test_catalogue.py:26  test_gap        Search test only checks the result is not None
report: <scratchpad>/demo/loans/.auditor/runs/20261216-1949-loans/report.md
```
Exit code 0; the run folder holds `report.html`, `report.md`, `result.json` and `messages.jsonl`, and `git status --porcelain` was empty. The titles weren't cut, though output went to a file (022's terminal fix). `--open` opened `report.html`. The `report:` line still names `report.md` (decision 3, for 023).

**The first real VS Code click (2026-12-16): it works.** Ian first opened `tests/snapshots/report.html` by mistake. Its links hold the `<root>` placeholder, so VS Code said "Path does not exist" for `\<root>\loans\catalogue.py:27`. That still showed the `vscode://` handler is registered and VS Code reads the link. On the live demo's page, the `loans/catalogue.py:27` link opened the file in VS Code at the line.

## Python notes
- **`html.escape(text, quote=True)`** escapes `& < > " '`, so one call is safe for both element text and a quoted attribute. It's `WebUtility.HtmlEncode` in .NET (or `HtmlEncoder.Default.Encode`, which escapes more). Python has no Razor-style auto-encoding in the standard library; Jinja2 would add it, which is the trade-off in Q1.
- **`html.parser.HTMLParser`** is a forgiving, event-based parser: subclass it and override `handle_starttag` and `handle_data`. It's close to an `XmlReader` loop, but for real-world HTML. With `convert_charrefs=True` it decodes `&lt;` back to `<` in the text it hands you, which is what lets the tests check that hostile text survives as text.
- **`urllib.parse.quote(path, safe="/:")`** percent-encodes everything except letters, digits, `_.-~` and the characters in `safe`. It's `Uri.EscapeDataString`, but with a parameter for which separators to keep.
- **`hashlib.sha256(data).digest()` and `base64.b64encode`** produce the `'sha256-…'` source a CSP expects. In C# that's `Convert.ToBase64String(SHA256.HashData(bytes))`. Computing the policy at import from the constants means it can't drift from the script.
- **`collections.Counter`** is a dict that counts. `Counter(x.value for x in items)` is LINQ's `GroupBy(x => x).ToDictionary(g => g.Key, g => g.Count())` in one call, and a missing key reads as 0.
- **A module-level constant computed at import** (`CONTENT_SECURITY_POLICY = f"...{_sha256(SCRIPT)}..."`) is like a `static readonly` field set in a static constructor. Python modules run top to bottom once, on first import.
- **Avoiding an import cycle by passing data in:** `render_html` takes the summary lines instead of importing `reporting`. Python can import circularly, but a half-initialised module is a classic source of `ImportError`s. The fix is the same as breaking a project-reference cycle in .NET: move the shared piece down (`by_severity` into `findings`), or pass it as an argument.
