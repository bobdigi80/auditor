# 021: A command line for daily use
Status: Built (2026-12-15); deviations 1–4 accepted (see the report). Approved (2026-12-15). Q1–Q4: recommendations accepted (output in `<repo>/.auditor/runs/`; install from GitHub `main`; the API-key refusal unchanged; a live hand demo, asked for on the day).

## Goal
Make `auditor scan` something I can run on my own repos from any folder, with results I can read in the terminal and find again later, without cloning into a special place or remembering where `runs/` went. I'm the audience for this spec; other people trying it out come later.

## Why it's awkward today
Running it the way I'd actually use it turned up five problems:

1. **It only runs from inside the auditor repo.** There's no installed command: it's `cd C:\src\auditor`, then `uv run auditor scan <path>`.
2. **Output goes wherever I'm standing.** `--out` defaults to `runs/` under the current folder. From the auditor repo, that's fine. Once `auditor` is installed and I run `auditor scan .` inside my own repo, `runs/` lands **inside the scanned repo**, and two things go wrong:
   - `git status` fills up with run folders;
   - **the next scan can read the last one.** `list_files`, `grep` and `read_file` would show the agent the previous `report.md`, `result.json` and `messages.jsonl`. The model would be reading its own earlier findings, so the scan stops being independent.
3. **The terminal summary doesn't show the findings.** It prints status, tokens, cost and "3 kept, 1 dropped", then a path. To see *what* was found, I have to open `report.md`.
4. **The path is always required,** even though "this folder" is the usual case.
5. **The start line doesn't say what the run may spend.** "Scanning loans with claude-haiku-5-5..." doesn't mention the caps, which is the thing I most want to see before a live run starts.

## Scope
- **Install as a tool.** `auditor` works as an installed command (`uv tool install`), from any folder, with nothing depending on the current folder being the auditor repo. The package already has its `auditor` entry point; this spec proves it works installed and documents it.
- **Output beside the scanned code, hidden from the agent (Q1).** The default for `scan --out` becomes `<scanned repo>/.auditor/runs/`:
  - on first use, Auditor creates `.auditor/` with a `.gitignore` holding `*`, so git ignores the whole folder without me editing the repo's own `.gitignore` (the trick `.pytest_cache` and `.ruff_cache` use);
  - `.auditor` joins `IGNORED_DIRS`, so the agent's tools never list, search or read it, and the checker can't match evidence in it;
  - `--out <folder>` still overrides it. The Action already passes `--out`, so it's unchanged.
  - `eval` keeps `runs/` as its default. It's a development command run from the auditor repo, and it already writes outside the samples.
- **The findings in the terminal.** After the existing summary lines, `scan` prints one line per kept finding, highest severity first, then by file and line:
  ```
  HIGH    lending.py:42      security        search() builds SQL from user input
  MEDIUM  members.py:12      bug             Every Member shares one holds list
  ```
  then "N dropped by the checker (see the report)" when any were dropped, then the report's path. Not with `--json`, whose output is unchanged.
- **Model text is printed safely.** A finding's title is model text, and the model reads code I'm auditing, so a title can't be trusted (ADR-019's reasoning). Before printing, control characters (including the escape character that starts terminal colour and cursor codes) are replaced, and a long title is cut to fit one line. Printing never crashes on a console that isn't UTF-8 (the cp1252 gotcha in the handoff). `verify` prints titles too, and gets the same treatment.
- **`--open`.** `scan --open` opens `report.md` in the default app when the run finishes (with `typer.launch`, already in Typer).
- **The path defaults to the current folder.** `auditor scan` with no path scans `.`.
- **A start line with the caps.** For example: `Scanning loans with claude-haiku-5-5 (effort medium; caps: 40 turns, $0.50 est.)...`
- **README:** a short "Use it on your own code" section near the top: install, scan, where the results go, and how to update. The contributor setup (gitleaks, .NET, Node) moves under its own heading, so it's clear a user needs none of it.

