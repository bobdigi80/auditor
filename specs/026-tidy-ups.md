# 026: Tidy-ups: a snapshot banner, SARIF context regions and rule help links
Status: Built (2026-12-17); deviations 1–2 accepted (see the report). Approved (2026-12-17). Q1–Q3: recommendations accepted (helpUri only, no `help` text; a README section per category; the banner in the snapshot only).

## Goal
Three small items from the backlog. The pinned `report.html` snapshot should say it's a test page, so nobody tries to click its placeholder links again. `report.sarif` should give each result the code around it (`contextRegion`) and each rule a help link (`helpUri`), the two advisory notes Sarif.Multitool left in spec 024 (SARIF2011, SARIF2012).

## Scope
1. **A banner on the `report.html` snapshot.** `tests/snapshots/report.html` gets a visible line at the top of the page and a marked `<title>`, both added by the snapshot test itself. Real reports don't change.
2. **`contextRegion` per SARIF result:** the code around the quote, `CONTEXT_LINES` (3) either side, clamped to the file, as `report.html` shows it.
3. **`helpUri` per SARIF rule**, pointing at a new README section with one heading per category.
4. The docs: README, architecture, PLAN's backlog (three items marked done), the report and the journal.

## Out of scope
- Uploading SARIF to GitHub code scanning, and with it `partialFingerprints` and per-rule `help` text (the backlog's next SARIF item; it needs repo settings first).
- Any change to the findings schema, the checker, the prompts or the tools. No recording goes stale.
- OWASP/CWE tags, a per-repo config file, rebuilding older reports, an HTML `eval.md`.

## Design

### 1. The snapshot banner
`test_matches_the_snapshot` in `tests/test_html_report.py` already rewrites the page before comparing it: the root's path becomes `<root>`. It will also:
- put `<p><strong>Test snapshot.</strong> The links hold a &lt;root&gt; placeholder and won't open. A real report is in a scanned repo's <code>.auditor/runs/</code>.</p>` straight after `<body>`;
- put `TEST SNAPSHOT: ` at the start of the `<title>`.

The test asserts each insertion point occurs exactly once before rewriting, so a change to the page's skeleton fails loudly rather than leaving the banner out. The banner uses no `style` attribute and no new class, so the page's hashed CSP is unaffected. `render_html` doesn't change: the banner exists only in the committed file.

### 2. `contextRegion`
`sarif.py` will read the file through the same checked read as `report.html` and the checker (`load_text_lines(root, item.file)`, so `RepoRoot.read_checked`):
- `render_sarif(result, root: RepoRoot | None = None)` and `sarif_json(result, root=None)`. `reporting.write_run` passes the `root` it already has. That covers `scan` and live eval runs.
- Each result's `physicalLocation` gains `"contextRegion": {"startLine": s, "endLine": e, "snippet": {"text": ...}}`, where `s = max(1, first - CONTEXT_LINES)`, `e = min(len(lines), last + CONTEXT_LINES)`, and the snippet is those lines joined with `\n`, through `clean_text`. File content is untrusted too, so it gets the same treatment as the evidence.
- With no root, or if the read fails (`ToolError`, `OSError`), the result has no `contextRegion`. SARIF makes it optional, so the result is still valid. This is the SARIF version of `report.html`'s "quote as the model gave it" fallback.
- `CONTEXT_LINES` moves from `html_report.py` to `findings.py`, beside `quote_lines`, so both reports use one number. Moving it is the Python way to share a constant: a module-level name that both modules import.

### 3. `helpUri`
- README gains a `## Finding categories` section (after "How it works") with one `###` heading per category, named by its id in backticks (`` ### `bug` ``). Under each heading go two or three sentences: what it covers (as `RULES` says), and one example from the loans sample. GitHub makes the anchors `#bug`, `#security`, `#error_handling`, `#resource_leak`, `#dead_code` and `#test_gap`.
- Each rule gains `"helpUri": f"{INFORMATION_URI}#{category.value}"`, for example `https://github.com/bobdigi80/auditor#test_gap`.
- A test reads `README.md`, turns each `###` heading into its GitHub anchor (lower case, backticks and punctuation other than `-` and `_` removed, spaces to `-`), and asserts every rule's fragment is one of them. If someone renames a heading, the help links fail in CI, not just on GitHub.

### Snapshots
`tests/snapshots/report.sarif` gains the six `helpUri`s and a `contextRegion` per result. `tests/snapshots/report.html` gains the banner and title. No other snapshot moves (`comment.md`, `recordings.scores.json`). I'll predict the diff before running `UPDATE_SNAPSHOTS=1`, per the handoff.

### Hand check
Once more, Sarif.Multitool 5.10.0 (`sarif validate`, installed outside the repo, as in 024) on the new snapshot and on a scan-shaped file with a root. Expect 0 errors and 0 warnings, and SARIF2011 and SARIF2012 gone from the notes. It isn't a project dependency and isn't in CI. Then the SARIF Viewer, now installed: the context should show in a result's details.

## New dependencies needing approval
None. Sarif.Multitool (MIT) is used by hand only, outside the repo, as in 024.

| Package | Version | Licence | Why |
|---|---|---|---|
| (none) | | | |

## Live API use and cost
None. No model run; no recording changes.

## Acceptance criteria
- [ ] `tests/snapshots/report.html` shows a "Test snapshot" banner as the first thing in its body, and its title starts `TEST SNAPSHOT: `. `render_html`'s output for a real run has neither.
- [ ] The snapshot test fails if `<body>` or the `<title>` it rewrites isn't found exactly once.
- [ ] Every SARIF result scanned with a root has a `contextRegion` that contains its `region` (start ≤ start, end ≥ end), stays within the file, and has a snippet equal to those lines of the file.
- [ ] Near the top and bottom of a file, the context is clamped (line 1; the last line).
- [ ] With no root, or a file that can't be read now, a result has no `contextRegion` and the log is otherwise unchanged.
- [ ] Hostile file content (an escape code, a bidi override) in the context lines is gone from the snippet, raw and escaped. The test first asserts the hostile line is inside the context.
- [ ] `report.html` and `report.sarif` use one `CONTEXT_LINES`.
- [ ] Every rule has a `helpUri` of `https://github.com/bobdigi80/auditor#<category>`, and each fragment is the anchor of a README heading.
- [ ] The file still holds no absolute path (the existing test, re-run with a root).
- [ ] Sarif.Multitool: 0 errors and 0 warnings on the new snapshot; SARIF2011 and SARIF2012 gone (by hand, in the report).
- [ ] ruff, ruff format, pyright strict and the full pytest run pass; no recording goes stale.

## Test plan
- Unit tests in `tests/test_sarif.py` for the context region: present, contains the region, clamped at both ends, missing without a root or when the file is gone, hostile text removed.
- A README anchor test in `tests/test_sarif.py`.
- The snapshot test changes in `tests/test_html_report.py`, plus a test that a rendered page has no banner.
- Deliberate breaks, applied one at a time with the break script: drop `contextRegion`'s clamp, take `clean_text` off the context snippet, change a README heading, and remove the banner insertion. Each one must fail at least one test.
- Snapshots regenerated with `UPDATE_SNAPSHOTS=1`, the diff checked against a prediction.

## Risks and open questions
- **Q1: how much rule help?** (a) `helpUri` only, as the backlog says; (b) also a `help` object (`text` and `markdown`) per rule, which GitHub code scanning shows in its alert view. **Recommend (a).** `help` matters only once we upload to code scanning, and that spec can write it alongside `partialFingerprints`.
- **Q2: where do the category pages live?** (a) a README section, one `###` per category; (b) a separate `docs/CATEGORIES.md`, linked as `.../blob/main/docs/CATEGORIES.md#bug`. **Recommend (a).** The README already explains the findings, and its URL is the shortest. The cost is six short headings in an already long README.
- **Q3: the banner: in the snapshot only, or a real feature?** (a) the snapshot test adds it; real reports never change; (b) a `render_html(..., banner=...)` option. **Recommend (a).** Nothing outside the test needs a banner, and (a) keeps `render_html`'s output and its CSP exactly as they are.
- **Risk: help links point at `main`'s README.** A link in an old `report.sarif` could break if a heading is renamed later. The anchor test stops that within this repo's history, but not for files already written. That's acceptable for advisory links.
- **Risk: a bigger SARIF file.** Six extra lines per result: a few KB for a typical scan.
