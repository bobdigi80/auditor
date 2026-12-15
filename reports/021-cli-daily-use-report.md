# Report: 021 A command line for daily use
Date: 2026-12-15

## Summary
`auditor` now installs as a command (`uv tool install git+https://github.com/bobdigi80/auditor`) and works from any folder. `auditor scan` with no path audits the current folder. Before it starts, it prints the model and the caps. When it finishes, it lists each verified finding in the terminal, highest severity first, then the report's path; `--open` opens the report.

Runs now go to `.auditor/runs/` inside the scanned repo. That folder ignores itself in git, and the agent's tools never see it. Without that, the next scan would have read the last one: a test written before the fix showed the checker **keeping** a finding that quoted an earlier run's report.

Model text reaches the terminal only through `safe_text`, so a finding can't send escape codes to the console, and a cp1252 console can't crash on it. There are no new dependencies, no recording went stale, and nothing ran live.

## Added
- **`reporting.py`**
  - `safe_text`: replaces C0 and C1 controls, DEL, and the bidi overrides and isolates with `?`, and turns line breaks and tabs into a space.
  - `finding_lines`: one line per kept finding, sorted by severity, then file, then line, with aligned columns, cut to the terminal's width with `...`.
  - `start_line`: names the model, effort and both caps.
  - `ensure_output_folder`: creates `.auditor/` with a `.gitignore` of `*`, and refuses links and wrong types at its three names (see Deviations).
  - `tolerate_unencodable`: sets a text stream to write `?` for characters its encoding lacks.
  - `OUTPUT_DIR`.
- **`cli.py`**
  - `scan` takes an optional path, defaulting to `.`.
  - `--out` defaults to `None`, meaning `<root>/.auditor/runs`.
  - New `--open` flag.
  - `EVAL_OUT_DEFAULT` keeps `eval` on `runs/`.
  - The app's callback calls `tolerate_unencodable` on stdout and stderr.
- **`tools/sandbox.py`:** `.auditor` added to `IGNORED_DIRS`.
- **Tests** (44 new, 778 in all):
  - `tests/tools/test_auditor_folder.py` (7): the tools and the checker never see `.auditor/`.
  - `tests/test_terminal_output.py` (37): `safe_text`, the finding lines, the start line, the output folder and its link checks, the encoding fallback, and the CLI end to end, including a `git init` repo whose `git status` doesn't change.
- **ADR-023:** scan output lives in a self-ignoring `.auditor/` in the scanned repo, hidden from the tools.

