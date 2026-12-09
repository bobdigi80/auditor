# 011: Make public — report
Spec: `specs/011-make-public.md` (approved 2026-12-09; Q1–Q5 recommendations accepted). Branch: `spec/011-make-public`.

## Summary
- **The repo is public-ready:**
  - an MIT licence, carried into the built packages;
  - a README rewritten as a front page;
  - every CLI default taken from `ScanSettings`;
  - a test that fails CI if personal data or run output is ever committed;
  - a clean full-history audit.
- **Not done yet: the visibility flip and the GitHub settings.** As agreed (Q4), they wait for your "go" in the conversation after you merge this PR. I'll then run the five steps, read each one back, and add the results to this report on `main`.
- **Checks:** 524 tests pass. The 5 skipped are the symlink tests, which this machine can't run without the symlink privilege; CI runs them. ruff, ruff format and pyright strict are clean.

## Added
- `LICENSE` (MIT, `Copyright (c) 2026 Ian Potts`).
- `tests/test_public_ready.py` (22 tests, counting parametrised cases):
  - the matchers, tested on planted strings that are built at run time, so the file passes its own scan;
  - the licence;
  - no stray email address, home-directory path, `runs/` or `.env` file, or file over 1 MiB in any tracked file.
- `tests/test_cli_defaults.py` (5 tests):
  - `scan` and `eval` with no options run with exactly `ScanSettings()`;
  - `DEFAULT_MODEL == MODELS[DEFAULT_MODEL_ALIAS]`;
  - `--model` still defaults to `"haiku"` on both commands.