## Out of scope
- **The API-key refusal stays as it is (Q3).** It protects me from billing a key by mistake. Making it friendlier for other users is for when other users are the audience.
- **A config file** for per-repo defaults (model, caps). Backlog, if I find myself typing the same options.
- **Commands to list or re-show past runs** (`auditor runs`, `auditor show`). Backlog; the folder is predictable enough for now.
- **An HTML report, and SARIF output.** Next specs, if this one goes well.
- **Publishing to PyPI.** The install comes from the GitHub repo.
- **Any change to the prompts, the tools' output for the samples, the findings schema or the checker's rules.** `.auditor` doesn't occur in any sample, so adding it to `IGNORED_DIRS` changes no tool output and no recording goes stale.

## Design
- **`cli.py`**
  - `scan`'s `path` argument gets a default of `Path(".")`.
  - `scan`'s `out` becomes `Path | None = None`. `None` means `root.path / ".auditor" / "runs"`. A shared `OutOption` can no longer serve both commands, so `eval` keeps its own `Path("runs")` default.
  - `--open` (`bool`, default off) calls `typer.launch(str(report))` after the files are written. Tests monkeypatch it.
  - The start line is built by a small function in `reporting.py` from `ScanSettings`, so it's testable on its own.
- **`reporting.py`**
  - `ensure_output_folder(root: Path) -> Path` creates `.auditor/` and its `.gitignore` if missing, and returns `.auditor/runs`. It never overwrites an existing `.gitignore` there.
  - `finding_lines(result: ScanResult, width: int) -> list[str]` returns the per-finding lines, sorted by severity (high, medium, low), then file, then line. `width` comes from `shutil.get_terminal_size()` in the CLI and is fixed in tests.
  - `safe_text(text: str) -> str` replaces C0 and C1 control characters (and DEL) with `?` and collapses newlines to spaces. Used for every piece of model text the terminal prints.
- **Console encoding.** The CLI prints through a helper that, when stdout's encoding can't represent a character, writes a replacement instead of raising. `sys.stdout.reconfigure(errors="replace")` once at start-up is the likely shape; the build picks the simplest one that the test proves.
- **`tools/sandbox.py`**: `".auditor"` joins `IGNORED_DIRS`.
- **Install.** `uv tool install git+https://github.com/bobdigi80/auditor` installs `main` (Q2); `uv tool upgrade auditor` updates it. The README also gives `uv tool install --editable C:\src\auditor` for trying a branch, with the warning that it tracks whatever is checked out.
- **ADR-023:** scan output lives in a self-ignoring `.auditor/` folder in the scanned repo, hidden from the agent's tools.

## New dependencies needing approval
None. `typer.launch` and `shutil.get_terminal_size` are already available.

| Package | Version | Licence | Why |
|---|---|---|---|

## Live API use and cost
None in the build or the tests, which use the fake query as before.

**Optional hand demo (Q4):** one live Haiku scan of `samples/loans/repo`, run as an installed tool from outside the auditor repo, to see the whole flow for real. The 008 results show about $0.006 estimated per loans run on Haiku (with feedback), from my Claude Code usage, not money. I'd ask on the day before running it.

## Acceptance criteria
- [ ] Run from a folder that isn't the auditor repo (`tmp_path` as the working folder), `scan <repo>` with the fake query completes and writes its run folder under `<repo>/.auditor/runs/`.
- [ ] The first scan creates `<repo>/.auditor/.gitignore` containing `*`; a later scan leaves an existing one alone.
- [ ] In a real git repo (`git init` in `tmp_path`), after a scan `git status --porcelain` shows nothing new.
- [ ] `list_files`, `grep` and `read_file` never show or open anything under `.auditor/`, at the root or at any depth, in any letter case.
- [ ] `--out <folder>` writes there and creates no `.auditor/` folder in the repo.
- [ ] `scan` with no path scans the current folder.
- [ ] The terminal output lists each kept finding (severity, `file:line`, category, title), highest severity first, then by file and line; says how many were dropped when any were; and ends with the report's path.
- [ ] With `--json`, stdout is exactly the `ScanResult` JSON, as today.
- [ ] A title containing an escape character, other control characters or a newline prints as one line with none of them; a long title is cut to the given width.
- [ ] A title containing a character cp1252 can't encode (e.g. U+2060 WORD JOINER) prints without an exception when stdout is cp1252.
- [ ] `verify` prints titles through the same `safe_text`.
- [ ] `--open` launches the report once, after it's written; without it, nothing is launched.
- [ ] The start line names the model, effort, turn cap and budget cap.
- [ ] `eval`'s default output is still `runs/`, and the Action's commands are unchanged (the existing workflow text tests pass untouched).
- [ ] The committed recordings replay with unchanged scores (`tests/test_committed_recordings.py`, no snapshot update).
- [ ] The README has a "Use it on your own code" section with the install, scan, results-folder and upgrade steps, and the contributor-only prerequisites are under their own heading.
- [ ] `uv run pytest`, `ruff check`, `ruff format --check` and `pyright` pass.

