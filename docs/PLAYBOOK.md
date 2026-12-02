# Building with Claude: Playbook

A step-by-step way to take a piece of work from rough thinking to a working codebase with Claude, while keeping a paper trail that lets a human (or a fresh Claude session) understand and pick up the work at any point.

It works for any project shape:
- **Single application**: one repo, built in phases (e.g. an API + front end).
- **Multi-module**: several independent repos that share a purpose (integrations, plugins, connectors, microservices), each built to the same pattern.
- **Existing codebase**: adding a significant new area to something that already exists.

Budget a full, focused session for the initial setup. After that you have a repeatable loop: **plan → spec → review → build → report → hand off**.

---

## The core idea: think first, build second, human in between

Separate the *thinking* from the *doing*, with a human approval gate between them.

- **Lead Engineer**: Claude Code coordinates the work, keeps the docs current, and is responsible for the codebase as a whole.
- **Spec-writer**: reads and analyses (requirements, docs, existing code, git history) and produces a specification. Use a strong reasoning model for this.
- **Builder**: implements against an approved spec. Use a strong coding model for this.

These can be different models (e.g. one model for analysis and specs, another for implementation) or the same model in separate sessions. The model choice matters less than the separation. **No implementation starts until a human has reviewed and approved the spec.** That gate is where you stay in control of what gets built.

---

## Part 1: Set up the workspace

Create this structure at the root of the project (or, for multi-module work, in a parent folder that contains all the module repos):

```
CLAUDE.md                     # The brief: how Claude works on this project (Part 2)
docs/
  APPLICATION_ARCHITECTURE.md # What the system is and how it's built (living)
  ARCHITECTURAL_DECISIONS.md  # Timestamped decision log (append-only)
  HANDOFF.md                  # Where work stopped and what's next (rewritten each handoff)
  PLAN.md                     # The product/build plan (if you have one)
specs/                        # Specs from the spec-writer, one per block of work
reports/                      # Post-build reports, one per spec
reference/                    # Raw source material: vendor docs, API refs, sample data, notes
REVIEW_CHECKLIST.md           # What reviews check for (Part 8)
```

Folder names are a suggestion. What matters is that each kind of document has one obvious home.

**Gather raw material early.** Put whatever already exists into `reference/`: vendor docs, API references, example payloads, screenshots, your own notes. This gives Claude something to work from instead of guessing.

**Multi-module only:** before documenting anything, ask Claude for a first-pass *feature matrix*, listing every capability a module of this kind should offer. Save it as `analysis/ANALYSIS_TEMPLATE.md`. Every module's analysis reuses this shape, so get the categories right once.

---

## Part 2: Write CLAUDE.md

Ask Claude to draft it, then edit. It doesn't need to be exhaustive; a capable model fills in sensible detail. It should cover:

1. **What this is**: what the project does and who it's for, at a level someone joining cold would understand.
2. **Roles**: Claude Code is acting as Lead Engineer.
3. **Living documents**: every change must keep `APPLICATION_ARCHITECTURE.md`, `ARCHITECTURAL_DECISIONS.md` and `HANDOFF.md` up to date. A change isn't done until its docs are.
4. **The workflow**: spec-writer → `specs/` → human review → builder → `reports/`. The builder never starts on an unapproved spec. If the builder finds the spec is wrong or incomplete, it stops and raises it rather than improvising.
5. **Reports**: after each spec is built, write a report covering what was added, what changed, deviations from the spec, open risks, and **decisions that need human approval**.
6. **Approval rules**: what Claude must ask about before doing, e.g. adding dependencies, changing the data model, deleting files, changing public APIs, anything touching secrets or deployment.
7. **Commands**: how to build, test, lint and run the project.

Once that's stable, do a **second pass** adding a coding conventions section: the house style for this codebase (naming, structure, testing patterns, error handling). Keep it to rules you actually care about.

---

## Part 3: Generate the foundational documents

Point the spec-writer at everything available (the plan, `reference/`, any existing code and git history) and have it produce:

