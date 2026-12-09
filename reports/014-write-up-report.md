# 014: Write up — report
Spec: `specs/014-write-up.md` (approved 2026-12-09, as drafted: posts in `_drafts/`, build order, Auditor second in "Selected work").

Branches:
- the portfolio, `auditor-write-up` (PR in `bobdigi80/portfolio`);
- this repo, `spec/014-write-up`.

## Summary
- **A case study, `work/auditor.html`,** wired into the home page's "Selected work" (second), `sitemap.xml`, the Playwright page list and the screenshots. `ai-workflows.html` links to it from "An AI code reviewer".
- **Four draft posts in `_drafts/`,** "Building Auditor", Parts 1–4:
  1. "Read the first message";
  2. "A fair test for an AI code reviewer";
  3. "The smaller model won two out of three";
  4. "Let the checker talk back".

  They aren't published. Publishing one is a `git mv` to `_posts/`, as the portfolio handoff describes.
- **Every number and factual claim is in the fact table below,** with its source.
- **Every external link returns 200** anonymously, except the case study's own canonical URL, which goes live when the portfolio PR merges.
- **Checks:** the portfolio's full Jekyll build (drafts included) passes all 53 browser tests locally, and HTML validation passes.

## Added
**Portfolio:**
- `work/auditor.html`. It uses the same markup and classes as the other case studies, adds no CSS, and keeps `style.css?v=14` and `nav.js?v=13` unchanged. Its nav header is copied byte for byte from `engineering-metrics.html`, with the GitHub icon pointing at this repo.
- `_drafts/building-auditor-read-the-first-message.md`, `-a-fair-test.md`, `-the-smaller-model-won.md` and `-let-the-checker-talk-back.md`. Each has `title` and `description` front matter (no date, like the JobFit drafts) and the series line, and ends with links to the evidence, the case study and the repository.

**This repo:** this report.

## Changed
**Portfolio:**
- `index.html`: an Auditor card, second in "Selected work", tagged "AI & tooling".
- `work/ai-workflows.html`: one sentence in "An AI code reviewer" linking to Auditor.
- `sitemap.xml`, `tests/e2e/site.spec.js` (`PAGES`) and `tests/e2e/screenshots.spec.js` (`case-study-auditor`).
- `handoff.md`: a "Latest" entry with the publishing steps, and a log line.

**This repo:** README ("Write-up" link), PLAN (the 011 and 014 rows), spec status, journal and handoff.

## Deviations from spec
1. **No drawn diagram on the case study.** The spec said a small HTML/CSS diagram. The page's style has no diagram or table styles, so the checker's flow is in a `dl` (checker, feedback, isolation), and the results are in a `dl` too. That way the page adds no CSS and needs no `?v=` bump (spec, risk 4).
2. **The posts don't link to each other.** Drafts aren't published, so a link to another part would 404 on the live site until that part is out. The posts say "part 2" in plain text, and the portfolio handoff's publishing steps say to turn those into links as each part goes live.
3. **Part 4 links two JobFit posts** ("model writes, check reads" and "break it on purpose"), as the spec's risk 2 suggested, and keeps those ideas to a paragraph.

