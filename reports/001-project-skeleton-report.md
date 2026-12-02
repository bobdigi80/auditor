# Report: 001 Project skeleton
Date: 2026-12-02

## Summary
The Python toolchain is installed and the project skeleton is in place: an installable `auditor` package with a typer CLI that prints its version, strict type checking, linting, formatting, tests with warnings as errors, a gitleaks pre-commit hook, and GitHub Actions CI. There's no agent code yet; this was also the pilot for the playbook on a Python project.

## Added
- **Toolchain on this machine:** uv 0.13.12 (winget), and CPython 3.13.18 installed and managed by uv.
- `pyproject.toml`: project metadata, the `auditor` console script, dev dependency group, ruff, pyright and pytest config. `uv.lock` and `.python-version` committed.
- `src/auditor/`: `__init__.py` (`__version__`), `__main__.py` (`python -m auditor`), `cli.py` (typer app with an eager `--version` option), `py.typed`.
- `tests/test_cli.py`: version output and exit code; `--help` exits cleanly.
- `.githooks/pre-commit`: copied from JobFit (gitleaks, fails closed).
- `.github/workflows/ci.yml`: one job; `uv sync --locked`, ruff check, ruff format check, pyright, pytest. Read-only permissions; actions pinned to SHAs (`actions/checkout` v7.0.1, `astral-sh/setup-uv` v10.4.1).

## Changed
- `README.md`: prerequisites, getting started, checks.
- `CLAUDE.md`: real commands, plus two gotchas (uv on PATH in older shells; `python` is the Store stub).
- `docs/APPLICATION_ARCHITECTURE.md`: marks the CLI entry point as built and adds a "Build and CI" section.

## Deviations from spec
1. **typer now depends on pydantic, not click.** The spec said typer brings in click, rich, shellingham and typing-extensions. typer 0.29.3 instead pulls in pydantic 2.14.4 (plus annotated-types, pydantic-core, typing-inspection), rich, shellingham, annotated-doc and colorama. pydantic was due to be approved in spec 003 anyway; it's MIT. Flagged as decision 1 below.
2. **Build backend `uv_build`.** `uv init --package` sets `uv_build` as the build backend. It isn't in the spec's table; it's Astral's backend, part of uv (MIT or Apache-2.0), only used when building the package.
3. **Commit author name.** `pyproject.toml` lists the author as "Ian Potts" with the GitHub noreply address, to match how the project will appear in public.

## Acceptance criteria
- [x] `uv --version` works (0.13.12) and `uv run python --version` reports 3.13.18 from a uv-managed install.
- [x] `uv sync` creates `.venv` and installs the project; `uv.lock` committed.
- [x] `uv run auditor --version` and `uv run python -m auditor --version` both print `auditor 0.1.0`.
- [x] `uv run pytest` passes: `test_version_prints_name_and_version`, `test_help_exits_cleanly` (2 passed).
- [x] `uv run ruff check` and `uv run ruff format --check` pass.
- [x] `uv run pyright`: 0 errors, 0 warnings in strict mode.
- [x] A warning fails the run: a temporary `test_warning_fails` raising a `UserWarning` failed with "1 failed, 2 passed"; the file was deleted before committing.
- [x] GitHub Actions CI passes on the PR: run 46976923888, all steps green (install, lint, format, type check, test).
- [x] With the hook enabled, staging a file with a fake AWS key was blocked: gitleaks reported "leaks found: 1" and no commit was made.
- [x] `git status` clean after sync, test and lint: `.venv`, `.pytest_cache`, `.ruff_cache` and `__pycache__` are all ignored.
- [x] README has prerequisites and run steps; CLAUDE.md has the real commands.

