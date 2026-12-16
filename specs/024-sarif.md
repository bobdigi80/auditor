# 024: SARIF output
Status: Built (2026-12-16); deviations 1–4 accepted (see the report). Approved (2026-12-16). Q1–Q4: recommendations accepted (structural tests plus Sarif.Multitool once by hand; no `originalUriBaseIds`; only the dropped count; the SARIF Viewer extension for the hand check, installed by Ian or on his word).

## Goal
Every scan also writes `report.sarif`: the kept findings in SARIF 2.1.0, the standard format for static-analysis results. Any SARIF tool can then read Auditor's findings, starting with VS Code's SARIF Viewer, and GitHub code scanning later.

## Why
- **Findings where I already work.** VS Code's SARIF Viewer extension lists the results by file and rule, jumps to each line, and keeps them beside other tools' results. `report.html` is a page I read; SARIF puts the same findings in the editor's own list.
- **The road to GitHub code scanning.** Code scanning takes SARIF uploads and shows them as alerts on PRs and in the Security tab. This spec makes the file; uploading it is a later, separate step (out of scope) because it needs a workflow permission.
- **A home for OWASP/CWE tags.** SARIF rules carry tags and taxonomies, so if security tagging is ever wanted (backlog), it has a standard place to go.
- From the backlog: "SARIF output" (from my question "is it hard to use?", 2026-12-15).

