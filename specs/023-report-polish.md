# 023: Report polish
Status: Built (2026-12-16); deviations 1–3 accepted (see the report). Approved (2026-12-16). Q1–Q4: recommendations accepted (control, bidi and format characters dropped, with unbreakable fences and code spans; the Action passes `--no-links`; the `report:` line names `report.html` only; no new ADR).

## Goal
Four small follow-ups to 021 and 022 that make the scan's reports easier to find, safer to share and safer to print. The terminal points at `report.html`. `--no-links` leaves the absolute path out of a page that's going to be shared. The Action's artefact carries `report.html`. `report.md` can't send control codes to a terminal or break its own Markdown.

## Why
- **The `report:` line** names `report.md`, but `report.html` is the page worth opening (022, decision 3, accepted 2026-12-16). The 2026-12-16 demo showed it: `--open` opened the HTML, and the terminal pointed at the Markdown.
- **`--no-links`:** each `report.html` link holds the scanned folder's absolute path, which can carry a user name (022, Q2). Today the only way to share a page safely is to edit it by hand.
- **The Action's artefact** uploads `report.md` and `result.json` only (out of scope in 022). The page is the most readable of the three.
- **`report.md` holds model text unescaped** (from the 021 build). `cat report.md` in a terminal passes any control codes in a title or explanation straight through. A backtick run in the evidence can also close the code fence early, so what follows renders as Markdown.

## Scope
1. **The terminal's `report:` line names `report.html`** after a scan (Q3). `eval`'s line still names `eval.md`. The "dropped by the checker (see the report)" line is unchanged.
2. **`scan --no-links`:**
   - every `file:line` in `report.html` is plain code (`<code>file:line</code>`) instead of a `vscode://` link, and the page holds no absolute path;
   - the code around each finding is still shown;
   - `--open` still works.
3. **The Action:**
   - uploads `report.html` with `report.md` and `result.json`;
   - passes `--no-links` (Q2), since a runner's checkout path is no use to anyone opening the artefact.
4. **`report.md` made safe** (Q1):
   - model text (title, explanation, fix, the dropped findings' titles) and the evidence lose C0 and C1 control characters (except newline and tab in the explanation, fix and evidence), DEL, and the bidi overrides and isolates;
   - the title is one line;
   - the evidence is fenced with a fence longer than any run of backticks inside it, and `file:line` is a code span that can't be closed early (the PR comment's `code_block` and `code_span`, moved to a shared module);
   - the checker's `detail` gets the same treatment, since it can quote model text.
5. **README:** the `report:` line, `--no-links`, the artefact's contents, and that `report.md` is safe to `cat`.

## Out of scope
- **Full Markdown escaping of `report.md`,** as the PR comment does it (backslashes before Markdown characters, word joiners in mentions and links). `report.md` is read on my own machine, not rendered on GitHub for others (Q1, option b).
- **Changing `report.html`** beyond the links. Its escaping is already tested (022).
- **SARIF, `auditor runs` / `show`, rebuilding `report.html` for old runs, an HTML `eval.md`.** Still in the backlog.
- **Any change to the findings schema, the checker's rules, the prompts or the tools.** No recording goes stale: replayed evals write no run folders, so `report.md` and `report.html` aren't in any snapshot built from recordings.

## Design
- **`html_report.render_html(result, root, summary, *, links: bool = True)`:**
  - `_card` builds the link only when `links` and `root` are both set;
  - the code context still comes from `root`;
  - a test parses the page and checks that no `href` starts `vscode:` and that the root's absolute path isn't in the text.
- **`reporting.write_run(..., links: bool = True)`** passes it through. `cli.scan` gets `--no-links` (`NoLinksOption`, help: "Leave the VS Code links, which hold the folder's full path, out of report.html."). Live eval runs keep links: they're on my machine.
- **`cli.scan`** prints `report: <folder>/report.html`.
- **`reporting.render_report`:**
  - a new `_md_text(text, *, one_line)` drops the characters in `safe_text`'s unsafe set except `\n` and `\t`, plus Unicode format characters (`Cf`), and flattens to one line when asked;
  - the evidence goes through `comment.code_block` and `file:line` through `comment.code_span`;
  - no Markdown escaping beyond that (Q1);
  - **a new module, `src/auditor/markdown.py`,** takes over `code_span`, `code_block` and `_longest_backtick_run`, moved unchanged from `comment.py`, which imports them from there. `comment` already imports `reporting` (`feedback_label`), so if `reporting` imported `comment` the two would import each other, the cycle 022's deviation 4 avoided. The PR comment's snapshot (`tests/snapshots/comment.md`) must not move.
