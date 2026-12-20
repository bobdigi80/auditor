# 036: An HTML eval report
Status: Approved (2026-12-20). All open questions: recommendations accepted.

## Goal
`auditor eval` writes `eval.md`, a set of Markdown tables that are hard to read in a terminal and plain in a viewer. Write an `eval.html` beside it, styled like `report.html`, so one eval run can be read at a glance: recall and precision per sample, which bugs were found in how many runs, each run's numbers, and the findings to review.

## Scope
1. **`eval.html`** in every eval run folder, beside `eval.md` and `eval.json`, written by `reporting.write_eval`. It holds the same facts as `eval.md`, in the same order:
   - a header with the mode, model, effort, feedback, caps and start time, and the summary lines;
   - per sample: a problem banner if the sample had one; recall and precision as two large figures with their ranges; the planted bugs table (k of N, with a small bar per bug), decoys and extras; the runs table; and the "For review" list.
2. **`auditor eval --open`** opens `eval.html` when the run finishes (as `scan --open` opens `report.html`).
3. Docs: README's eval section, the architecture's run-folder description, PLAN (backlog item done), the journal.

## Out of scope
- An HTML version of `auditor compare`'s output. It's a natural follow-up, and the page's building blocks could be reused, but it goes in the backlog.
- Any change to `eval.md` or `eval.json`, or to scoring.
- Charts beyond a plain CSS bar per bug: no JavaScript charting and no new dependencies.

## Design
- A new module, `src/auditor/eval_html.py`, with `render_eval_html(result: EvalResult) -> str`. It shares with `html_report.py` the escaping helper (`_e`), the hashed content security policy, and the colour scheme (light and dark). It does that by moving the shared pieces into a small `html_common.py`, not by copying them. `report.html`'s output must not change: its snapshot test proves it.
- **No script.** The page needs no filters, so its policy is `default-src 'none'; style-src 'sha256-...'; base-uri 'none'; form-action 'none'`, with no `script-src` at all.
- **Everything from the model is escaped.** The "For review" list holds finding titles, which are model text, and file paths from the findings. They go through `_e` after `clean_text` (the same treatment as `report.html`). Recording paths are shown as text, not links.
- `write_eval` writes the file with `newline="\n"`, like `report.html`.
- `--open` uses `typer.launch` on the file, as `scan --open` does.

## New dependencies needing approval
None.

| Package | Version | Licence | Why |
|---|---|---|---|
| (none) | | | |

## Live API use and cost
None. Tests and the hand check replay committed recordings.

## Acceptance criteria
- [ ] Every `auditor eval` run folder holds `eval.html` beside `eval.md` and `eval.json`.
- [ ] The page shows every fact `eval.md` shows; a test checks that each sample's recall, precision, every bug id with its k of N, and every run's recording name appear in both files.
- [ ] A pinned snapshot, `tests/snapshots/eval.html`, made from a replay of committed loans recordings, with a test banner like `report.html`'s snapshot.
- [ ] A hostile test: a finding titled `<script>alert(1)</script>` with a bidi control character in an "unlisted" outcome is kept by scoring and shown escaped and cleaned. It asserts the finding reaches the "For review" list first.
- [ ] The page's policy has no `script-src`, and the style hash matches the page's style (a test recomputes it).
- [ ] `report.html`'s snapshot is unchanged after the shared code moves.
- [ ] `auditor eval --open` calls the launcher with `eval.html` (a test with the launcher patched).
- [ ] Checked in headless Edge in light and dark, with screenshots under `reports/036/`.
- [ ] ruff, ruff format, pyright strict and the full pytest run pass; no recording goes stale.

## Test plan
Tests first for the facts-in-both-files check, the escaping and the policy. A snapshot pins the whole page. Deliberate breaks: (1) drop the `_e` around a title: the hostile test fails; (2) change one byte of the style: the hash test fails; (3) skip writing `eval.html`: the run-folder test fails.

## Risks and open questions
- **Q1: `--open` on `eval`?** (a) Yes, as above; (b) leave it out. **Recommend (a).** It's two lines and matches `scan`.
- **Q2: share the style with `report.html`, or give the eval page its own?** (a) A shared `html_common.py` with the escaping, the policy builder and the base style, each page adding its own rules; (b) a separate copy. **Recommend (a),** with `report.html`'s snapshot as the guard.
- **Risk: the shared-code move changes `report.html`.** The snapshot test catches any byte that moves. If the move can't be made byte-for-byte, the build stops and reports it rather than regenerating that snapshot.
