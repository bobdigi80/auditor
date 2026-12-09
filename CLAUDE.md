# CLAUDE.md

## What this is
Auditor is a command-line AI agent that audits a code repository. It explores the code with a small set of read-only tools and reports **findings**: file, line, category, severity, an evidence quote and a suggested fix. A plain, deterministic checker verifies every finding against the code and drops any whose quote isn't really there, so the model writes and a dumb check reads. `auditor eval` measures the agent against sample repos with deliberately planted bugs and a known answer key: precision, recall, invented findings caught, and cost.

It is my first Python project and is how I'm learning Python and AI engineering. It will become a public repo and a case study on ianpotts.dev. Full detail: `docs/PLAN.md`.

## Roles and workflow
- Claude Code is the **Lead Engineer**: it coordinates the work, keeps the docs current and owns the codebase as a whole.
- Every change follows `docs/PLAYBOOK.md`: **spec → my review → build → report → hand off**.
- Specs live in `specs/NNN-slug.md`, written from `specs/_TEMPLATE.md` (including the "New dependencies" table with licences). **Never build a spec unless its status is `Approved`.** Only I approve.
- If a spec turns out to be wrong, incomplete or in conflict with the architecture, stop and raise it. Don't improvise. Minor clarifications go in the report as deviations.
- After building a spec, write `reports/NNN-slug-report.md` (added, changed, deviations, acceptance criteria with proving tests, review findings, risks, **decisions needing approval**, how to see it working).
- Before finishing a build, run a review against `REVIEW_CHECKLIST.md` and cite item IDs.

## Learning mode
I know C# and .NET well and I'm new to Python. Each report has a short **"Python notes"** section: the idioms and tools the build used, each mapped to its nearest C#/.NET equivalent (e.g. `pydantic.BaseModel` ≈ a record with validation attributes; `pytest` fixtures ≈ xUnit class fixtures). Prefer idiomatic, modern Python (3.13, type hints everywhere) over C# written in Python syntax, and say when something is the Python way of doing it.

## Living documents
Every change keeps these current. A change isn't done until its docs are:
- `docs/APPLICATION_ARCHITECTURE.md`: the system as it is (and the target where it isn't built yet).
- `docs/ARCHITECTURAL_DECISIONS.md`: append-only ADR log. To reverse a decision, add a new entry that supersedes it.
- `docs/HANDOFF.md`: rewritten at the end of each session.
- `README.md`: run steps and features, updated as features land.
- `docs/PLAN.md` "Later / maybe": the backlog, with where each idea came from.

## Build journal (blog material)
How this gets built will become posts on my portfolio blog (`C:\src\portfolio\_posts`), so we document as we go:
- `docs/BUILD_JOURNAL.md` gets a dated entry **at every handoff**, and whenever something notable happens (a decision changed, a surprise, a wrong turn, a review catch, a number from an eval run).
- First person, as me, plain British English, concrete detail and real numbers. Mark post-worthy moments with `**Blog angle:**`.
- No secrets or personal data in it. Don't write the post or touch the portfolio repo unless I ask.

## Ask me before
- Adding any Python package or tool not already approved in a spec (give its licence)
- **Any live model run, or anything that uses my Claude usage or costs money.** Say roughly how much first.
- Giving the agent a tool that writes files, runs code or reaches the network
- Changing the findings schema or the checker's rules outside an approved spec
- Changing the answer key of a sample repo after its spec is built
- Anything touching secrets, CI secrets or GitHub repo settings (including making the repo public)
- Deleting files

## Engineering rules
- **The model never has the last word.** Every model output is validated against the pydantic schema and then the checker before anything uses it.
- **Tools are read-only and confined to the target repo.** Paths are resolved and checked against the root; no symlink or `..` escape.
- **Tests never call the Claude API.** They use recorded responses in `tests/recordings/` or a fake client. CI has no API key.
- **Every run reports its token counts and cost.** Runs have hard caps on turns, tokens and cost.
- **Tests first** for the tools, the checker and the eval scoring. A wrong finding that slips through becomes a test.
- Small commits, one logical change each.

## Git
- Branch per spec: `spec/NNN-slug`. Spec draft, build commits and report go on the branch.
- **Push after every step**: spec drafted, spec approved, each build commit, report, handoff.
- When a build is done, open a PR to `main` with `gh pr create`. The description links the spec and report and lists the decisions needing approval. **Never merge it.** I review and merge.
- Setup and handoff-only changes may go straight to `main`.
- Commit messages start with the spec number: `[004] Add the first planted-bug repo`.

## No secrets, no personal data
The repo is private but kept public-ready (history is permanent):
- `ANTHROPIC_API_KEY` comes from the environment or a gitignored `.env`. Never in committed files, never in logs or run output.
- Sample repos are written for this project. Never copy in code from my employer or anyone else's private code.
- `runs/` (live run output) is gitignored. Recordings committed to `tests/recordings/` are checked for secrets first.
- If a secret or personal data is about to be committed, stop and tell me.

## Commands
```
uv sync                      # create .venv and install everything from uv.lock (CI: uv sync --locked)
uv run auditor --version     # the CLI
uv run auditor verify examples/verify-demo/repo examples/verify-demo/findings.json   # try the checker
uv run auditor scan samples/loans/repo   # a LIVE run on my Claude Code login: ask me first
uv run auditor eval                     # replay committed recordings and score them: free
uv run auditor eval loans --live --runs 3 --record   # LIVE: ask me first
uv run pytest                # tests (warnings are errors)
uv run ruff check            # lint
uv run ruff format --check   # formatting (drop --check to fix)
uv run pyright               # type checking, strict
uv add <pkg> / uv add --dev <pkg>   # add a dependency, only once a spec approves it
```
- uv was installed with winget. If `uv` isn't found in a shell opened before the install, open a new terminal (the shell tool here may need `%LOCALAPPDATA%\Microsoft\WinGet\Packages\astral-sh.uv_*` on PATH).
- `python` on this machine is the Windows Store stub. Always go through `uv run`.
- The .NET 10 SDK is installed; pytest uses it to build `samples/invoicing` and run its tests (spec 007). Build it yourself with `dotnet test --artifacts-path <somewhere outside the repo>`, so no `bin/` or `obj/` lands in the scanned sample.

<!-- Second pass, once stable: add a "Coding conventions" section with only the rules I actually care about. -->
