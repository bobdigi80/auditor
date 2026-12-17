# 025: `auditor runs` and `auditor show`
Status: Built (2026-12-16); deviations 1–4 accepted (see the report). Approved (2026-12-16). Q1–Q3: recommendations accepted (read-only, no rebuilding; started times in UTC, labelled; no ADR).

## Goal
Two read-only commands for the runs a repo already has: `auditor runs` lists them, newest first, with each run's status, model, kept and dropped counts and estimated cost, and `auditor show` prints one run's summary and findings again (the latest by default) and can open its `report.html`. Looking back at a scan shouldn't mean digging through `.auditor/runs/` by hand or paying for a new scan.

## Why
- Every scan leaves a run folder, but the only way to find one again today is to browse `.auditor/runs/` and open files. The terminal summary disappears with the terminal.
- It's the next daily-use step after 021 (a command line), 022 (a page), 023 (sharing) and 024 (SARIF), and it's from the backlog ("Out of scope in spec 021").

## Scope
- **`auditor runs [PATH] [--out DIR] [--json]`:**
  - looks in `<PATH>/.auditor/runs/` (PATH defaults to `.`, as `scan` does), or in `--out DIR` for runs written elsewhere (`--out runs` in the clone);
  - lists each run folder that holds a valid `result.json`, newest first by its `started_at`, one line each: the run id (the folder's name), started (UTC), status, model, kept, dropped and estimated cost;
  - ends with a count, and says how many folders were skipped because they hold no `result.json` (eval folders, for example) or an invalid one;
  - with no runs, it says so ("No runs in <folder>.") and exits 0;
  - `--json` prints a list of objects with the same fields instead.
- **`auditor show [RUN] [--path PATH] [--out DIR] [--open] [--json]`:**
  - RUN is a run id from `auditor runs`, `latest` (the default), or the path to a run folder;
  - it prints exactly what `scan` printed at the end: the summary lines, one line per kept finding, the dropped count and the `report:` line (`report.html`, or `report.md` if an older run has no page);
  - `--open` opens `report.html` (or `report.md` if there's no page);
  - `--json` prints the run's `result.json`, re-serialised from the validated model;
  - an unknown run id, or no runs at all, exits 1 with a message naming the folder it looked in.
- **Untrusted input:** `result.json` sits inside the scanned repo, and a hostile repo could commit one there (`.auditor/.gitignore` stops accidents, not a deliberate `git add -f`). So:
  - every `result.json` is validated against `ScanResult`, and an invalid one is skipped (`runs`) or refused (`show`), never half-shown;
  - everything printed goes through `safe_text`, as `scan`'s output does;
  - files over 10 MB aren't read;
  - `.auditor`, `.auditor/runs` and each run folder must be real folders, not links (021's checks, ADR-023), or they're refused or skipped;
  - a RUN given as an id must name a folder directly inside the runs folder: no `/`, `\` or `..` (a path goes through the path form instead).
- **Nothing is written.** Both commands only read; no file in the run folder changes (Q1).
- **README:** both commands in "Use it on your own code" and the command reference.

## Out of scope
- **Rebuilding reports for older runs** (`report.html` before 022, `report.sarif` before 024). Q1 explains why it's left out.
- **Deleting or pruning runs.** `.auditor/` is ignored by git, so deleting it by hand is enough for now.
- **Comparing two runs of one repo.** `auditor compare` works on evals. A per-repo diff (new, gone and unchanged findings) would be its own spec.
- **Eval run folders.** `runs` lists scan runs only, and skipped folders are counted. `auditor compare` covers evals.
- **Any change to scans, the findings schema, the checker, the prompts or the tools.** No recording goes stale.

## Design
- **New module `src/auditor/runs.py`:**
  - `RunSummary` (a frozen dataclass: `id`, `folder`, `result`);
  - `runs_folder(path, out) -> Path`, with the link checks shared with `ensure_output_folder` (the check moves into a small function both use, without creating anything);
  - `list_runs(folder) -> tuple[list[RunSummary], int]`, the runs and how many were skipped;
  - `find_run(folder, run) -> RunSummary`, raising a `RunNotFound` error with a message.
  - Reads use `Path.stat().st_size` before `read_text`, then `ScanResult.model_validate_json`.
- **`cli.py`:** `runs` and `show` commands. The end of `scan`'s output (summary, finding lines, dropped count, report line) moves into one function, `print_result(result, folder)`, that `scan` and `show` both call, so the two can't drift. `--open` uses `typer.launch`, as `scan` does.
- **`reporting.run_lines(runs) -> list[str]`** formats the `runs` table, with columns sized to their contents and model text through `safe_text`.
- **No ADR** (Q3).

## New dependencies needing approval
None.

| Package | Version | Licence | Why |
|---|---|---|---|

## Live API use and cost
None. The tests write `result.json` files from fixed `ScanResult`s into temporary folders.

**Hand check (free):** `auditor runs` and `auditor show --open` on the demo copy of loans from today (one run), and on the clone's `samples/loans/repo` if it has runs.

## Acceptance criteria
- [ ] `runs` lists every valid run newest first by `started_at`, with id, started, status, model, kept, dropped and cost; it ends with the count and the skipped count.
- [ ] A folder with no `result.json`, an invalid one, or one over 10 MB is skipped and counted, never shown.
- [ ] With no runs folder, or an empty one, `runs` prints "No runs in <folder>." and exits 0.
- [ ] `runs --json` parses as a list with the same fields.
- [ ] `show` with no RUN shows the latest run; `show <id>` and `show <path>` show that run. The output matches, line for line, what `scan` printed for the same result (a test runs `scan` with the fake query, then `show`, and compares).
- [ ] `show --open` launches `report.html`, or `report.md` when there's no page; `show --json` prints the validated result.
- [ ] An unknown id, an id holding `/`, `\` or `..`, and no runs at all each exit 1 with a message naming the folder.
- [ ] Hostile text in a planted `result.json` (ESC sequences, BEL, the one-byte CSI, a bidi override in the model name, a title and the status detail) reaches neither command's output.
- [ ] A link at `.auditor` or `.auditor/runs` is refused; a run folder that's a link is skipped (Linux-only where Windows can't make the link, as in 021).
- [ ] Neither command writes or changes any file (a test compares the folder's files and modification times before and after).
- [ ] `pytest`, `ruff check`, `ruff format --check` and `pyright` pass; the recordings and snapshots are unchanged.

## Test plan
- `tests/test_runs.py`: listing, ordering, skipping, the limits, ids and paths, the link checks, hostile text, read-only.
- `tests/test_cli_runs.py`: both commands through `CliRunner`, `--json`, `--open` (with `typer.launch` patched), exit codes, and `scan` then `show` giving the same lines.
- Deliberate breaks: drop the `safe_text` call in the table; let an id hold `..`; skip validation. Each must fail a test.

## Risks and open questions
- **Q1. Should `show` rebuild missing reports?** Older runs have no `report.html` (before 022) or `report.sarif` (before 024). Options:
  - (a) no rebuilding;
  - (b) rebuild `report.sarif` only, which needs nothing but `result.json`;
  - (c) rebuild both. The page's code context would come from the repo *as it is now*, which may not be what the checker matched, so the highlighted lines could be wrong.

  **Recommend (a):** both commands stay read-only. My only runs from before 022 are throwaway demo copies, and (b) is a small later addition if it's ever wanted.
- **Q2. Started time: UTC or local?** Run ids and `started_at` are UTC, which is how the folders sort. Local time is friendlier, but a list mixing local times and UTC ids is confusing. **Recommend UTC, labelled.**
- **Q3. Does this need an ADR?** It's two read-only commands on files the tool already writes, with the untrusted-input rules of ADR-019 and ADR-023 applied. **Recommend no.**
- **Risk:** moving `scan`'s output into `print_result` touches 021's and 023's output. The existing terminal tests pin it, and the scan-then-show test pins the two together.
- **Risk:** a repo with thousands of runs would make `runs` slow. Each `result.json` is small and the 10 MB limit bounds each read. A `--limit` can come later if needed.