## Acceptance criteria
| Criterion | Proved by |
|---|---|
| `work/auditor.html` with the planned sections, the house structure, passing html-validate | `npm test`'s `lint:html` step passed; desktop and phone screenshots (light and dark) checked by eye; sections: the problem, the rule, measuring it, what the numbers said, how it was built, what I learned, links |
| Home card; sitemap, `PAGES` and screenshots include the page; `ai-workflows.html` links it | the diff; `every page exists` and `every internal link … resolves` pass on the Jekyll build |
| Four posts in `_drafts/`, Parts 1–4, with front matter, series line, and links to the case study and repo | the four files; each draft's internal links resolve in `_site` (`/work/auditor.html`, two JobFit posts) |
| Every number and claim is in the fact table with its source | "Fact table" below |
| Every GitHub link returns 200 anonymously | "Link check" below |
| Portfolio CI green on its PR; local tests pass | local `npm run site:build` and `npm run test:site`: 53 passed. Plain `npm test` fails one link test **on unmodified `main` too** (the home page's JobFit link only exists in the Jekyll build); confirmed by stashing the changes and re-running. CI result is on the PR |
| No employer names, internal details or personal email addresses | an email regex over the changed files found none; every capitalised word in the new text was listed and reviewed: tools, languages, sample and model names only. The case study says the samples were written for the project and contain none of my employer's code |
| Handoff entry and PR in the portfolio; report, README, PLAN, journal and handoff here; PRs not merged | both branches; both PRs |

## Fact table
Sources are files in this repo unless noted. "Journal" is `docs/BUILD_JOURNAL.md`.

| Claim (where used) | Source |
|---|---|
| Recall and precision with feedback: loans 0.87/1.00 vs 0.67/0.95; invoicing 0.93/0.85 vs 0.77/0.79; rooms 0.67/0.64 vs 0.87/0.84 (case study) | `docs/results/008-comparison.md`, "+ feedback" rows |
| Recall ranges across feedback settings: loans 0.83–0.87 vs 0.63–0.67; invoicing 0.93–0.97 vs 0.73–0.77; rooms 0.60–0.67 vs 0.83–0.87 (Part 3) | `reports/008-model-comparison-report.md`, Results table |
| About 12× the cost per bug; $0.0011 vs $0.014 (case study, Part 3) | 008 report, Results §4 |
| Sonnet needed fewer turns and tokens; its cost is all price per token (Part 3) | 008 report, §4 |
| 27 new live runs, about $1.96 estimated, 3 per cell (Part 3) | Journal 2026-12-09 (evening); 008 report |
| Rooms cross-file bugs: 1 of 3 to 3 of 3; subtle recall 0.81–0.86 vs 0.57–0.67; every Sonnet run beat every Haiku run without feedback (Part 3) | 008 report, §1 |
| Fine a day short: Sonnet 6 of 6, Haiku 0 of 6 (Part 3) | 008 report, §2; journal |
| Every Haiku invoicing run ≥ 0.90, only one Sonnet run reached 0.90 (Part 3) | 008 report, §5 |
| Banker's rounding missed in 5 of 6; test that can't fail never found; mutable default never found (Part 3) | 008 report, §2; journal |
| No decoy flagged except D03, which is a real bug (Parts 2, 3) | 008 report, §2 and decision 4 |
| A higher-effort Sonnet sweep is on the backlog (Part 3) | `docs/PLAN.md`, "Later / maybe" |
| 12 Sonnet drops vs Haiku's 2 without feedback; all `evidence_not_found`, 4–11 lines off, method starts; all real findings (case study, Part 4) | 008 report, Results table and §2 |
| About a quarter of Sonnet's loans findings dropped (Part 4) | 008 report, "What it means in practice" |
| Sonnet fed back in 5 of 9 runs; 12 → 0; four bugs to 3 of 3; loans B05 0 → 3 of 3; Haiku 2 of 9, one finding each (Part 4) | 008 report, §3 |
| B05 is the bare `except` in the export that still reports success (Part 4) | `samples/loans/answer_key.toml`, B05 |
| Precision 0.71 → 0.79 (invoicing), 0.75 → 0.84 (rooms), 0.95 held (loans) (case study, Part 4) | 008 report, §3; `docs/results/008-comparison.md` |
| Feedback adds about 5–15% cost, at most one extra turn (Part 4) | 008 report, §4; ADR-014 |
| One loans bug 3 of 3 then 1 of 3 (Part 4) | 008 report, §3 (B09) |
| The checker's detail "It appears at line N" (Part 4) | `src/auditor/checker.py:145` |
| Wrong-file drop of a test-assertion finding (Part 4) | Journal 2026-12-08, spec 006 |
| Default switched on with no re-recording; break failed 1 test, then 5 (Part 4) | `reports/013-feedback-default-report.md`, deviation 1; journal |
| First live run: 12 turns, 26 s, about 45,000 input tokens, $0.0066; 9 findings kept; 7 hits, 2 near misses, 1 miss, no decoys (Part 1) | `reports/005-agent-loop-report.md`; journal 2026-12-08 |
| Connectors and plugin skills in the init message; the fix (`strict_mcp_config`, env var, `skills=[]`); run 2 confirmed (Part 1) | 005 report, R1 and deviation 7 |
| 253 tests; 16 breaks, 15 caught, the 16th equivalent (Part 1) | 005 report, summary |
| SDK schema validation rejects a whole report (Part 1) | Journal 2026-12-03; ADR-010 consequences |
| Second run: found the leak, missed the off-by-one (Part 1) | 005 report, run 2 |
| Terms: no offering claude.ai login; README points to an API key; `--allow-api-key` guard (Part 1) | ADR-010; `README.md` |
| Path-attack examples (`..`, `C:Windows`, `nul.txt`, junction) (Part 1) | Journal 2026-12-02, spec 002 |
| Loans: about 330 lines, 10 bugs, 3 decoys and their descriptions; `OperationalError` decoy rewritten (Part 2, case study) | Journal 2026-12-03, spec 004 |
| Anchor rule: 1 of 3 failed, then all 3 (Part 2) | Journal 2026-12-03 |
| Scoring rules: overlap, `also`, category agreement 0.92; seven bugs 3 of 3, fine 0 of 3 (Part 2) | Journal 2026-12-08, spec 006; ADR-011 |
| Two non-bugs; £10 discount: £20.00 vs £18.00; 5% of £10.10: £0.50 vs £0.51 (Part 2) | Journal 2026-12-09, spec 007 |
| SQL injection proof passed for the wrong reason (`'1'='1%'`) (Part 2) | Journal 2026-12-09 (later), spec 012 |
| `FreeNoticeHours = 48` against `.Hours`; `fromUtc` given local time; the intent rule (Part 2) | Journal 2026-12-09 (later); ADR-013 |
| D03: `NET99999999999` throws `OverflowException`; Haiku reported it in 007 (Part 2) | Journal 2026-12-09 (evening); 008 report, decision 4 |
| Give-away-word test on samples (Part 2) | `docs/APPLICATION_ARCHITECTURE.md`, Sample repos |
| Eleven specs in eight days; 524 tests; 16 ADRs (case study) | specs 001–008, 011, 012 and 013 built between 2026-12-02 and 2026-12-09; the 011 report (524 passed); `docs/ARCHITECTURAL_DECISIONS.md` (ADR-001 to ADR-016) |

**Judgement, not data** (for Ian's review, as it's in his voice):
- "Where the rules are written down, finding the bugs is comparing code against text… where they're implied, it's comparing one part of the code against another" (Part 3). This paraphrases the journal's 007 and 012 entries.
- "I could have widened the window. But a finding should point at the line where the problem is" (Part 4). This is the reasoning behind "without loosening the check" in the journal and ADR-014, but the ADR doesn't list widening the window as an option.

## Link check (anonymous `GET`, 2026-12-09)
200: `docs.claude.com/en/docs/agent-sdk/overview`, `github.com/bobdigi80/auditor`, and `…/blob/main/` for:
- `docs/ARCHITECTURAL_DECISIONS.md`
- `docs/results/008-comparison.md`
- `reports/005-agent-loop-report.md`
- `reports/008-model-comparison-report.md`
- `samples/rooms/answer_key.toml`
- `src/auditor/agent/options.py`
- `src/auditor/checker.py`

404 (expected): `ianpotts.dev/work/auditor.html`, the case study's own canonical URL, until the portfolio PR merges.

## Review findings (REVIEW_CHECKLIST.md)
- **S7 / P6:** no secrets, personal data or employer details in the new text (the emails regex and the proper-noun review above). The samples are described as written for the project. The home page's existing "Room booking platform" card refers to my day job; the case study and posts don't connect it to the rooms sample.
- **Accuracy (my own catches before commit):**
  - a part link pointed at the case study instead;
  - a claim that the SDK checks caps "between turns" had no source, so I cut it;
  - "precision went up" became "rose on two samples and held on the third";
  - "the one leak" became "the gap", since plugin skills were listed too;
  - a hand-typed nav SVG was replaced with the exact copy from another page.
- **Process:** plain `npm test` failing on `main` in raw-file mode, and a stale `_site` failing "every page exists", are both noted in the portfolio handoff for next time.

## Risks
- **Numbers in prose go stale** if a later spec changes them. The posts and case study date themselves ("December 2026", spec 008), and the fact table says where each number came from.
- **The posts are in my voice,** and two lines are judgements (above). Please read those closely.
- **Cross-part links** must be added as the parts go live (deviation 2). Otherwise readers get "part 2" without a link.

## Decisions needing approval
**Answered 2026-12-09: all recommendations accepted.** Both PRs merged (portfolio #25, auditor #12); the case study is live at https://ianpotts.dev/work/auditor.html (200, linked from the home page).
1. Deviations 1–3 are accepted.
2. The posts are published one per PR, when Ian says which and when.
3. The case-study tag stays "AI & tooling".
4. Next for Auditor: "known extras" in answer keys.

1. **Deviations 1–3.** **Recommend accepting them all.**
2. **Publishing the posts.** Options:
   - (a) one post per PR, as with JobFit, on whatever schedule you choose;
   - (b) all four at once.

   **Recommend (a).** Each one gets its own review, and the links between parts are added as each goes live. I won't publish anything until you say which and when.
3. **The case study's "Selected work" tag.** It's "AI & tooling" as the spec said. Options:
   - (a) keep it;
   - (b) use "Open source", like the engineering-metrics card.

   **Recommend (a).** It sits next to the work AI-agents card it complements.
4. **Next for Auditor.** The backlog's strongest candidates:
   - "known extras" in answer keys (fixes D03 counting against precision);
   - hardening the tools for untrusted repos, which 010's GitHub Action needs first;
   - the Sonnet effort sweep.

   **Recommend "known extras"** next. The posts point at it, and it makes the published numbers fairer.

## How to see it working
```
cd C:\src\portfolio
npm run site:build       # Jekyll in Docker, drafts included
npm run site:serve       # http://localhost:4000/work/auditor.html and /writing/building-auditor-read-the-first-message/
npm run test:site        # 53 browser tests against the build
```

## Python notes
No Python in this build. The nearest thing was using `uv run --project C:\src\auditor python -I -c ...` to edit the portfolio's files. It borrows this project's interpreter for a script run against another folder. `-I` (isolated mode) stops Python adding the current folder to its import path, so nothing in the portfolio could be imported by accident. It's roughly like `dotnet run --project` pointing at a tool project while the working directory is elsewhere.
