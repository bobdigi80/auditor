# auditor

A command-line AI agent that audits a code repository and reports findings that are checked against the code, with an evaluation harness that measures it against sample repos with deliberately planted bugs.

**Status:** early. Built so far: the project skeleton (001), the read-only repo tools (002), the findings schema and checker (003), and the first planted-bug sample repo with its answer key (004). The agent itself arrives in spec 005. See `docs/PLAN.md` and `specs/`.

## Prerequisites
- [uv](https://docs.astral.sh/uv/) (Windows: `winget install astral-sh.uv`). uv installs and manages Python itself.
- Python 3.13, through uv: `uv python install 3.13`
- Node.js (pyright runs on Node; its Python package fetches it on first use if missing)
- [gitleaks](https://github.com/gitleaks/gitleaks) for the pre-commit hook (Windows: `winget install Gitleaks.Gitleaks`)

## Getting started
```
uv sync                                  # create .venv and install everything from uv.lock
git config core.hooksPath .githooks      # enable the secret-scanning pre-commit hook (once per clone)
uv run auditor --version
```

## Try the checker
The checker keeps a finding only if its evidence quote is really in the code, within 3 lines of the line it cites. The demo has real, misquoted, invented and invalid findings against a tiny deliberately buggy app:
```
uv run auditor verify examples/verify-demo/repo examples/verify-demo/findings.json
uv run auditor verify examples/verify-demo/repo examples/verify-demo/findings.json --json
```
The first prints one line per finding (`KEPT` or `DROPPED` with the reason) and ends with "4 kept, 5 dropped."


## Sample repos
`samples/loans/repo/` is a small lending-library service with 10 deliberately planted bugs and 3 decoys (code that looks wrong but isn't). Its answer key, `samples/loans/answer_key.toml`, sits beside the repo rather than inside it, so the agent's sandboxed tools can't read it. The tests check that the key still points at the right lines, and that the sample's own test suite passes despite the bugs.

## Checks
```
uv run pytest                # tests
uv run ruff check            # lint
uv run ruff format --check   # formatting (drop --check to fix)
uv run pyright               # type checking, strict
```
CI runs all four on every push to `main` and every pull request.

## How this is built
Spec-driven, with a human approval gate: plan → spec → review → build → report → hand off (`docs/PLAYBOOK.md`). Claude Code is the lead engineer; every spec is approved by me before it is built.
