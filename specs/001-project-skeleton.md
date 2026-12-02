# 001: Project skeleton
Status: Built (2026-12-02). Approved 2026-12-02

## Goal
Create a runnable, tested, type-checked Python skeleton with CI and secret scanning: an installable `auditor` package with a CLI that prints its version. This is also the pilot for the spec → build → report loop on a Python project.

## Scope
- Install the toolchain on this machine: uv, then Python 3.13 through uv
- uv project with a `src/` layout and a lockfile
- `auditor` console command (typer) with `--version` and `--help`
- ruff (lint and format), pyright (strict), pytest, all configured in `pyproject.toml`
- First tests, including one that runs the CLI
- gitleaks pre-commit hook (same hook as JobFit)
- GitHub Actions CI running lint, format check, type check and tests on every push and PR
- README with prerequisites and run steps; CLAUDE.md commands filled in

## Out of scope
- Any repo tools, findings, agent or eval code (002 onwards)
- The `anthropic` and `pydantic` packages (approved in the specs that first use them: 003 and 005)
- Coverage thresholds, docs site, publishing to PyPI
- Branch protection rules on GitHub (a repo setting; I'll decide when the repo goes public in 011)

## Design

### Machine setup (one-off)
- Neither uv nor a real Python is installed (`python` is only the Windows Store stub).
- Install uv with `winget install astral-sh.uv` (Astral's official package). Then `uv python install 3.13`, so Python is managed by uv and the Store stub is never used.
- Recorded in README prerequisites.

### Layout
```
pyproject.toml          project metadata, dependencies, tool config (ruff, pyright, pytest)
uv.lock                 committed lockfile
.python-version         3.13
src/auditor/
  __init__.py           __version__ = "0.1.0"
  __main__.py           enables `python -m auditor`
  cli.py                typer app
  py.typed              marks the package as typed
tests/
  test_cli.py
.githooks/pre-commit
.github/workflows/ci.yml
README.md
```
The `src/` layout means tests run against the installed package, not loose files: the Python equivalent of a test project referencing the built assembly rather than its source folder.

### CLI
- `auditor --version` prints `auditor 0.1.0` and exits 0.
- `auditor --help` lists the commands. In 001 there are none yet beyond the version option; `scan` and `eval` arrive in 005 and 006.
- Entry point declared in `pyproject.toml` under `[project.scripts]`, so `uv run auditor` works.
- The version lives in one place (`auditor.__version__`).

### Tool configuration (`pyproject.toml`)
- **ruff:** line length 100; rule sets `E`, `F`, `I` (import order), `B` (bugbear), `UP` (pyupgrade), `SIM`, `RUF`. `ruff format` for formatting.
- **pyright:** `typeCheckingMode = "strict"`, Python 3.13, covers `src` and `tests`.
- **pytest:** `testpaths = ["tests"]`, `-ra` summary, warnings treated as errors (`filterwarnings = ["error"]`), the equivalent of TreatWarningsAsErrors.

### CI (`.github/workflows/ci.yml`)
- Triggers: push to `main`, pull requests.
- One job on `ubuntu-latest`: checkout → `astral-sh/setup-uv` (with caching) → `uv sync --locked` → `ruff check` → `ruff format --check` → `pyright` → `pytest`.
- No secrets in the workflow. No API key exists in CI, ever (ADR-006).
- Third-party actions pinned to a full commit SHA, with the version in a comment.

### Secret scanning
- `.githooks/pre-commit`: copied from JobFit. Runs `gitleaks git --staged --redact`, and fails closed if gitleaks is missing (it's already installed on this machine).
- Enabled per clone with `git config core.hooksPath .githooks`, documented in the README.

## New dependencies needing approval
Versions are the latest at build time, pinned in `uv.lock`. Licences checked against the installed version (D7) and recorded in the report.

| Package | Version | Licence | Why |
|---|---|---|---|
| uv (tool, via winget) | latest | MIT or Apache-2.0 | Python install, environments, dependencies, lockfile (ADR-001) |
| Python 3.13 (via uv) | 3.13.x | PSF | The runtime (ADR-001) |
| typer | latest | MIT | The CLI framework |
| ruff (dev) | latest | MIT | Lint and format (ADR-001) |
| pyright (dev, PyPI wrapper) | latest | MIT | Strict type checking (ADR-001); the wrapper runs the Node-based checker, and Node 26 is installed |
| pytest (dev) | latest | MIT | Tests (ADR-001) |
| `astral-sh/setup-uv` (GitHub Action) | latest, SHA-pinned | MIT | Installs uv in CI |
| `actions/checkout` (GitHub Action) | latest, SHA-pinned | MIT | Checks out the repo in CI |

typer brings in its own dependencies (click, rich, shellingham, typing-extensions); their licences are listed in the report.

## Live API use and cost
None.

## Acceptance criteria
- [ ] `uv --version` works and `uv run python --version` reports 3.13.x from a uv-managed install.
- [ ] `uv sync` creates `.venv` and installs the project; `uv.lock` is committed.
- [ ] `uv run auditor --version` prints `auditor 0.1.0`; `uv run python -m auditor --version` does the same.
- [ ] `uv run pytest` passes, including a test that invokes the CLI (typer's `CliRunner`) and checks the version output and exit code.
- [ ] `uv run ruff check` and `uv run ruff format --check` pass with no findings.
- [ ] `uv run pyright` reports 0 errors in strict mode.
- [ ] A pytest warning fails the test run (proved by a temporary test, removed before commit, noted in the report).
- [ ] GitHub Actions CI runs on the PR and passes; actions are pinned to commit SHAs.
- [ ] With the hook enabled, committing a file containing a fake AWS key is blocked by gitleaks.
- [ ] `git status` is clean after sync, test and lint (no `.venv`, caches or `__pycache__` leaking in).
- [ ] README has prerequisites and run steps; CLAUDE.md has the real commands.

## Test plan
- **Unit:** `tests/test_cli.py`: `--version` output and exit code; `--help` exits 0.
- **CI:** the workflow itself is the integration test; the PR shows it green.
- **Manual:** gitleaks blocks a fake secret; the warnings-as-errors check; `git status` stays clean.
- No fixtures needed.

## Risks and open questions
1. ~~Q1 Installing uv~~ **Resolved: (a) winget.** Options: (a) `winget install astral-sh.uv`; (b) Astral's PowerShell install script; (c) `pip install uv` (needs a Python first). **Recommend (a)**: same route as gitleaks, easy to update, no script piped to a shell.
2. ~~Q2 Type checker~~ **Resolved: (a) pyright, strict.** Options: (a) pyright, strict; (b) mypy, strict; (c) basedpyright (a stricter community fork). **Recommend (a)**: it's what VS Code's Pylance uses, so editor and CI agree.
3. ~~Q3 CLI framework~~ **Resolved: (a) typer.** Options: (a) typer, built on type hints; (b) click; (c) the standard library's argparse. **Recommend (a)**: typer reads like ASP.NET minimal-API parameter binding (types in the signature drive parsing) and is common in modern Python tools. argparse would avoid a dependency but teaches less of the ecosystem.
4. ~~Q4 Python version~~ **Resolved: 3.13.** 3.13 is the current stable line with mature library support. 3.14 may be newer but less battle-tested with typer and pydantic. **Recommend 3.13**, revisit in a later spec.
5. Risk: pyright's PyPI wrapper downloads its Node package on first run; CI uses the same wrapper, so the first CI run is slightly slower. Acceptable.
