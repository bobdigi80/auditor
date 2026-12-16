# 022: An HTML report for each scan
Status: Built (2026-12-15); deviations 1–4 accepted, live hand demo run 2026-12-16 (see the report). Approved (2026-12-15). Q1–Q4: recommendations accepted (the standard library; absolute VS Code links, noted in the README; `--open` opens `report.html`; a live hand demo, asked for on the day).

## Goal
Give every scan a `report.html` I can open in a browser and actually work through: the findings by severity, filterable, each with the quoted code in its surrounding lines and a link that opens the file at that line in VS Code, and the dropped findings beside them with the reason. It's built on 021 and needs 021 merged first.

## Why
`report.md` is fine to skim, but it's a long list. To check a finding I have to find the file, go to the line, and read around it. The checker, the part that makes Auditor trustworthy, is only visible as a list at the bottom. A page can put each finding next to its code and make the dropped ones easy to compare with the kept ones.

## Scope
- **`report.html` beside `report.md`** in every run folder that `scan` writes, and in each live eval run's folder (both go through `write_run`). It's one self-contained file: inline CSS and a little inline JavaScript, with no fonts, scripts, images or anything else fetched from anywhere. It works offline and can be emailed.
- **The page:**
  - **A header** with the scanned folder's name, the status, model, effort, turns, duration, tokens, estimated cost and checker feedback. That's the same facts as `summary_lines`.
  - **Filters:** a checkbox for each severity and each category present, all on by default, and a count of the findings shown. Without JavaScript every finding is visible and the filters are hidden.
  - **One card per kept finding,** highest severity first, then by file and line: the title, severity and category badges, `file:line` as a link that opens VS Code there (Q2), the code from 3 lines before the matched line to 3 after the quote's last line, with line numbers and the quoted lines highlighted, then the explanation and the suggested fix.
  - **"Dropped by the checker":** one row per dropped finding with its title (or "invalid finding"), the file and line it cited, the reason and the checker's detail. This section is open by default, so the checker's work is in plain sight.
  - **Run details:** tool calls, tool errors, schema rejections, the start time.
  - Light and dark themes, following the browser's setting.