## Review findings
Checked against `REVIEW_CHECKLIST.md`:
- **D7 licences** (installed versions): typer MIT, pydantic MIT, pydantic-core MIT, rich MIT, shellingham ISC, annotated-doc MIT, annotated-types MIT, typing-inspection MIT, typing-extensions PSF-2.0, colorama BSD, markdown-it-py MIT, mdurl MIT, Pygments BSD-2-Clause; dev: pyright MIT, nodeenv BSD, pytest MIT, pluggy MIT, iniconfig MIT, packaging Apache-2.0 or BSD-2-Clause, ruff MIT. All permissive.
- **S7:** no secrets; CI has no secrets and read-only permissions. gitleaks found nothing in any commit.
- **P2:** no API calls anywhere (no API client yet).
- Nothing else applies yet. No findings.

## Python notes
How the pieces map to what you know from .NET:
- **uv ≈ the `dotnet` CLI + NuGet.** `uv sync` ≈ `dotnet restore`; `uv add` ≈ `dotnet add package`; `uv.lock` ≈ a NuGet lock file (`packages.lock.json`), but always on. uv also installs Python itself, like `global.json` pinning an SDK, except it downloads it for you (`.python-version` ≈ `global.json`).
- **`pyproject.toml` ≈ the `.csproj` + `Directory.Build.props`.** One file for metadata, dependencies and tool settings.
- **`[project.scripts]` ≈ `<OutputType>Exe</OutputType>` with an entry point.** `auditor = "auditor.cli:app"` makes an `auditor` command that calls the `app` object.
- **`src/` layout:** tests import the *installed* package, the way a test project references a built assembly, so a missing file in the package can't hide behind the folder structure.
- **`__init__.py` ≈ the namespace/assembly boundary.** It makes a folder a package; whatever it defines (`__version__`) is importable as `auditor.__version__`.
- **`__main__.py` ≈ `Program.cs`** for `python -m auditor`.
- **Type hints + strict pyright ≈ C# types + nullable reference types with warnings as errors.** Python ignores hints at runtime; pyright is what enforces them.
- **typer ≈ minimal-API parameter binding.** The function's parameters and their types (`Annotated[bool, typer.Option(...)]`) define the command-line options; `Annotated` is like putting attributes on a parameter.
- **pytest ≈ xUnit**, but tests are plain functions named `test_*` with bare `assert` statements; pytest rewrites `assert` to show the values on failure, so there's no assertion library. `filterwarnings = ["error"]` ≈ `TreatWarningsAsErrors` for runtime warnings.
- **`CliRunner` ≈ `WebApplicationFactory`** for the CLI: runs the app in-process and captures its output.
- **ruff ≈ the analyzers + `dotnet format`** in one fast tool.

## Risks and concerns
- The pre-commit hook has to be enabled per clone (`git config core.hooksPath .githooks`), as in JobFit.
- Windows line endings: git warns about LF → CRLF in the working copy; the repo stores LF, and CI runs on Linux, so this is harmless. A `.gitattributes` can make it explicit later if it ever bites.

## Decisions needing approval
**Answered 2026-12-02: all four recommendations accepted.**
1. **Accept pydantic arriving now via typer** (deviation 1). Options: (a) accept; it's MIT and spec 003 would add it anyway; (b) pin an older typer that used click. **Recommend (a).**
2. **Accept `uv_build` as the build backend** (deviation 2). Options: (a) accept; (b) switch to hatchling, the more common backend. **Recommend (a)**: it's part of uv, so one fewer tool.
3. **Coding conventions (C1).** The playbook suggests a conventions pass after the pilot. Nothing to add yet from my side; is there anything you'd like as a house rule now (e.g. docstrings on every public function, max function length)? **Recommend** leaving C1 empty until a review comment gives a real rule.
4. **Spec format after the pilot.** The template worked as-is; the new "Live API use and cost" section was "None" here and gets its first real use in spec 005. **Recommend** no changes yet.

## How to see it working
```
cd C:\src\auditor
uv sync
uv run auditor --version          # auditor 0.1.0
uv run auditor --help
uv run pytest
uv run ruff check; uv run ruff format --check; uv run pyright
```
Open a new terminal first if `uv` isn't found (winget adds it to PATH for new shells).
