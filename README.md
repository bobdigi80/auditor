# auditor

A command-line AI agent that audits a code repository and reports findings that are checked against the code, with an evaluation harness that measures it against sample repos with deliberately planted bugs.

**Status:** setup. Nothing is built yet; see `docs/PLAN.md` and `specs/`.

## How this is built
Spec-driven, with a human approval gate: plan → spec → review → build → report → hand off (`docs/PLAYBOOK.md`). Claude Code is the lead engineer; every spec is approved by me before it is built.

Prerequisites and run steps arrive with spec 001.
