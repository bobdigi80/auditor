# 014: Write up
Status: Built (2026-12-09). Approved 2026-12-09, as drafted: Q1–Q3 recommendations stand (posts in `_drafts/`; build order; Auditor second in "Selected work").

## Goal
Tell the Auditor story on ianpotts.dev now that the repo is public. That means:
- a case-study page, `work/auditor.html`, for the "Selected work" list;
- a series of four posts, drafted for Ian to review and publish.

Every claim and number comes from this repo's committed reports, results and journal, with links to them on GitHub.

## Scope
**Decided before this spec (2026-12-09):**
- a new `work/` page;
- built in the portfolio repo (`C:\src\portfolio`), on a branch from its `origin/main` (the AI workflows reframe is merged, PR #24), with a PR there for Ian to merge;
- four posts, covering a fair test, the agent's isolation, the model comparison and checker feedback.

**In the portfolio repo**, branch `auditor-write-up`:
- **`work/auditor.html`:** the case study, in the same structure and styles as the other `work/` pages.
- **The home page work list** (`index.html`): a new `work-item` card for Auditor, tagged "AI & tooling", linking to the case study (Q3).
- **`work/ai-workflows.html`:** one sentence in "An AI code reviewer", linking to Auditor as the open-source version that's measured against planted bugs. The rest of that page stays as it is.
- **Wiring for a new page:** `sitemap.xml`; `tests/e2e/site.spec.js` `PAGES`; `tests/e2e/screenshots.spec.js` (desktop and phone, light and dark, as the others).
- **Four posts in `_drafts/`** (Q1), as a series "Building Auditor", Parts 1–4 (Q2).
- **The portfolio's `handoff.md`:** a dated entry, as that repo's process asks.

**In this repo**, on branch `spec/014-write-up`:
- `reports/014-write-up-report.md`. Besides the usual sections, it has a **fact table**: every number and factual claim in the page and the posts, each with its source file and line.
- A README "Write-up" link to the case study, the journal and handoff, and PLAN marking 011/014 done.

## Out of scope
- **Publishing the posts.** They stay in `_drafts/`, which CI builds and tests but GitHub Pages doesn't publish. Ian publishes a post by moving it to `_posts/` with its date (Q1).
- LinkedIn copy, `og.png` changes, and any redesign of the portfolio.
- Anything about Ian's employer beyond what `work/ai-workflows.html` already says. No internal names, code or numbers.
- Changes to Auditor's code, samples or recordings.

## Design

### Sources and voice
- Voice: first person as Ian, plain British English, concrete detail and real numbers, the same register as the JobFit series. No hype, and no claims about the work codebase.
- **Every number** is copied from a committed file: `docs/results/008-comparison.md`, the reports' results sections, or `docs/BUILD_JOURNAL.md`. The report's fact table names the file for each one, and review checks the table, not the prose.
- **Links** go to the public repo on GitHub (`https://github.com/bobdigi80/auditor/blob/main/...`): the README, a spec, a report, the comparison table, a sample's answer key. Each post links to at most 3–4 of them, where a reader would want the evidence.

### `work/auditor.html` (the case study)
It follows the other case studies' structure: hero heading and lede, then sections. Planned sections:
1. **The problem:** an AI reviewer is only useful if you can trust its findings, and you can only trust it if you've measured it.
2. **The rule:** the model writes, a dumb check reads. The checker and its ±3-line rule, in one short paragraph and a small diagram, built from the same text diagram as the README, in HTML/CSS. No image.
3. **Measuring it:** three sample repos written for the project, planted bugs, decoys, a hidden answer key and proofs that each bug is real.
4. **What the numbers said:** the 008 results with feedback (the same six numbers as the README), and the two findings: the smaller model won two out of three, and checker feedback turned 12 dropped findings into hits.
5. **How it was built:** spec → review → build → report, with Claude Code as lead engineer. Rough counts of specs and tests, copied from the reports.
6. **What I learned:** three or four short points, each tied to a post.
7. **Links:** the GitHub repo, and the posts once they're published. Until then, the series is described without links, since `_drafts/` aren't on the live site.

### The posts (`_drafts/`, "Building Auditor")
Front matter like the JobFit posts (`title`, `description`), the "*Part N of a short series on building Auditor.*" line, and about 900–1,300 words each.

| Part | Working title | Built from (journal angles and reports) | The point |
|---|---|---|---|
| 1 | "Read the first message" | journal: "read the first message", "running an agent on a subscription"; spec 005 report; ADR-010 | Isolating an agent on the Claude Agent SDK. The findings looked perfect, but the account's connectors leak was only visible in the session's init metadata. What changes when the meter is a usage allowance, not a bill, and why the README still tells others to use an API key. |
| 2 | "A fair test for an AI code reviewer" | journal: "how to write a fair test for an AI", "most of an eval is deciding what a hit is", "I planted two bugs that weren't bugs", "prove your planted bugs"; reports 004, 006, 007, 012 | Planted bugs, decoys, a key the agent can't reach, anchors that stop drift, scoring rules written before the numbers, and proofs, because two of my "bugs" weren't bugs and one decoy turned out to be a real one. |
| 3 | "The smaller model won two out of three" | journal: "the smaller model won two out of three", "subtle is relative to what's written down", "what a model can't see from one screen"; report 008; `docs/results/008-comparison.md` | Haiku against Sonnet on textbook, written-rule and implied-rule code: per-sample recall and precision, cost per bug, and the per-bug "k of 3" view. Model choice depends on whether the rules are written down. |
| 4 | "Let the checker talk back" | journal: "let the checker talk back", 013's "break it on purpose, then count"; reports 008 and 013; ADR-014/015 | The strict checker was dropping a stronger model's correct findings (right quote, cited a few lines off). One round of feedback recovered all 12 without loosening the check. It was measured before it became the default. |

Each post ends with a link to the case study and the repo.

### Checks
- **The portfolio's own CI:** html-validate, Playwright (including every internal link and anchor, and the drafts, since CI builds with `--drafts`), screenshots and Lighthouse thresholds. It must be green on the portfolio PR.
- **Locally:** `npm test`. Also `npm run test:site` if Docker Desktop is running (it builds the Jekyll site). If Docker isn't running, I say so in the report and rely on CI for the Writing section.
- **External links:** every GitHub link in the page and posts is fetched once (an anonymous `GET` for a 200) and listed in the report.
- **The fact table** is checked by me against the source files before the PR, and by Ian in review.
- **No personal data or employer detail:** the build greps the changed portfolio files for employer and product names (from the portfolio handoff's exclusions) and for email addresses.

## New dependencies needing approval
None, in either repo.

## Live API use and cost
None.

## Acceptance criteria
- [ ] `work/auditor.html` exists with the sections above, matches the other case studies' structure and styles, and passes html-validate.
- [ ] The home page has an Auditor work item; `sitemap.xml`, `site.spec.js` and `screenshots.spec.js` include the new page; `ai-workflows.html` links to it from "An AI code reviewer".
- [ ] Four posts in `_drafts/`, Parts 1–4 as titled (or as Q2 decides), each with front matter, the series line, and links to the case study and the repo.
- [ ] Every number and factual claim is in the report's fact table with its source file; none is unsourced.
- [ ] Every GitHub link returns 200 anonymously.
- [ ] The portfolio's CI is green on its PR. Local `npm test` passes, and `npm run test:site` too, or the report says why it couldn't run.
- [ ] No employer names, internal details or personal email addresses in the changed files.
- [ ] Portfolio: `handoff.md` entry; PR opened, not merged. This repo: report, README "Write-up" link, PLAN, journal and handoff; PR opened, not merged.

## Test plan
The portfolio's existing Playwright suite covers the new page once it's in `PAGES`: links, anchors, margins and screenshots. Lighthouse covers accessibility and SEO. Nothing new needs testing in Auditor. The checks that matter most here are the fact table and the link check, recorded in the report.

## Risks and open questions
- **Q1. Drafts or dated posts?** Options:
  - (a) all four in `_drafts/`. CI tests them; you read them on a local build or in the PR, then publish each by moving it to `_posts/` with a date, on whatever schedule you like;
  - (b) dated posts in `_posts/`, so they go live when the PR merges.

  **Recommend (a).** Posts are your voice, and publishing should be a separate, deliberate act from merging the case study.
- **Q2. Series order.** Options:
  - (a) build order: 1 isolation, 2 fair test, 3 model comparison, 4 checker feedback;
  - (b) strongest first: 3, 4, 2, 1.

  **Recommend (a).** Each post leans on the one before (you need the fair test to trust the comparison, and the comparison to see why feedback mattered), and it matches the JobFit series' "how it was built" arc.
- **Q3. Where Auditor goes in "Selected work".** Options:
  - (a) second, straight after "AI agents for review, security and reporting", so the work version and the open-source version sit together;
  - (b) first;
  - (c) last.

  **Recommend (a).**
- **Risk 1: claims drift from the evidence** in rewriting. Mitigation: the fact table, checked against files rather than memory, and links to the evidence in the posts themselves.
- **Risk 2: overlap with the JobFit series**, which already covers "model writes, check reads" and "break it on purpose". Mitigation: Auditor's posts mention those ideas in a sentence, link to the JobFit posts where relevant, and spend their length on what's new: evaluation, isolation, model choice and feedback.
- **Risk 3: the case study mentions the work reviewer.** Mitigation: it only references what `ai-workflows.html` already says, in one sentence, and the employer grep runs before the PR.
- **Risk 4: the portfolio has its own process and handoff.** I follow its README and handoff conventions (Playwright on port 8001, Docker for the Jekyll build, the `?v=` cache-busting on CSS/JS if styles change). This spec adds no styles unless the case study needs one. If it does, the `?v=` bump is part of the change.