## Scope
- **`report.sarif` beside `report.md` and `report.html`** in every run folder that `scan` writes and in each live eval run's folder (both go through `write_run`). It's UTF-8 JSON with LF line endings.
- **One SARIF `run`** with:
  - **`tool.driver`:** name `Auditor`, `version` (`auditor.__version__`), `informationUri` (the GitHub repo), and **one rule per category**: six rules with ids `bug`, `security`, `error_handling`, `resource_leak`, `dead_code` and `test_gap`, each with a short and a full description written by us, not the model;
  - **one `result` per kept finding,** in `findings.by_severity` order:
    - `ruleId` and `ruleIndex`: the finding's category;
    - `level`: high → `error`, medium → `warning`, low → `note`;
    - `message.text`: the title, then the explanation, then "Fix: " and the suggested fix, as paragraphs separated by blank lines;
    - one `location`: `artifactLocation.uri` is the checker-verified repo-relative path (percent-encoded, forward slashes) with `uriBaseId: "SRCROOT"`; `region.startLine` is the matched line, `endLine` is the matched line plus the quote's line count minus 1, and `region.snippet.text` is the evidence;
    - `properties`: `severity` (Auditor's own word) and `category`;
  - **`invocations`:** one entry, with `executionSuccessful` true only for a completed scan, plus the model, effort, turns, tokens, estimated cost and checker feedback as `properties` (O1: the run's facts travel with its results);
  - **no absolute paths anywhere.** `SRCROOT` isn't given an `originalUriBaseIds` value (Q2), so the file can be shared as it is, and a viewer resolves paths against the open workspace.
- **Only kept findings are results** (ADR-005: nothing the checker dropped reaches a reader as a finding). The dropped count is in the invocation's `properties` (Q3).
- **Model text made safe:** the title, explanation, fix and evidence go through the same control, bidi and format character filter as `report.md` (spec 023), made a shared function instead of `reporting._md_text`. JSON escaping handles quotes and backslashes; the filter stops a viewer showing invisible or reordering characters.
- **README:** what `report.sarif` is, and how to view it in VS Code (the SARIF Viewer extension, Q4).

## Out of scope
- **Uploading to GitHub code scanning.** It needs `security-events: write` in a workflow and code scanning switched on for the repo, which are GitHub repo settings (CLAUDE.md: ask first). A later spec, if wanted.
- **Adding `report.sarif` to the Action's artefact.** A one-line follow-up for the code-scanning spec.
- **OWASP/CWE tags** (a schema change and a re-record). SARIF has room for them later.
- **SARIF `fixes`.** They need exact text replacements, and Auditor's suggested fix is prose; it goes in the message.
- **`partialFingerprints`.** GitHub's upload action computes them when they're missing; they matter only once alerts are tracked across runs.
- **Any change to the findings schema, the checker's rules, the prompts or the tools.** No recording goes stale: replayed evals write no run folders.

## Design
- **New module `src/auditor/sarif.py`:** `render_sarif(result: ScanResult) -> dict[str, object]`, plus `SARIF_VERSION = "2.1.0"`, the published schema URI, `RULES` (the six rule texts) and `LEVELS`. It's built from plain dicts and lists, not pydantic models, because it's write-only output whose shape the tests pin. `write_run` writes it with `json.dumps(..., indent=2, ensure_ascii=False)`.
- **Shared text cleaning:** `reporting._md_text` becomes a public `clean_text(text, *, one_line=False)` in `auditor/markdown.py`, renamed because it's no longer only for Markdown. `reporting` and `sarif` both import it, so there's no cycle (`markdown` imports nothing from the package).
- **The quote's line count** uses the same rule as `html_report._quote_lines` (blank lines at either end trimmed). That function moves to `findings.py` as `quote_line_count` (or similar) so both modules share it, as `by_severity` did in 022.
- **Paths:** `urllib.parse.quote(item.file, safe="/")`. The checker's path is already repo-relative with forward slashes.
- **No CLI change.** `report.sarif` is always written; `--open` still opens `report.html`.

## New dependencies needing approval
None in the project. For one check by hand (Q1), not in CI:

| Package | Version | Licence | Why |
|---|---|---|---|
| `Sarif.Multitool` (a .NET global tool, `dotnet tool install --global Sarif.Multitool`) | latest 4.x | MIT (microsoft/sarif-sdk); to confirm on the day | `sarif validate` checks a file against the SARIF 2.1.0 schema and its rules, once by hand, on a sample `report.sarif` |

## Live API use and cost
None. The tests use fixed `ScanResult`s and the fake query.

## Acceptance criteria
- [ ] Every `scan` run folder and every live eval run folder holds `report.sarif`; replayed evals write no run folders.
- [ ] The file parses as JSON with `version` `2.1.0`, a `$schema`, one run, a driver named `Auditor` with the package version, and exactly six rules, whose ids are the six categories.
- [ ] One result per kept finding, in severity, file, line order, none for dropped findings; each has the right `ruleId`, `ruleIndex`, `level`, message (title, explanation, fix), relative `uri` with `uriBaseId` `SRCROOT`, `startLine`, `endLine` and snippet.
- [ ] A two-line quote gives `endLine` = `startLine` + 1; a quote with blank lines at either end counts only its non-blank span.
- [ ] A path with a space and a non-ASCII character is percent-encoded in `uri`.
- [ ] No absolute path: the scanned root, in either slash style, appears nowhere in the file, and there's no `originalUriBaseIds`.
- [ ] Hostile model text (ESC sequences, BEL, the one-byte CSI, a bidi override, a word joiner) appears nowhere in the file, raw or JSON-escaped (`\u001b`, `\u202e` and so on).
- [ ] A scan that stopped at a cap or with an error still writes `report.sarif`, with `executionSuccessful` false.
- [ ] The invocation's `properties` carry the model, effort, turns, tokens, estimated cost, checker feedback and dropped count.
- [ ] A snapshot pins `report.sarif` for a fixed result (`tests/snapshots/report.sarif`).
- [ ] `pytest`, `ruff check`, `ruff format --check` and `pyright` pass; the recordings replay unchanged; the `report.md` and `report.html` snapshots don't move.

## Test plan
- `tests/test_sarif.py`: structure, ordering, levels, regions, paths, the hostile text, the failed-run case and the snapshot, all from fixed `ScanResult`s built with the real checker (as `test_html_report.py` does).
- `tests/test_cli_scan.py`: the run folder lists `report.sarif`.
- `tests/test_report_md.py`: still passes after the rename to `clean_text`.
- Deliberate breaks: map `low` to `warning`; emit a dropped finding; put the absolute root in `originalUriBaseIds`. Each must fail a test.
- **By hand** (free): `sarif validate` on a sample file (Q1), and the file opened in VS Code's SARIF Viewer (Q4) with a screenshot in `reports/024/`.

## Risks and open questions
- **Q1. How should the file be checked against the SARIF schema?**
  - (a) Structural tests only;
  - (b) add `jsonschema` (MIT) as a dev dependency and vendor the SARIF 2.1.0 schema file, whose licence would need checking;
  - (c) structural tests, plus Microsoft's `Sarif.Multitool` once by hand, outside the repo and not in CI.

  **Recommend (c):** no new project dependency, no vendored file, and the validator is the reference one. It runs on the .NET SDK already installed.
- **Q2. Should `SRCROOT` get the absolute root (`originalUriBaseIds`)?** With it, a viewer can find files without the workspace open, but every shared file carries the local path, the issue `--no-links` fixed. **Recommend no.** Open the repo in VS Code and the viewer resolves paths against it.
- **Q3. Should dropped findings be in the SARIF?** SARIF has `suppressions` and notifications that could hold them, but a consumer like GitHub might still show them. **Recommend no:** only the count, in `properties`. `report.html` and `report.md` already show what the checker dropped and why.
- **Q4. Install the SARIF Viewer extension for the hand check?** It's Microsoft's `MS-SarifVSCode.sarif-viewer`, installed into your VS Code. **Recommend yes,** but you install it (or tell me to run `code --install-extension MS-SarifVSCode.sarif-viewer`).
- **Risk:** SARIF is a large spec, and GitHub accepts a subset with its own limits (for example, a rule's `help` and `security-severity` affect how alerts show). The file is kept to the core fields both consumers read; the code-scanning spec would check GitHub's specifics.
- **Risk:** moving `_quote_lines` and renaming `_md_text` touch 022's and 023's code. Both are moves with no change in behaviour, guarded by their snapshots and tests.