- **`action.yml`:** `--no-links` on the scan line, and a third upload path, `.../*/report.html`. `test_each_scan_uploads_its_own_artefact` already checks that every path is under the keyed folder. A new test checks that the three files are uploaded and that the scan passes `--no-links`.
- **No new ADR.** These extend ADR-019 (model text escaped wherever it's shown), ADR-023 and ADR-024. Q4 asks whether the `--no-links` default deserves an ADR line.

## New dependencies needing approval
None.

| Package | Version | Licence | Why |
|---|---|---|---|

## Live API use and cost
None. The tests use the fake query and fixed `ScanResult`s. The Action change can only be tried live after merge (handoff gotcha), and isn't: no API key in CI, and the workflow is label-gated.

## Acceptance criteria
- [ ] After a scan, the terminal's last line is `report: <folder>/report.html`; `--json` output is unchanged; `eval` still names `eval.md`.
- [ ] `scan --no-links` writes a `report.html` with no `vscode://` href and no occurrence of the root's absolute path (in either slash style), and with each card's code context still present.
- [ ] Without `--no-links`, the page is unchanged: the `report.html` snapshot doesn't move.
- [ ] `action.yml` uploads `report.md`, `result.json` and `report.html` from the keyed folder, and its scan passes `--no-links`.
- [ ] A finding whose title, explanation, fix and evidence hold ESC sequences, a C1 CSI (0x9B), BEL, a bidi override and a run of four backticks gives a `report.md` with:
  - none of those control characters;
  - a title on one line;
  - an evidence fence longer than four backticks, so the evidence is one code block;
  - the explanation's line breaks kept.
- [ ] A dropped finding whose title and detail hold the same characters is listed on one line, without them.
- [ ] A `file:line` holding a backtick still makes one code span (the checker verifies paths, so this is defence in depth).
- [ ] `pytest`, `ruff check`, `ruff format --check` and `pyright` pass; the recordings replay unchanged.

## Test plan
- Unit tests in `tests/test_html_report.py` (`links=False`) and a new `tests/test_report_md.py` (hostile text, fences, line breaks).
- `tests/test_cli_scan.py`: the `report:` line, `--no-links` end to end with the fake query.
- `tests/test_workflows.py`: the upload paths and `--no-links` in the Action.
- Deliberate breaks (as in 013 and 016): remove `--no-links` from `action.yml`, and remove the control-character filter, to check that a test fails each time.

## Risks and open questions
- **Q1. How far to escape `report.md`?**
  - (a) Reuse the PR comment's `escape_text` in full: safe in every renderer, but the file fills with backslashes and invisible word joiners, so it's worse to read in a terminal or editor.
  - (b) Drop control, bidi and format characters, and make the fences and code spans unbreakable. Markdown in model text still renders as Markdown.

  **Recommend (b).** The threat here is a terminal acting on codes, plus a fence closing early. VS Code's Markdown preview doesn't run scripts by default, and raw HTML in model text would show only on my own machine.
- **Q2. Should the Action pass `--no-links`?** Its links would point into the runner's home folder, which only leaks the runner layout but is no use to anyone. **Recommend yes.**
- **Q3. Should the `report:` line name `report.html` only, or both files?** Both would add a line, or make one long line. `report.md` sits in the same folder. **Recommend `report.html` only** (022, decision 3).
- **Q4. Does this need an ADR?** Links stay on by default (a page is local unless I choose to share it), and the Action always passes `--no-links`. ADRs are append-only, so recording that would mean a short ADR-025. **Recommend no ADR.** It refines ADR-024 rather than changing it, and the README and this spec record it.
- **Risk:** moving the fence helpers touches the PR comment's code. It's a move with no change in behaviour, guarded by the comment snapshot and its existing escaping tests.
- **Hand check (free):** scans can't be replayed, so the end-to-end `--no-links` check uses the fake query. By hand, I'll `cat` a hostile `report.md` in Git Bash and open it in VS Code's preview, and open a `--no-links` page in headless Edge. No live run is planned. A live one with Haiku would be about $0.005, only if you ask.