- **APPLICATION_ARCHITECTURE.md**: what the system is, how it's structured, its components and their responsibilities, data model, external dependencies, and the endpoints/features each part exposes. For a new project this describes the *target*; it gets corrected as reality arrives.
- **ARCHITECTURAL_DECISIONS.md**: a chronological, timestamped log. Each entry gives the decision, the context, the options considered, and why this one was chosen. Seed it with the decisions already made (stack, hosting, database…). Append only; if a decision is reversed, add a new entry that supersedes the old one.
- **HANDOFF.md**: create it empty. It gets filled at the end of each working session (Part 7).

**Review these yourself before any building starts.** They're the shared understanding everything else depends on.

---

## Part 4: Break the work into specs and pilot the first one

Split the plan into blocks of work small enough to build and review in one sitting: a phase, a feature, or a module. One spec per block, numbered in order (`specs/001-scaffold.md`, `specs/002-profile-crud.md`, …).

A good spec contains:
- **Goal**: what this block delivers, in a sentence or two
- **Scope / out of scope**
- **Design**: components, data model changes, API contracts, UI behaviour
- **Acceptance criteria**: how you'll know it's done, written so they can be tested
- **Test plan**: what gets unit/integration/E2E tests, and which fixtures to use
- **Risks and open questions**: anything that needs a human decision before building

**Pilot the process on the first block.** Have the spec written, review it properly, build it, read the report. Adjust the spec format, CLAUDE.md or the checklist based on what you learn, *then* roll the same loop out to the rest of the work.

**Multi-module variant:** the pilot is a full analysis of one module using `ANALYSIS_TEMPLATE.md`. Review it, and only then repeat it for the other modules.

---

## Part 5: Turn repeated work into skills

Once a step has been done well two or three times by hand, capture it as a Claude skill so it's consistent from then on. Good candidates:

- **Write a spec** from a plan section, in your house format
- **Write a build report** in your house format
- **Write a handoff**
- **Review against the checklist** (convention, design and security passes)
- **Multi-module:** a *compatibility analysis* skill (given the docs for a new module, map it against the feature matrix, citing the source docs, which is what you hand to sales/product when asked "does it support X?"), and a *new module* skill set (digest docs → write spec → build → report)

Don't build skills up front. Build them from a process you've already seen working.

---

## Part 5b: Source control

Push to a remote (e.g. a private GitHub repo) **after every step**, so nothing lives only on one machine and the history is a reliable record of the build:

- **When to push:** setup complete, each spec drafted, each spec approved, each build commit, each report, each handoff.
- **Branch per spec:** `spec/NNN-slug`. The spec, build commits and report go on the branch, pushed as you go. Finish with a pull request to `main` that links the spec and report. **The human reviews the diff and merges.** That's the review gate for the build. Setup and handoff-only changes can go straight to `main`.
- **Commit messages** start with the spec number: `[004] Add salary extraction rules`.

**If the repo might ever become public, keep it public-ready from the first commit.** Deleting something later doesn't remove it from git history.
- A proper `.gitignore` before the first commit (build output, dependencies, local databases, env/local config files, IDE folders).
- No secrets: use a secrets store or user-secrets, and add a secret-scanning pre-commit hook (e.g. gitleaks).
- No personal data: commit sample/seed data only; real values live in gitignored local files or the database.
- Third-party content (e.g. copied documents used as test fixtures) kept in one clearly named folder, so it can be replaced before publishing. If anything sensitive was ever committed, publish from a fresh repo or rewrite history first.
- Pick a licence when you publish, not before.

---

## Part 6: Monitoring the build

Ways to see and steer what's happening without reading every line as it's written:

- **The spec gate**: you approve every spec. This is your main control point.
- **Reports**: read every report, especially "deviations" and "decisions needing approval". Answer the decisions before the next spec starts.
- **The decision log**: skim `ARCHITECTURAL_DECISIONS.md` for anything decided that you didn't expect.
- **Small commits, pushed after every step**: one logical change per commit, with clear messages. The git history should read like a story of the build.
- **Pull requests**: one per spec. Reviewing the diff before merging is your check that what was built matches what you approved.
- **Tests as evidence**: acceptance criteria map to tests. A spec isn't done until its tests pass.
- **Review passes**: run the checklist review (Part 8) before marking a block complete.
- **Demo each block**: actually run it. If you can't see it working, it isn't done.