## Changed
- `scan`'s terminal output. The summary's "findings" line no longer carries the report path. It's followed by the finding lines, "N dropped by the checker (see the report)" when any were dropped, and `report: <path>` last. `--json` is unchanged.
- `verify` prints each `KEPT`/`DROPPED` line through `safe_text`.
- **Tests:** `test_cli_scan.py` (the start line and the report line's new place) and `test_feedback_default.py` (the feedback line is now line 4, not the last line).
- **README:**
  - a new "Use it on your own code" section before "How it works";
  - "Prerequisites" is now under "Working on Auditor";
  - "Scan a repository" describes the new defaults, output and folder.
- **Architecture:** the scan data flow, step 5, and the ignored-directories list.
- **PLAN:** the 021 row, and seven backlog items from today's conversation and this build.

## Deviations from spec
1. **More link checks than the spec named.** The spec only said an existing `.auditor` would get a `runs/` added. The review (S6) found a scanned repo could also commit `.auditor/runs` or `.auditor/.gitignore` as a link, sending the run folders, or a new `.gitignore` file, outside the repo. A link (symlink or junction) at any of the three names is now refused, as is a file where a folder should be. The `.gitignore` is created with `open("x")`, which fails rather than write through a link.
2. **`safe_text` covers more than control characters.** It also replaces the bidi overrides and isolates (U+202A–U+202E, U+2066–U+2069), which can make a terminal show text in a different order from how it's stored.
3. **The live progress lines go through `safe_text` too.** These are the `  read_file <path>` lines on stderr. The path is model input, so the same reasoning applies. The spec only named titles.
4. **The install check used a plain install, not `--editable`.** I installed the branch, and then GitHub `main`, into throwaway tool folders in the session scratchpad (`UV_TOOL_DIR`, `UV_TOOL_BIN_DIR`), so your own uv tools weren't touched. Both ran `--version` and `scan --help` from an unrelated folder, and nothing was written to that folder.

## Acceptance criteria
- [x] From another folder, a scan writes under `<repo>/.auditor/runs/`: `test_from_another_folder_a_scan_writes_beside_the_scanned_code`.
- [x] The first scan creates `.gitignore` with `*`, and an existing one is left alone: `test_the_output_folder_ignores_itself`, `test_an_existing_gitignore_is_left_alone`.
- [x] `git status --porcelain` is unchanged by a scan: `test_a_scan_leaves_git_status_unchanged`.
- [x] The tools never show or open `.auditor/`, at any depth or case: `tests/tools/test_auditor_folder.py` (list, grep, 4 reads, and the checker).
- [x] `--out` writes there, with no `.auditor/` in the repo: `test_out_writes_there_and_leaves_the_repo_alone`.
- [x] No path scans the current folder: `test_with_no_path_the_current_folder_is_scanned`.
- [x] The terminal lists the findings in order, then the dropped count, then the report: `test_the_terminal_lists_the_findings_then_the_report`, `test_findings_are_listed_by_severity_then_file_then_line`, `test_the_columns_line_up`, `test_nothing_dropped_no_dropped_line`.
- [x] `--json` is only the result: `test_json_output_is_only_the_result`, `test_json_output_parses_back`.
- [x] Control characters are replaced and a long title is cut: `test_safe_text_makes_model_text_one_harmless_line` (9 cases), `test_a_hostile_title_prints_as_one_harmless_line`, `test_a_long_title_is_cut_to_the_width`.
- [x] A cp1252 stdout doesn't crash on U+2060: `test_a_cp1252_console_doesnt_crash_on_model_text`, `test_a_cp1252_stream_replaces_what_it_cant_encode`. A deliberate break (the fallback turned off) made the CLI test fail with `UnicodeEncodeError`, then it was restored.
- [x] `verify` prints titles safely: `test_verify_prints_titles_safely`.
- [x] `--open` launches the report once, after it's written, and only with the flag: `test_open_launches_the_report_once`, `test_without_open_nothing_is_launched`.
- [x] The start line names the model, effort and caps: `test_the_start_line_names_the_model_effort_and_caps`, `test_the_start_line_shows_the_caps`, `test_progress_goes_to_stderr`.
- [x] `eval` still defaults to `runs/`, and the Action is unchanged: `test_eval_still_defaults_to_runs`; `tests/test_workflows.py` passes untouched.
- [x] The recordings replay unchanged: `tests/test_committed_recordings.py` passes with no snapshot update.
- [x] The README has the user section, and the contributor prerequisites are under their own heading: see "Use it on your own code" and "Working on Auditor".
- [x] `pytest` (768 passed, 10 skipped), `ruff check`, `ruff format --check` and `pyright` (0 errors) all pass.

## Review findings (REVIEW_CHECKLIST.md)
- **S6, raised and fixed:** links at `.auditor/runs` or `.auditor/.gitignore` could redirect writes outside the repo (deviation 1). Three tests now cover it. The dangling-`.gitignore` case needs symlink rights, so it skips on this Windows machine and first runs on Linux in CI. Docker Desktop wasn't running, so I couldn't try it locally.
- **P1:** `.auditor` is ignored at every depth and in every case, through the same `IGNORED_DIRS` match as `.git`.
- **P5:** the agent's tools are still read-only. The only new writes are the CLI's own, in a folder the tools can't see.
- **P3:** model text printed to the terminal now goes through `safe_text`. The schema already refuses titles over 120 characters or with a line break, but it doesn't refuse control characters, so an escape code got through to the console before this.
- **D2:** `--open` and the default path are options. No setting was hard-coded.
- **O1:** the start line now shows the caps as well as the model.
- **Process catch:** the Write tool turned the `\u2060` and bidi escapes I typed into real invisible characters in `reporting.py` and the new test file (the handoff's 017 gotcha). They were caught in the formatter's output and turned back into escapes by a script, and no other file has any.
- **P2, S3, S7, S10, D7:** nothing to raise. There are no live calls, no shell strings, no secrets and no new dependencies.

## Risks and concerns
- **`uv tool upgrade auditor` is unproven.** Today it said "Nothing to upgrade", which is right, because `main` hasn't changed. Whether it picks up a new merge from a git install is only provable after this PR merges. The README gives `uv tool install --reinstall git+...` as the fallback.
- **One test only runs on Linux** (the dangling `.gitignore` link). It passed in PR #23's CI run (776 passed, 2 skipped, neither of them this one).
- **`report.md` holds model text as it is.** Printing it with `cat` could pass control codes to a terminal. It's in the backlog. `--open` hands the report to your Markdown viewer, not the terminal.
- **Scans of samples from the clone** now write into `samples/<name>/repo/.auditor/`, unless given `--out runs`. That folder is ignored by git and the tools, and no sample's recordings or proofs depend on it.

## Decisions needing approval
**Answered 2026-12-15:** CI passed on PR #23.
1. Deviations 1–4 are accepted.
2. The live hand demo: yes, run before merging (see "Live hand demo" below).
3. Next: the HTML report (spec 022).

1. **Accept deviations 1–4?** **Recommend yes.** 1 and 3 close holes the spec didn't foresee; 2 widens a safety net; 4 kept your machine untouched.
2. **Q4, the live hand demo.** One Haiku scan of the loans sample, run as the installed tool from outside the repo. The 008 results put it at about $0.006 estimated, from your Claude Code usage, not money. **Recommend yes, now, before you merge,** so the PR shows a real run. I'd install the branch into the scratch tool folder again and paste the terminal output into this report.
3. **Next.** (a) the HTML report (backlog, the natural next step for "easier to use"); (b) SARIF output; (c) back to the eval backlog (the rooms capacity hole). **Recommend (a).**

## How to see it working
```
uv tool install git+https://github.com/bobdigi80/auditor@spec/021-cli-daily-use   # or from main once merged
cd <any repo of yours>
auditor scan --help
auditor scan --open          # LIVE: uses your Claude Code usage (Haiku, capped at $0.50 est.)
git status                   # nothing new: .auditor/ ignores itself
```
For free, from the clone: `uv run pytest tests/test_terminal_output.py tests/tools/test_auditor_folder.py -v`.

### Live hand demo (Q4, approved 2026-12-15)
I installed the branch as a tool into a scratch tool folder, copied `samples/loans/repo` into a fresh `git init` repo outside the clone, and ran `auditor scan` there with no arguments and no API key set. The output went to a file:
```
Scanning loans with claude-haiku-5-5 (effort medium; caps: 40 turns, $0.50 est.)...
  list_files
  read_file loans/db.py
  ...
completed in 10 turns, 0m 18s
tokens: 40,949 in (27,609 cached), 3,897 out   est. cost $0.0050 (estimate; no charge on a subscription; claude-haiku-5-5, effort medium)
findings: 7 kept, 0 dropped
checker feedback: on, nothing to feed back

HIGH    loans/catalogue.py:27     security        SQL injection in search() v...
HIGH    loans/export.py:26        error_handling  Bare except swallows export...
HIGH    loans/lending.py:64       error_handling  renew_all() counts loans th...
HIGH    loans/members.py:41       security        Passwords hashed with unsal...
MEDIUM  loans/export.py:16        resource_leak   File handle not closed if w...
MEDIUM  loans/lending.py:103      dead_code       Over-loan check placed afte...
MEDIUM  tests/test_lending.py:57  test_gap        Late-return fine test has n...
report: <scratchpad>/demo/loans/.auditor/runs/20261215-2128-loans/report.md
```
Exit code 0, and `git status --porcelain` was empty afterwards. The run used $0.0050 estimated, from my Claude Code usage.

**One thing it showed:** with output sent to a file there's no terminal to measure, so `shutil.get_terminal_size()` falls back to 80 columns, and the titles are cut hard. In a real terminal the window's width is used. When output isn't a terminal, not cutting at all may be better. That's a small follow-up, noted for the next spec.

## Python notes
- **`uv tool install`** puts a package's commands on your PATH in an isolated environment of their own. It's `dotnet tool install -g`. `--editable` points it at your working copy instead of a snapshot, like `dotnet run` in a project folder.
- **`io.TextIOWrapper.reconfigure(errors="replace")`** changes a live text stream's error handling, so unencodable characters become `?`. In .NET you'd set `Console.OutputEncoding` to an encoding built with `EncoderReplacementFallback`. Python's `print` raises by default instead of silently substituting, which is why the Windows console needed this.
- **`open(path, "x")`** creates a file only if nothing exists at that path, link or not, or raises `FileExistsError`. It's `FileMode.CreateNew`. It's the standard way to avoid writing through a link made between a check and a write.
- **`os.path.isjunction`** (new in 3.12) spots a Windows directory junction, which `Path.is_symlink()` doesn't. In .NET you'd check `FileAttributes.ReparsePoint` and then the reparse tag.
- **`sorted(items, key=lambda k: (a, b, c))`** sorts by a tuple, compared element by element. It's `OrderBy(a).ThenBy(b).ThenBy(c)` in one go.
- **`zip(xs, ys, strict=True)`** raises if the lengths differ. .NET's `Zip` quietly stops at the shorter one, and there's no strict version.
- **Format specs in f-strings:** `f"{text:<7}"` pads to 7 characters, left-aligned, like `$"{text,-7}"`. The width can itself be a value: `f"{place:<{width}}"`.
- **`Path | None = None` as a Typer option default** is the Python way to say "not given". The function then works out the real default from other arguments (here, the scanned root), which a constant default can't do. It's a nullable parameter with `??=` in C#.
- **`typer.launch(path)`** opens a file in its default app. It's `Process.Start(new ProcessStartInfo(path) { UseShellExecute = true })`.
- **`shutil.get_terminal_size()`** reads the terminal's width, and honours a `COLUMNS` environment variable, which is how the tests fix it. It's `Console.WindowWidth`, which throws when output is redirected, where this falls back to 80.