- **`scan --open` opens `report.html`** instead of `report.md` (Q3).
- **Untrusted text stays text.** Model text (titles, explanations, fixes, evidence, the checker's details) and file content are all escaped with `html.escape`. Nothing from the model or the repo goes into an attribute other than through the same escaping, nor into a URL other than the link's path. The script never uses `innerHTML`; it only switches classes. A Content-Security-Policy `<meta>` tag allows only the page's own inline style and script, so even an escaping bug couldn't load anything from outside.
- **The terminal, a follow-up from the 021 demo:** when stdout isn't a terminal (output sent to a file or a pipe), the finding lines aren't cut, since there's no width to fit.
- **README:** a line on `report.html` and `--open`.

## Out of scope
- **An HTML version of `eval.md`.** Later, if wanted.
- **Changing the Action.** It uploads `report.md` and `result.json` only; adding `report.html` to the artefact is a one-line change for a later spec, if anyone wants it.
- **A command to rebuild `report.html` for older runs.** Their `result.json` is enough to do it, but the code context needs the repo as it was. Backlog.
- **SARIF.** Its own spec.
- **Any change to the findings schema, the checker's rules, the prompts or the tools.** No recording goes stale.

## Design
- **New module `src/auditor/html_report.py`**, so `reporting.py` stays about text: `render_html(result: ScanResult, root: RepoRoot | None) -> str`.
  - It's built from small functions returning strings, with `html.escape` at every insertion point, and a fixed CSS and JS block as module constants. There's no template engine (Q1).
  - **Code context** comes from `tools.files.load_text_lines(root, item.file)`, the same checked read the checker uses (ADR-018), so the page shows exactly what the checker read. If the file can't be read now (deleted, changed or refused), the card shows the evidence quote alone, with a note. `root=None` (used by tests) does the same.
  - **The VS Code link** is `vscode://file/<absolute path>:<line>`, with the absolute path built from `root.path` and the checker-verified repo-relative `item.file`, percent-encoded with `urllib.parse.quote`. Model text never reaches it.
- **`reporting.write_run(folder, result, messages, root=None)`** also writes `report.html`. `scan` and the live eval pass their `RepoRoot`.
- **`cli.py`:** `--open` launches `report.html`. When `sys.stdout.isatty()` is false, `finding_lines` gets no width limit.
- **ADR-024:** the HTML report is self-contained and built with the standard library, with escaping at every insertion and a CSP backstop.

## New dependencies needing approval
None, if Q1 goes with the standard library.

| Package | Version | Licence | Why |
|---|---|---|---|

## Live API use and cost
None. The tests use the fake query and fixed `ScanResult`s.

**Optional hand demo (Q4):** one new Haiku scan of loans, about $0.005 estimated, as in the 021 demo. I'd ask on the day.

## Acceptance criteria
- [ ] Every `scan` run folder holds `report.html`, and so does every live eval run's folder; replayed evals write no run folders, as today.
- [ ] The page lists each kept finding once, in severity, file, line order, with its title, severity, category, `file:line`, explanation and fix.
- [ ] Each card shows the code from 3 lines before the matched line to 3 lines after the quote's end (clipped to the file), with the right line numbers, and the quoted lines marked.
- [ ] When the file can't be read, the card shows the evidence quote and says the file couldn't be read; nothing raises.
- [ ] Each `file:line` link is `vscode://file/` + the percent-encoded absolute path + `:` + the line, for a path with spaces and non-ASCII characters too.
- [ ] Every dropped finding appears with its reason and detail; an invalid one (no `finding`) shows as "invalid finding".
- [ ] A finding whose title, explanation, fix and evidence hold `<script>`, `</pre>`, `"`, `'`, `&` and `javascript:`, and a repo file holding the same, render as text: parsing the page with `html.parser` finds exactly one `<script>` element (ours), no event-handler attributes, and no `href` that isn't `#...` or `vscode://file/...`.
- [ ] The page has a CSP `<meta>` with `default-src 'none'` and fetches nothing: no `src=` attributes, no `@import`, no `url(` in the CSS.
- [ ] Without JavaScript, every finding is visible (the filters start hidden, and the script reveals them).
- [ ] Each card carries `data-severity` and `data-category` matching its finding, and each filter checkbox names a value that occurs. (The script only hides cards whose values are unticked, so this, plus the by-hand check, covers the filters; there's no browser in the tests.)
- [ ] `scan --open` launches `report.html`.
- [ ] With stdout not a terminal, the finding lines aren't cut; with a terminal width, they are, as in 021.
- [ ] A snapshot test pins the whole page for one fixed `ScanResult` (`tests/snapshots/report.html`, updated with `UPDATE_SNAPSHOTS=1`).
- [ ] The committed recordings replay unchanged, and `uv run pytest`, `ruff check`, `ruff format --check` and `pyright` pass.

## Test plan
- **Unit, `html_report.py`:** ordering, the context window (including at the start and end of a file), unreadable files, the link encoding, dropped findings, the data attributes, the empty result ("No findings kept").
- **Escaping:** a hostile `ScanResult` plus a hostile file in a `tmp_path` repo, checked with an `html.parser.HTMLParser` subclass that collects every tag, attribute and `href`. This is a structural check, not a string search, so a missed escape can't hide behind a lucky substring.
- **Snapshot:** one realistic page, so any change to the output shows up as a diff in review.
- **CLI:** `report.html` written; `--open` launches it; finding lines not cut when stdout isn't a terminal (`CliRunner` output isn't a terminal, so the 021 width test sets one explicitly).
- **By hand:** open the snapshot page in a browser in both themes, try the filters, and click a link through to VS Code. Screenshots in the report.

## Risks and open questions
- **Q1. Build the page with the standard library or a template engine?**
  - (a) The standard library: `html.escape` plus small functions. No dependency, and every escape is visible in the code.
  - (b) Jinja2 (BSD-3-Clause), with autoescaping on. Templates are easier to read and change, but it's a new dependency, and autoescape doesn't cover every context (URLs, for one) by itself.

  **Recommend (a).** The page is one fixed layout, and I'd rather see each escape than trust a setting.
- **Q2. Absolute paths in the page.** The VS Code links need the scanned folder's absolute path, so `report.html` contains the full path, including my Windows user folder's name. That's fine on my machine, and the folder is gitignored, but it's worth knowing before sharing a report.
  - (a) Absolute links, and a line in the README saying so.
  - (b) A `--no-links` option to leave them out.
  - (c) No links at all.

  **Recommend (a).** The links are most of the page's convenience, and (b) can come later if I ever share one.
- **Q3. Which report does `--open` open?** (a) `report.html`; (b) `report.md`; (c) an option to choose. **Recommend (a):** it's the better one to read, and `report.md` is one folder away.
- **Q4. A hand demo after the build?** One new Haiku scan of loans (about $0.005 estimated, as in the 021 demo), then open its `report.html` and click through. An old run can't be re-rendered, because that's the out-of-scope rebuild command. **Recommend yes,** asked for on the day.
- **Risk: the page grows with the findings.** A run is capped at 40 turns and its findings at a few dozen, each with at most 20 quoted lines plus 6 of context, so the page stays well under a megabyte. No limit is needed.
- **Risk: VS Code isn't everyone's editor.** It's mine. Other editors' URL schemes can come later.