---

## Part 7: The day-to-day working loop

This assumes a single-agent setup: one Claude session working through one block at a time. In that setup, one `HANDOFF.md` is enough.

**Watch the context window, not the clock:**
- **Around 85% full**: don't start a new block of work. Small follow-up questions about what's already done are fine.
- **Around 95% full**: stop and wrap up.

**Wrapping up:**
1. Ask Claude to update `APPLICATION_ARCHITECTURE.md` and `ARCHITECTURAL_DECISIONS.md` if anything changed.
2. Ask Claude to rewrite `HANDOFF.md` so that, together with the architecture and decisions docs, a completely new agent (or you, in a fresh session) knows exactly where to carry on. It should cover: what was just done, current state (what works, what's broken, what's half-finished), the next step, open questions, and any gotchas discovered.
3. Commit and push.
4. Clear the conversation and start a new one.
5. Rehydrate with something like:

> Read CLAUDE.md, docs/PLAN.md, docs/APPLICATION_ARCHITECTURE.md, docs/ARCHITECTURAL_DECISIONS.md and docs/HANDOFF.md. Check the latest files in /reports and the recent git history. Continue from where HANDOFF.md left off. Re-gather context and ask any clarifying questions before we start the next task.

---

## Part 8: Review checklist

Keep a `REVIEW_CHECKLIST.md` at the root. Review agents (and humans) check work against it. Each item has an ID so findings can cite it (e.g. "C3").

**Rules for the list:**
- Only add a rule when you've actually asked for it: a review comment, a CLAUDE.md rule, a decision. Don't pad it with generic best practice nobody enforces.
- When a human catches something the list missed, add a line.
- Keep a **Known false positives** section for things reviewers keep raising that you don't care about, so they stop.

**Starter template**: replace the examples with your own rules:

```markdown
# Review checklist

## C. Conventions (house style)
C1  <e.g. One top-level type per file, named after the type>
C2  <e.g. Name variables after what they hold; no `result`, `data`, `temp`>
C3  <e.g. Tests use Arrange / Act / Assert sections>
C4  <e.g. Let truly exceptional cases throw; no guards for impossible states>
C5  <e.g. Non-obvious enum members and DTO properties have doc comments>

## D. Design
D1  API responses are DTOs/objects, not bare primitives or lists, so fields can be added without breaking callers.
D2  Settings a user/operator will change live in config or the DB, not hard-coded. Don't add settings nobody will tune.
D3  Depend on abstractions where a seam exists (e.g. a storage interface, not a concrete cloud client).
D4  Permanent failures fail fast; they don't retry forever.
D5  Missing required configuration stops startup rather than running in a degraded mode.
D6  Prefer constructor-injected services/options over looking services up inside methods.

## O. Operability
O1  Health checks cover each external dependency, not just the app itself.
O2  Background jobs report whether they're running and their success/failure counts.
O3  Errors are logged with enough context to diagnose without access to the machine. No secrets or personal data in logs.

## S. Security
Report only issues that are plausibly exploitable or leak data, with the concrete scenario.
S1  Every endpoint has the intended auth (or is deliberately public, with a reason).
S2  Client-supplied ids are checked to belong to the caller.
S3  No injection: no string-built queries/commands/paths from user input.
S4  User-supplied HTML is sanitised before rendering.
S5  Request models aren't bound straight onto entities (mass assignment).
S6  File handling checks type/size and prevents path traversal.
S7  No secrets in code or committed config.
S8  CORS, redirects and cookies are locked down (no wildcard CORS, no open redirects).
S9  Responses don't return more than the caller needs.
S10 New or updated dependencies have no known vulnerabilities.

## P. Project-specific
P1  <rules that only make sense for this codebase>

## Known false positives (don't raise)
- <e.g. Missing CancellationTokens. Not a convention here.>
```

---

## Getting started

Give Claude this playbook (adapted to your project) as context *before* asking it to do anything. Let it read the whole thing, then start from Part 1.

The initial setup takes a full, focused (and genuinely fun) session. After that you have a repeatable loop: **plan → spec → review → build → report → hand off**, repeated for every block of work or new module.