## Test plan
- **Unit, `reporting.py`:** `safe_text` (escape, C1 controls, DEL, newlines, ordinary Unicode kept); `finding_lines` (sort order, width cut, empty result); `ensure_output_folder` (creates, doesn't overwrite); the start line.
- **Unit, tools:** `.auditor` at the root and nested, in mixed case, for each tool, next to the existing ignored-directory tests.
- **CLI, with `CliRunner` and `FakeQuery`:** the default output folder, `--out`, the default path (with `monkeypatch.chdir`), the terminal lines, `--json` unchanged, `--open` (monkeypatched `typer.launch`), the cp1252 console (stdout wrapped in a cp1252 `TextIOWrapper`).
- **Git:** one test that runs `git init`, scans with the fake query, and checks `git status --porcelain` is empty. It skips if git isn't installed, though it is in CI.
- **Install, by hand (not in CI):** `uv tool install --editable .` on the branch, then `auditor --version` and `auditor scan --help` from another folder. Recorded in the report. A test that builds the wheel and checks its entry point would need network access for the build backend, so it isn't worth adding.
- **Regression:** the committed recordings and the workflow text tests pass without changes.

## Risks and open questions
- **Q1. Where scan output goes by default.**
  - (a) `<repo>/.auditor/runs/`, self-ignored and hidden from the tools. Results sit beside the code, and git and the agent never see them.
  - (b) A per-user folder (`%LOCALAPPDATA%\auditor\runs\<repo>` on Windows). It never touches the scanned repo, but results are harder to find, and doing it properly across systems wants `platformdirs` (MIT), a new dependency.
  - (c) Keep `./runs`, and only warn when it's inside the scanned repo. Smallest change, but problem 2 remains.

  **Recommend (a).** It's what `.pytest_cache` does. One consequence: a scan from the auditor repo of `samples/loans/repo` now writes into `samples/loans/repo/.auditor/`. It's gitignored and hidden from the tools, so the evals and recordings are unaffected, but it's a folder inside a sample. Pass `--out runs` to keep the old behaviour there.
- **Q2. How I install it.**
  - (a) From GitHub `main`: `uv tool install git+https://github.com/bobdigi80/auditor`. What I use is what's merged; `uv tool upgrade auditor` picks up new merges.
  - (b) Editable from my working copy: changes are live at once, including half-built work on whatever branch is checked out.

  **Recommend (a)** for daily use, with (b) documented for trying a branch.
- **Q3. Leave the API-key refusal as it is?** **Recommend yes:** it's there to protect me, and I'm the audience.
- **Q4. A live hand demo after the build?** One Haiku scan of the loans sample from outside the repo, under $0.01 estimated from my usage. **Recommend yes,** asked for on the day. It's the only way to see the installed tool run end to end.
- **Risk: a scanned repo that already has `.auditor/` for something else.** Auditor would add its own `runs/` there and leave any existing `.gitignore` alone, so its runs might show up in git. It's unlikely, and `--out` is the way out. The build notes it in the README rather than guarding against it.
- **Risk: Typer's console handling on Windows.** Typer may already wrap stdout (via Click), which could change how the encoding fix works. The cp1252 test pins the behaviour either way.
