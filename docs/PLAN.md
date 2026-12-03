# Auditor: plan

## 1. Why
I'm an engineering manager and .NET developer learning Python for AI development. The best way to learn is to ship something real and measurable, so this project is both a learning vehicle and a portfolio piece (public repo, case study and posts on ianpotts.dev).

It's the open-source version of something I already do: using Claude to find and fix long-standing issues in a codebase. The interesting part isn't "an LLM reads code". It's making that trustworthy: every finding grounded in the code and checked by plain code, and the whole thing measured against a known answer key.

## 2. What it does
- `auditor scan <path>`: an agent explores the repository with read-only tools and returns findings. Each finding has a file, line, category, severity, an evidence quote and a suggested fix. A deterministic checker verifies the quote is at the cited line and drops findings that fail. Output: a Markdown report and JSON, plus tokens used and cost.
- `auditor eval`: runs the agent against sample repos with planted bugs and an answer key, and scores precision, recall, invented findings dropped, cost and time. In CI it replays recorded model responses, so it is free and deterministic.
- Later: a GitHub Action that posts findings as a comment on a pull request.

### Finding categories (first cut, settled in spec 003)
bug · security weakness · error handling · resource leak · dead code · test gap

## 3. Stack
| Area | Choice |
|---|---|
| Language | Python 3.13 |
| Environments and packaging | uv |
| Lint and format | ruff |
| Type checking | pyright (strict) |
| Tests | pytest |
| Data models | pydantic v2 |
| CLI | typer |
| Model access | `anthropic` SDK, Messages API with tool use |
| CI | GitHub Actions |
| Secret scanning | gitleaks pre-commit hook |

Every package beyond these is approved per spec, with its licence.

## 4. Models and cost
- Claude API, paid, with a **monthly spend limit set in the Claude Console** before the first live call.
- Start with the cheapest current Claude model (Haiku) and compare against Sonnet in the evals. Model IDs and prices are confirmed when spec 005 is written, not assumed.
- Every live call needs my approval with a cost estimate (CLAUDE.md). CI never calls the API.

## 5. Specs
| Spec | Title | Done when |
|---|---|---|
| 001 | Project skeleton (pilot) | uv project, ruff, pyright strict, pytest, gitleaks hook and GitHub Actions CI all green on an `auditor --version` command |
| 002 | Repo tools | `list_files`, `read_file`, `grep`, confined to the repo root, with path-traversal tests |
| 003 | Findings schema and checker | pydantic schema plus `verify`, which drops findings whose quote isn't at the cited line; fully unit-tested, no AI |
| 004 | First planted-bug repo and answer key | a small Python sample repo with 8–10 planted bugs and a YAML key |
| 005 | Agent loop | hand-written tool-use loop with turn, token and cost caps; `auditor scan` makes the first live run (with approval) |
| 006 | Eval runner | `auditor eval`: precision, recall, invented findings dropped, cost; recorded responses replayed in CI |
| 007 | C# sample repo | a second planted-bug repo in .NET |
| 008 | Model and prompt comparison | Haiku vs Sonnet, with and without checker feedback; results table in the report |
| 009 | Agent SDK version | the same task on the Claude Agent SDK, compared with the hand-written loop |
| 010 | PR-comment GitHub Action | findings posted as a comment on a test PR in my own repo |
| 011 | Make public and write up | README, repo made public; case study and posts in the portfolio repo (its own PRs there) |

## 6. Safety
- Tools are read-only, confined to the target root, and have no network access. When tests are run by the agent (later), it's in Docker with networking off.
- Only my own repos or the planted-bug samples are audited. Nothing from my employer's code goes anywhere near this repo or its recordings.

## 7. First session
Setup only: the repo, the living docs and spec 001 as the pilot. No code until 001 is approved.

## 8. Later / maybe
- Let the agent run the target's tests in a network-less Docker sandbox to confirm a suspected bug.
- **Harden the tools for untrusted repos (before 010).** A hard link inside a repo can point at a file outside it, and a path can be swapped for a symlink between `resolve` and the read. Neither matters for our own sample repos. Likely fix: run scans of untrusted repos in the network-less Docker sandbox. (From the 002 report, decision 2.)
- Suggested fixes as a patch, verified by the tests passing.
- Prompt caching for the system prompt and tool definitions once runs get longer.
- More languages for sample repos (TypeScript).
- Subtler, domain-specific planted bugs (logic that's only wrong once you've read the surrounding code) for the C# sample in 007. The loans sample's bugs are textbook ones, so it measures the easy end. (From spec 004, Risk 5.)
- A "re-anchor" helper that finds each answer-key anchor and proposes updated line ranges after a sample is edited. (From the spec 004 report.)