- `options.DEFAULT_MODEL_ALIAS = "haiku"`, and `cli.DEFAULTS = ScanSettings()` (replacing 013's `FEEDBACK_DEFAULT`).
- ADR-016.

## Changed
- `pyproject.toml`: `license = "MIT"`, `license-files = ["LICENSE"]`, and `[project.urls]` (Repository, Homepage). `uv.lock` is unchanged.
- `cli.py`: `--model`, `--effort`, `--max-turns`, `--max-budget` and checker feedback take their defaults from `DEFAULT_MODEL_ALIAS` and `DEFAULTS`. The defaults shown in `--help` are unchanged (haiku, medium, 40, 0.5, feedback on).
- `README.md`, rewritten in the spec's order:
  1. a one-paragraph pitch;
  2. "How it works", with a text diagram;
  3. "Results so far", copied from `docs/results/008-comparison.md` (the feedback rows), with links to the full table and the 008 report;
  4. prerequisites, now with an API key for scans;
  5. the run steps, all kept;
  6. a separate "Authentication" section, which now also says live evals refuse a stray key;
  7. `auditor compare`, which the README never mentioned before;
  8. the samples, as a list;
  9. "How this is built", linking the playbook, specs, reports, ADRs, architecture, journal and plan;
  10. the licence, with "not taking contributions, issues welcome".

  A script confirmed every relative link and in-page anchor resolves.
- Docs: architecture (Configuration, Build and CI), PLAN (the 011 row; the CLI-defaults backlog item marked done), journal and handoff.

## Deviations from spec
1. **The deliberate break for the CLI defaults goes the other way.**
   - The spec said: change `ScanSettings.max_turns`, and expect the CLI test to fail. But once the CLI reads from `ScanSettings`, a change there carries through, and every test passes. I checked: changing it to 41 passed all 5 tests. That's the point of the change.
   - The break that proves the guard is the opposite one: a literal back in the CLI. With `max_turns: MaxTurnsOption = 39` in `scan`, `test_scan_with_no_options_runs_with_the_default_settings` fails.
2. **The help-default test inspects the function signature,** not the click command. This typer version doesn't build its commands on the installed click's `Group`. typer reads each option's default from the signature, so the signature is the source anyway.
3. **The public-readiness test builds its planted values at run time** (`USER = "js" + "mith"`). It also leaves `|` out of a user name, because the test's own regex source (`/Users/|/home/`) matched itself on the first run. Both are needed for the test to pass its own scan. The spec didn't foresee this.

## Acceptance criteria
| Criterion | Proved by |
|---|---|
| MIT `LICENSE` with Q1's holder; `pyproject.toml` has `license`, `license-files` and `[project.urls]`; `uv build` includes `LICENSE` | `test_the_licence_is_mit`. `uv build --out-dir <scratch>`: the sdist has `auditor-0.1.0/LICENSE`; the wheel has `dist-info/licenses/LICENSE`, and its METADATA says `License-Expression: MIT`, `License-File: LICENSE` and both `Project-URL`s |
| The README follows the front-page order, keeps every run step, says to use an API key, and its results match `docs/results/008-comparison.md` | Checked by hand against the comparison file's "+ feedback" rows (6 numbers per model); a link and anchor check found nothing missing. **Please check the table in review** (spec, risk 2) |
| The CLI takes all five defaults from `options.py` / `ScanSettings`; `--help` defaults unchanged; deliberate break | `test_scan_with_no_options_runs_with_the_default_settings`, `test_eval_with_no_options_runs_with_the_default_settings`, `test_help_still_shows_the_model_alias[scan/eval]`; `auditor scan --help` shows haiku, medium, 40, 0.5; break in deviation 1 |
| `test_public_ready.py` passes, and fails on a planted email address, home path and `runs/` file | 22 pass on the real tree. Deliberate breaks: a staged `docs/zz-break.md` holding a gmail address failed `test_no_tracked_file_holds_an_email_address`; one holding a Windows home path with a real-looking user name failed `test_no_tracked_file_holds_a_home_directory_path`; a force-added `runs/zz-break.txt` failed `test_no_run_output_or_env_file_is_tracked`. All three were removed afterwards |
| Full-history audit re-run on the final commit and recorded | "Full-history audit" below |
| After "go": public, and steps 2–5 applied and read back | **Pending your go-ahead** (Q4). The results get added here on `main` |
| pytest, ruff and pyright pass; CI green on the PR | 524 passed, 5 skipped; ruff, format and pyright clean; CI on the PR |
| ADR-016, architecture, PLAN, journal and handoff updated | this branch |

## Full-history audit (run on `d97d8a5`, 2026-12-09)
| Check | Command | Result |
|---|---|---|
| Secrets | `gitleaks git --redact .` (8.30.1) | 110 commits scanned, no leaks |
| Email addresses, every branch and commit | `git log --all -p` and an email regex | only `ada@example.com`, `ADA@example.com`, `accounts@harbour.example`, `a@harbour.example`, `accounts@proof.example` (sample data) and `5314851+bobdigi80@users.noreply.github.com` |
| Home-directory paths, every branch and commit | `git log --all -p` and the home-path regex | only placeholders: `C:\Users\x`, `C:\Users\someone`, `c:/users/someone`, `C:\\Users\\...`, and `<name>` in spec 011 |
| Ignored paths ever committed | `git log --all --name-only` for `runs/`, `.env*`, `.venv/`, `__pycache__` | none |
| Commit identities | `git log --all --format='%an <%ae> \| %cn <%ce>'` | 110 × `Ian <5314851+bobdigi80@users.noreply.github.com>`; 10 merges by `bobdigi80` (noreply) committed by GitHub's own generic noreply identity |
| Actions and repo secrets | `gh secret list` | none |

The local paths left in the docs (Q2) are the project's own folders (`C:\src\auditor`, `C:\src\portfolio\_posts`) and `%LOCALAPPDATA%` in tool hints. They name no user.

## Review findings (REVIEW_CHECKLIST.md)
- **S7:** a full-history audit (above), and now a lasting test for what gitleaks doesn't look for. **Its first real catch was this report.** I had quoted GitHub's generic committer address and written a `<...>`-style home-path example. Both were reworded rather than allow-listed, so the test stays strict. No secrets, recordings or run output were added.
- **D2 / D6:** every CLI default now has one source (`ScanSettings`), and the CLI passes it in rather than repeating it.
- **D7:** no new dependencies. The licence matches the main dependency, `claude-agent-sdk`, which is also MIT.
- **P2:** no test calls a model. The CLI-default tests use the fake query, and an eval spy that stops before any run.
- **P6:** the samples and recordings are all written for this project, and the full history agrees: there are no addresses or paths from anywhere else.
- **Process:** the HANDOFF gotcha about bash heredocs mangling Python escapes bit me again, in an inline `python -c` edit. It failed safely (a syntax error, nothing written), and I made the change with the Edit tool instead.

## Risks
- **The README's results are a snapshot.** A later spec that changes the numbers needs to update the table. It names its source and month, so a stale table reads as dated, not wrong.
- **Making the repo public is permanent** for anything already in history. The audit covers all 110 commits. Anything committed before the flip, including this PR's merge, is checked by `test_public_ready.py` in CI.
- **Some samples contain deliberately insecure code** (SQL built by interpolation, predictable tokens). Once public, people or tools may report them. The README and each answer key say they're planted, and code scanning stays off (spec, out of scope).

## Decisions needing approval
**Answered 2026-12-09: all recommendations accepted.**
1. Deviations 1–3 are accepted.
2. The README results table stays as is (the feedback rows).
3. Going public: accepted. The flip runs after the PR is merged and Ian confirms "go".
4. Spec 014 (the write-up) is next.

1. **Deviations 1–3.** **Recommend accepting them all.** Each one makes a check test what the spec intended.
2. **The README "Results so far" table.** Please read it in the PR diff against `docs/results/008-comparison.md`. Options:
   - (a) keep it as is: the feedback rows only, since feedback is now the default;
   - (b) show all four configurations.

   **Recommend (a).** The README stays short, and the full table is one link away.
3. **Go public.** After merging, reply **"go"** and I'll run the steps in the spec, reading each back with `gh api`:
   1. visibility public;
   2. secret scanning and push protection;
   3. Dependabot alerts;
   4. `main` protected against force-push and deletion;
   5. wiki and projects off, plus the description, topics and homepage.

   I'll record the results here and in the handoff. If any step fails, I stop and report.
4. **Next: spec 014 (the write-up), after the flip.** It needs your go-ahead to work in `C:\src\portfolio`, which this spec doesn't cover. **Recommend drafting it next.**

## How to see it working
```
uv run pytest tests/test_public_ready.py tests/test_cli_defaults.py -v
uv run auditor scan --help        # defaults unchanged: haiku, medium, 40, 0.5, checker feedback on
uv build --out-dir <somewhere>    # LICENSE in the sdist and the wheel
```

## Python notes
- **PEP 639 licence metadata** (`license = "MIT"` as an SPDX expression, plus `license-files`) is the modern replacement for the old `license = { text = "..." }` table and trove classifiers. It's like `<PackageLicenseExpression>MIT</PackageLicenseExpression>` in a `.csproj`, and it ends up in the wheel's `METADATA` as `License-Expression`.
- **`subprocess.run([...], capture_output=True, check=True)`** runs a program with an argument list (no shell, so no quoting or injection issues) and raises if it fails. It's the `Process.Start` plus `WaitForExit` plus exit-code check you'd write by hand in .NET. `shutil.which("git")` is the portable "is it on PATH?" check.
- **`git ls-files -z`** separates names with NUL bytes, so paths with spaces or newlines split safely with `.split("\0")`. It's the usual way to feed file lists between programs.
- **The walrus operator in a comprehension,** `{p: hits for p, t in items if (hits := emails(t))}`, computes a value once, tests it and keeps it. C# would use a `let` clause in a LINQ query: `from x in items let hits = Emails(x.Text) where hits.Any() select ...`.
- **`pytest.skip(...)` inside a helper** skips whichever test called it. It works by raising a special exception, which is why it can be called from any depth. xUnit has no direct equivalent; the nearest is `Skip.If` from a helper package, or a dynamic `[SkippableFact]`.

## Going public (2026-12-09, after the merge and Ian's "go")
Before the flip: `main` at `e656247` (the merge of this PR). gitleaks scanned 112 commits and found no leaks, and `test_public_ready.py` passed. Each step was read back with `gh api`:

| Step | Command | Read back |
|---|---|---|
| 1. Visibility | `gh repo edit --visibility public --accept-visibility-change-consequences` | `visibility: public`, `private: false`. Anonymous `GET` of the repo page and of `LICENSE` both return 200 |
| 2. Secret scanning | `PATCH repos/...` `security_and_analysis` | `secret_scanning: enabled`, `secret_scanning_push_protection: enabled` |
| 3. Dependabot alerts | `PUT repos/.../vulnerability-alerts` | `GET` returns 204 (on). Dependabot security-update PRs stay off. GitHub's first dependency-graph runs (uv at `/`, pip in `samples/loans/repo`) succeeded |
| 4. Branch protection on `main` | `PUT repos/.../branches/main/protection` | `allow_force_pushes: false`, `allow_deletions: false`, `enforce_admins: true`, no required status checks, no required reviews. Direct pushes still work: this record was pushed straight to `main` |
| 5. Repo page | `gh repo edit` | description from `pyproject.toml`; homepage `https://ianpotts.dev`; topics `ai-agents`, `claude`, `code-review`, `llm-evaluation`, `python`; wiki and projects off |

CI on `e656247` passed. Nothing failed, and nothing was retried.

**Note on step 4:** `enforce_admins: true` means the force-push and deletion rules apply to the repo owner too. That's intended (history is permanent once public). If a force-push is ever genuinely needed, the protection has to be lifted first, which is a deliberate act.
