# Build journal

A running record of *how* auditor gets built, kept as raw material for posts on my portfolio site. Newest entries at the bottom. First person, concrete: what happened, what I decided, and why.

Candidate series: *"Learning Python by building an AI agent, spec first"*. A .NET developer's view of Python, and what it takes to make an LLM's output trustworthy.

---

## 2026-12-02: Session 1, from an idea to a first spec

**Why this project.** I wanted to learn Python for AI development, and I wanted something I could show, not a tutorial. The first sketch reused data I already had; I said it didn't have to be. The idea we landed on is close to what I'm doing at work right now, using Claude to find long-standing issues in a codebase, rebuilt as an open-source agent with one rule taken from JobFit: **the model writes, a dumb check reads.** Every finding has to quote the code it's about, and plain code checks the quote is really there.

**Same playbook as JobFit.** I asked for my usual workflow rather than a one-off plan, so session 1 is setup only: repo, CLAUDE.md, plan, architecture, six seeded ADRs, a review checklist and spec 001 as the pilot. No code until I approve it.

**Differences from JobFit already:**
- **Paid model, with a cap.** JobFit refused paid AI. Here the model *is* the subject, so it's the Claude API with a Console spend limit, and every live call needs my OK with a cost estimate first.
- **Learning mode.** Every report gets a "Python notes" section mapping what was used to its C# equivalent.
- **The eval is the centrepiece.** Sample repos with planted bugs and an answer key, so "is it any good?" has a number.

**Machine check before the spec:** `gh` logged in, gitleaks and Node installed, but **no uv and no real Python**: `python` is the Windows Store stub. That became Q1 in spec 001 rather than an assumption.

**Blog angle:** starting a Python project as a .NET developer: what the equivalents of `dotnet new`, NuGet, `TreatWarningsAsErrors` and nullable reference types turn out to be (uv, PyPI, pytest's `filterwarnings = error`, strict pyright).

## 2026-12-02: Spec 001 built, the Python skeleton

I took all four recommendations (winget for uv, strict pyright, typer, Python 3.13) and approved the spec. The build was quick: uv installed itself and then Python 3.13.18 in seconds, and the whole check suite (ruff, pyright strict, pytest) was green on the first run.

**The first surprise was a dependency.** The spec said typer pulls in click. typer 0.29.3 pulls in **pydantic** instead. It's harmless (pydantic was due in spec 003 anyway), but it's exactly what the "new dependencies" table is for: the plan is written from memory, the lockfile is the truth. Logged as a deviation, for my approval.

**Proving the safety nets, not assuming them.** Two checks were deliberately broken to see them fail: a throwaway test that raises a warning (pytest failed it, so warnings really are errors), and a fake AWS key staged for commit (gitleaks blocked it). Same habit as JobFit: a check that's never been seen failing isn't proven.

**A push blocked by my own email setting.** The first push of the setup commit was refused: GitHub's email privacy setting rejected a commit carrying my personal address. My other repos set the noreply address locally; this new one didn't yet. One `git config`, an amended commit, and it went through.

**Blog angle:** the Python notes in the report. Mapping uv, `pyproject.toml`, `__main__.py`, pytest and typer onto `dotnet`, `.csproj`, `Program.cs`, xUnit and minimal APIs made the new ecosystem click faster than any tutorial.

## 2026-12-02: Spec 002 built, the repo tools

The first real code: the three tools the agent will explore a repo with (`list_files`, `read_file` and `grep`), and the `RepoRoot` they all go through. I took the three recommendations: plain-text search only (Python's regex has no timeout, and the model picks the pattern), a fixed list of folders to ignore, and the proposed size limits.

**Most of the tests are attacks.** 18 ways of asking for a path outside the repo: `..`, absolute paths, `C:Windows` (no backslash), `\server\share`, `nul.txt`, `aux ` with a trailing space, `.GIT` in capitals, `src/../.git/config`. All are rejected, and none of the error messages gives away where the repo lives on disk.

**Windows wouldn't let the tests make symlinks** without Developer Mode, so those tests skip here and run on Linux in CI. But a Windows *junction* needs no special rights, so I added a junction escape test, then deleted the line that guards against junctions to watch the test fail. A test I haven't seen fail isn't proving anything.

**The bug the tests found was about ordering, not security.** `grep` sorted `Path` objects; on Windows, `Path` comparisons ignore case, so `src/app/` came before `src/Program.cs`, the opposite of Linux. Harmless today, but spec 006 replays recorded runs in CI on Linux, and a tool whose output order depends on the OS would make those recordings flaky. Now everything sorts by the plain string.

**Blog angle:** "the path is the attack surface". What it takes to let a model ask for any file by name safely, and how many of the escape routes are Windows-specific (drive-relative paths, device names, junctions).

## 2026-12-02: Spec 003 built, the checker

This is the spec the whole project rests on: plain code that refuses to believe the model. A finding survives only if its quote is in the file, within 3 lines of where the model says it is. I took all five recommendations: six categories, a ±3 window, a 6-character minimum quote (short enough to keep `except:`, long enough to reject `}`), a `verify` command now, and dropping bad findings one at a time rather than throwing away the whole response.

**The demo is the best explanation of the idea.** A 22-line app with four deliberate bugs, and nine findings about it. `auditor verify` keeps the four real ones (including one quoted without its indent and cited a line late) and drops the other five, each with a reason: an invented quote, a real quote at the wrong line ("it appears at line 10"), an invalid finding, a duplicate, and a path outside the repo.

**Every test passed first time, and that was the problem.** So I broke the checker on purpose, one change at a time, to see whether the tests noticed. Two breaks got through. Widening the window from 3 to 4 lines didn't fail anything, because the tests worked out their line numbers from the same constant, so they moved with it. And loosening multi-line matching to "each line contains a fragment" passed too, because no test quoted a fragment from the middle of a block. Both are fixed: tests now use literal line numbers, and there are cases for broken multi-line quotes. After that, every one of the eight deliberate breaks failed a test.

**Blog angle:** "your tests passed, so what?" Hand-rolled mutation testing in ten minutes, and why a test that shares a constant with the code it checks can't catch a change to that constant. The .NET equivalent is Stryker.NET.

## 2026-12-02: End of session 1

**One evening, three specs.** It started with "sketch a Python project" and ended with a working toolchain, sandboxed repo tools and the checker, each through the full loop: spec, my approval, build, report, PR. That's 128 tests in CI, and no model calls yet: deliberately, the parts that decide whether to trust the model came first.

**What the process caught that I wouldn't have:**
- typer quietly swapping click for pydantic;
- an ordering bug that only showed up on Windows;
- two checker tests that couldn't fail.

None of these were dramatic. All of them would have been confusing to find later, inside an agent run.

**Next session:** spec 004, the first sample repo with planted bugs and an answer key. Then the agent can finally meet some code.

## 2026-12-03: Spec 004 built, the first sample repo

The agent finally has something to read: a small lending-library service (catalogue, members, loans, fines, a CSV export), about 330 lines of plain Python and SQLite. It has 10 bugs planted in it, two per category except one each of resource leaks and dead code. The answer key sits next to the repo, not in it. The sandbox from spec 002 already stops the agent reading anything outside the folder it scans, so hiding the key needed no new code, just one test to prove it.

**Decoys are what make precision honest.** Three bits of the sample look wrong but aren't:
- an `ORDER BY {sort_by}` that's checked against an allow-list first;
- a migration that ignores only SQLite's "duplicate column" error;
- a constant called `API_KEY_HEADER` that holds a header name, not a key.

Without them, a false positive is only whatever the model happens to make up. With them, there are three known traps, and the eval can say whether the model walked into them. Writing the second decoy changed my mind about it. The spec had `except OperationalError: pass`, but that would also hide a locked database, so it's arguably a real finding. A decoy you'd flag in code review yourself isn't a decoy.

**The sample's own tests pass, bugs and all.** That was a rule from the start, and it's the realistic part: the fine calculation is off by one, and the test for late returns calls it and asserts nothing. That test is one of the planted bugs too.

**Breaking it on purpose caught a loose rule again.** Every key entry has an "anchor", a short quote that must be in its line range, so an edit to the sample can't silently leave the key pointing at the wrong code. I inserted one line at the top of a file to check. Only one of the three entries below it failed; the other two had two-line ranges, and their anchors slid down into the second line, still technically "in range". The rule is now "on the first line", and the same break fails all three. It's the same lesson as spec 003: a test passing tells you nothing until you've seen it fail.

**Blog angle:** "how to write a fair test for an AI". Planted bugs, decoys, a hidden answer key and anchors that stop it drifting. Most of the work in evaluating a model is making sure the exam is marked correctly.

## 2026-12-03: No API key, so the agent moves to the Agent SDK

Spec 005 was drafted around the paid Claude API: Haiku at $0.10 per million input tokens, with a cost guard that could never overspend. Then I decided I didn't want an API key, or any spend beyond the Claude Pro subscription I already pay for. That changed the plan more than any spec so far. The Claude Agent SDK runs the Claude Code CLI, which is bundled in the package, and that uses whatever Claude Code is logged in with. So scans come out of my Pro allowance, and the money question goes away.

**What it cost:** the hand-written agent loop, which was half the point of ADR-003. The SDK owns the loop now, so caps can overshoot by a turn, and the "cost" is the SDK's estimate rather than a bill. The lesson of writing the loop by hand moves to the backlog. The parts that make this project worth anything don't change: the sandboxed tools, the checker and the eval.

**Small print worth reading:** Anthropic's docs say third-party developers mustn't *offer* claude.ai login in products built on the SDK. A personal tool on my own login is a different thing. Even so, the public README will point other people to an API key, not to their subscription.

**A surprise from reading the SDK's source rather than its docs:** it validates every tool call's arguments against the tool's JSON schema before my handler runs. One bad finding rejects the whole report, and the model tries again. That's good for the model, but it means I can't count malformed findings one by one, as spec 003 was designed to. I'll count rejected reports instead.

**Blog angle:** "running an agent on a subscription". What changes when the meter is your usage allowance rather than a bill, and why `setting_sources=[]` matters: without it, my own CLAUDE.md and hooks would have quietly joined every scan.

## 2026-12-08: Spec 005 built, and the agent's first live runs

The agent ran for real today. One command, `auditor scan samples/loans/repo`, on Haiku through my Claude Code login: 12 turns, 26 seconds, about 45,000 input tokens (most of them cached) and an estimated $0.0066 that I wasn't charged. It listed the files, read all nine of them once, and handed in 9 findings. The checker kept all 9. Every quote was exact, which is either good news about the model or a sign the checker has an easy job on code this small.

Against the answer key, by eye: 7 clear hits, 2 near misses, 1 miss, and none of the three decoys flagged. The near misses are the interesting ones:
- **One I'd predicted in the 004 report.** The bug in `renew` turns a "not found" into `None`, and the model reported it from the caller's side instead: `renew_all` counts loans that weren't renewed. That's a fair description of the same problem, on a different line, in a different category. The eval will have to decide whether it counts.
- **One that taught me something about scoring.** The dead code is the check after a `return`. The model quoted the `return` line and the two dead lines after it, so its finding starts one line above the answer key's range. Matching by "where the quote starts" calls that a miss; matching by "does the quote overlap the range" calls it a hit. Spec 006 needs the second.

**The surprise was in the first message, not the findings.** The SDK's init message lists what the session loaded, and alongside our four tools were two of my claude.ai connectors (Claude Docs and Spotify). I'd set `setting_sources=[]` precisely so a scan wouldn't inherit how I use Claude Code, but connectors come from the account, not from settings files. Nothing could have used them: the model's tool list was exactly our four, and anything else is denied without asking. It still broke a promise the spec made. Two more options fixed it (`strict_mcp_config=True` and an environment variable that turns off claude.ai connectors), and a second run confirmed only our server loads.

**The second run found a different set of bugs.** It caught the file that's never closed if a write fails, which the first run missed, and missed the off-by-one in the fine calculation, which the first run caught. Seven hits both times, but not the same seven. One run is an anecdote, so 006 and 008 will need several runs per setting.

**Testing an agent without calling the model** turned out to be pleasant: the fake is a little async generator that yields the SDK's own message objects and calls the real tool handlers. Breaking the code 16 ways caught 15. The one that slipped through made no difference to behaviour, so no test could catch it. And there's a fixture on every test that fails if anything reaches the real SDK, so CI can never quietly start Claude Code.

**Blog angle:** "read the first message". The findings looked perfect; the isolation bug was only visible in the session metadata the SDK hands back before the model says a word. Logging everything (`messages.jsonl`) and actually reading it on the first run caught what 253 tests couldn't, because the tests can only check what I thought to fake.

**Blog angle:** "same model, same prompt, different bugs". Two identical runs, seven hits each, a different seven.

## 2026-12-08: Spec 006 built, and the agent gets a score

The agent now has a number. Three runs of Haiku on the loans sample: recall 0.83 (0.80 to 0.90), precision 1.00 every time, no decoys taken, and an estimated $0.0154 for all three, which I wasn't charged. Replaying the three recordings reproduces every one of those numbers without calling a model, and CI now does that on every push.

**Most of the work was deciding what counts as a hit.** The rules went into an ADR, because every number depends on them:
- A finding counts if its quote overlaps the bug's lines, measured from where the checker actually found the quote rather than the line the model claimed. In 005 the dead-code bug was quoted starting from the `return` one line above it, and a "first line must be in range" rule would have called that a miss. In all three runs today it was quoted exactly that way, so the rule wasn't academic.
- A bug can have more than one right answer. The "not found becomes None" bug is planted in one function and shows up in its caller. The model reported it at the caller in all five runs so far, and the answer key's own description already said that's where it bites. So the key now lists both places.
- Category doesn't decide a hit. The model filed that same bug as a plain bug rather than error handling twice out of three. That's a fair reading, so it's reported as "category agreement" (0.92) instead of being marked wrong.

**The "found in k of N" table says more than the averages.** Seven bugs were found 3 times out of 3. The fine-calculation off-by-one was found 0 times out of 3, and once in five runs overall. It's the subtle one: the fine is just a day short. On a ten-bug sample the mean hides that; the table shows it at once.

**The checker cost a hit, and was right to.** In one run the model described the useless test assertion perfectly, then cited `loans/catalogue.py` instead of `tests/test_catalogue.py`. The quote wasn't in that file, so the checker dropped it. That run lost a hit, and the report stayed clean. A finding pointing at the wrong file isn't a finding I can act on. It's also the best case yet for spec 008's idea of telling the model why a finding was dropped.

**Recordings are replayed, not trusted.** A recording is a scrubbed copy of a run: tool calls, results and the final numbers, with no paths, session ids or thinking. Replay runs the real tools again and checks they give the same answers. So if I edit the sample or change the prompt, the recordings fail as stale instead of quietly scoring an agent that no longer exists.

Breaking the code on purpose: 22 ways, all 22 caught.

**Blog angle:** "most of an eval is deciding what a hit is". Two near misses from the first live runs turned into two scoring rules, written down before the numbers could be tuned to look good.

**Blog angle:** "3 out of 3, or 0 out of 3". Per-bug hit rates beat averages on small benchmarks.

## 2026-12-08: What have I actually built, and could I point it at real code?

At the end of the day I asked myself what this is, in a few lines. `auditor` points Claude at a repository and gets back findings I can trust are grounded in the code. The agent can only read: three tools that can't leave the folder it's given, on my own Claude Code login, cut off from my settings and connectors. A plain checker keeps a finding only if its quote is really at the line it cites. The eval scores the whole thing against a sample with planted bugs and a hidden answer key, and CI replays recorded runs for free. Today Haiku finds about 83% of the planted bugs with no false positives.

**The sorts of things it finds, so far.** Across five live runs on the loans sample, it reliably catches the textbook problems:
- SQL built with an f-string from user input;
- passwords hashed with unsalted MD5;
- a bare `except:` that logs a warning and still reports success;
- a file opened without `with`, so it leaks when a write fails;
- a check that can never run because it sits after a `return`;
- a mutable default argument shared between objects;
- tests that can't fail: one with no assertion, one asserting a list `is not None`.

It also spots consequences, not just patterns. It found the "not found becomes None" bug where it bites, in the caller that counts loans as renewed when they weren't.

**What it misses** is the quiet logic error. The fine calculation that's a day short has been found once in five runs. Nothing about that line looks wrong unless you work out what the number should be. And none of the three decoys has fooled it yet. The allow-listed `ORDER BY`, the narrowly caught migration error and the constant that holds a header name rather than a key have all been left alone.

**Could I use it on a legacy .NET codebase?** Probably, with caveats:
- **It already runs on C#.** The tools only list, read and search text. What I don't have yet is evidence it's any good there. That's what spec 007, a C# sample, is for.
- **What I'd expect it to find in old .NET** (a guess until 007 measures it):
  - SQL concatenated into `SqlCommand` text;
  - MD5 or SHA1 password hashes;
  - empty `catch` blocks;
  - `SqlConnection`s and streams that are never disposed;
  - hard-coded connection strings;
  - `BinaryFormatter` deserialisation;
  - certificate validation switched off.

  The textbook kind, in other words, which is most of what a legacy codebase's security debt looks like. The subtle, domain-specific bugs are exactly what it misses today, so 007 should include some.
- **Size is the real limit.** It's tuned for small repos: 40 turns and 400 lines per read. A big solution would have to be scanned a project at a time, or it needs a spec for splitting the work.
- **It finds; it doesn't fix.** Each finding comes with a suggested fix in prose. Turning that into a patch that the tests prove is on the backlog, and it needs a sandbox first.
- **Verified isn't the same as true.** The checker proves the quote exists, not that the problem is real. For security work I'd still triage every finding. The point is that nothing invented reaches the report.
- **Not on work code without checking first.** Scanning my employer's code would send it to Claude on my personal subscription. That's a question for their AI and data policy, or a company account, not something to try quietly. Any such runs stay out of this repo.

**Blog angle:** "what an AI code auditor actually finds". It catches the textbook problems reliably, misses the quiet logic error, and hasn't been fooled by a decoy, with real examples from each. That's a useful, honest picture of where an LLM reviewer helps and where you still need a human.

## 2026-12-09: A C# sample, and "subtle" turns out to mean "written down"

Spec 007 gave the eval a second sample: a C# invoicing service on .NET 10, about 680 lines on SQLite, with an xUnit suite that passes with every bug in place. Half the ten bugs are the textbook .NET kind: SQL built by string interpolation, `System.Random` for pay-online tokens, a reader that's never disposed, an empty `catch`, and an `async void`. The other half are meant to be quiet, the sort the loans sample never tested: VAT worked out before the discount, banker's rounding where the rules say halves go up, an end-of-month due date that throws for every December invoice, a payment check against the total instead of the balance, and a test whose expected value comes from the method it's testing. Each key entry is now marked `textbook` or `subtle`, decided before any run, and the eval reports recall for each.

**Two of my own planted bugs weren't bugs.** I'd written "discount applied after VAT instead of before" into the spec. A percentage discount gives the same total either way, apart from a penny of rounding. And banker's rounding can never show at 20% VAT, because a penny amount times 0.2 never lands on a half-penny. I only caught both because I wrote a little probe that asserted each bug really misbehaves before I trusted the answer key. The fix was a fixed-amount discount and a 5% reduced rate. Both are now confirmed: a £10 discount on £100 charges £20.00 VAT instead of £18.00, and 5% of £10.10 comes out at £0.50, not £0.51.

**The numbers.** Three Haiku runs, estimated at $0.034 in total: recall 0.97, textbook 1.00, and subtle 0.93. Every subtle bug was found in at least 2 of 3 runs, and the December crash, the VAT order and the rounding in all three. It never flagged a decoy, not even the connection factory that returns a `SqliteConnection` without `using`, the very same call that's a leak one file over. Precision came out at 0.79. But most of the "false positives" are real problems I didn't mean to plant: an `OverflowException` that slips past a `catch (FormatException)`, a lost update when two payments land at once, and exactly the test gaps I left on purpose so the suite would pass.

**So "subtle" wasn't subtle.** The README states every billing rule, so finding the bugs meant comparing code against text, and Haiku is very good at that. Real legacy code rarely writes its rules down, so the honest framing is that this sample measures "does the code do what the documentation says?" I've added a backlog item for a sample whose rules are only implied. I'm also not touching the key to credit those real extra findings: rewriting the key after seeing the results would be tuning the benchmark to the run.

**C# broke two bits of plumbing that Python never touched.** A malformed report call made the SDK reply with `InputValidationError` rather than the `Input validation error` my code looked for. The 006 report had listed exactly that as a risk. And the recorder's guard against leaking local paths treated any double backslash as a `\server\share` path, which escaped C# strings are full of. Both failed loudly rather than quietly, both are now fixed test-first, and the refused recording was rebuilt from the run's own log. A free replay then matched the live numbers run for run.

**Small Windows things:** `core.autocrlf` would have checked the sample out as CRLF on a fresh clone and failed its own LF test (fixed with `.gitattributes`). `dotnet list package` quietly restored into `obj/` inside the scanned sample. And xUnit v3 4.x won't run under the .NET 10 SDK's old test bridge without a `global.json`, which at least meant two fewer packages.

**Blog angle:** "I planted two bugs that weren't bugs". Writing a benchmark means proving the bugs are real before you score anyone against them. A ten-line probe caught what the spec review didn't.

**Blog angle:** "subtle is relative to what's written down". The same model that misses a quiet off-by-one in undocumented Python found 14 of 15 subtle C# bugs once the rules were in the README.

## 2026-12-09 (later): Take the rules away, and recall drops to 0.60

Invoicing taught me that "subtle" bugs aren't subtle when the README spells out the rules, so spec 012 built a sample with no rules written down at all: a C# meeting-room booking service. Each of its seven subtle bugs breaks a rule the code only implies. `Booking.Overlaps` is half-open and a test allows back-to-back bookings, but room search uses `<=`. A constant is called `FreeNoticeHours = 48`, but the check reads `.Hours`, which is never more than 23. Parameters are named `fromUtc` and `toUtc`, and the reminder job passes them local time. I made one rule for fairness: a bug only goes in if something in the repo shows what the code should do, and the answer key says where.

I also gave the decoys a job: each one uses the same pattern as a bug where it's right. There's a `<=` on whole days for building closures, `.Hours` on a time of day for the door screen's "Good morning", and local time on the screen outside the room. Pattern-matching should fall into them; reading for intent shouldn't.

**The number I wanted:** recall 0.60, with subtle bugs at 0.57 against invoicing's 0.93. Haiku always found the bugs with a loud local signal: `.Hours` beside a 48, `Utc` in a parameter name, `OrderByDescending` in the method below one that ranks ascending. It mostly missed the ones that need a comparison across files: search against `Booking.Overlaps`, the series loop against `Series.Includes`, `ChangeAttendees` against `Book`'s capacity check. It didn't fall for a single decoy. And one of my "textbook" controls, rethrowing an exception without the original inside it, was missed in all three runs. I'm leaving its label alone. I judged it before the runs, and moving labels afterwards is how benchmarks get flattering.

**Every planted bug now has a proof.** After 007's two non-bugs, each C# sample gets a test project beside it, out of the agent's sight, with one test per planted bug that asserts the wrong behaviour. Fix a bug by accident and its proof fails. Writing them turned up one more embarrassment: 007's check of the SQL injection had passed for the wrong reason. My payload left `'1'='1%'` at the end, which is false, and the rows only came back because `LIKE '%'` matched everything. The bug was real; the proof wasn't. Now it is.

**The privacy guard tripped again,** this time on the model's own example. Explaining the path-traversal bug, it wrote "a rooted path such as '/etc/x' or 'C:/x'", and the recorder refused to save anything that looks like a Windows path. I narrowed the rule to drive paths with at least two segments, which real local paths always have, rebuilt the refused recording from the run's log, and replay matched the live run field for field.

**Blog angle:** "what a model can't see from one screen". The implied bugs it found every time sat within a few lines of their evidence. The ones it missed needed two files open at once. That's a concrete, testable claim about where an LLM reviewer runs out, and a good reason to try Sonnet next.

**Blog angle:** "prove your planted bugs". A benchmark is only as honest as its answer key. Mine had two bugs that weren't bugs and one proof that passed by accident before I made every bug prove itself.

## 2026-12-09 (evening): Haiku against Sonnet, and the checker learns to talk back

Spec 008 asked two questions across all three samples: does the bigger model find more, and does it help to tell the agent which of its findings the checker would throw away? 27 new live runs in three batches, about $1.96 estimated in all, every one recorded so the whole comparison replays in CI for nothing.

**The answer to "is Sonnet better?" is "it depends on whether the rules are written down".** On rooms, where the rules live only in the code, Sonnet's recall was 0.83-0.87 against Haiku's 0.60-0.67, and it found the cross-file bugs Haiku kept missing: room search against `Booking.Overlaps`, and the series loop against `Series.Includes`. Both went from 1 of 3 to 3 of 3. On invoicing, where the README spells the rules out, Haiku won, 0.97 against 0.73. Sonnet missed banker's rounding, a rule written in plain English, in five of six runs. On the textbook loans sample, Haiku won again, though Sonnet was the only one ever to find the quiet fine that's a day short (6 of 6, Haiku 0 of 6). Per bug found, Sonnet cost about twelve times as much.

**The surprise was how much of Sonnet's "loss" wasn't a loss.** Without feedback the checker dropped 12 of its findings, against Haiku's 2. All 12 were real bugs, quoted correctly, but cited at the line where the method starts, a few lines too far from the quote for the checker's ±3-line window. With feedback, the checker tells it "the evidence appears at line 26", and it resubmits: drops went from 12 to 0, and bugs like the bare `except` in loans went from 0 of 3 to 3 of 3. Precision went up, not down, because the checker still verifies the final report. Haiku hardly ever needed it.

**And one of my decoys turned out to be a bug.** Sonnet flagged invoicing's D03, the "narrow, documented" `catch (FormatException)`, three times. It was right every time: a terms code like `NET99999999999` throws an `OverflowException` that the catch doesn't cover, so my decoy sits on top of a real defect. Haiku had reported the same thing back in 007 as an unlisted finding. The benchmark was marking correct answers wrong.

I also tripped over my own tooling: I committed batch 1 with two tests failing, because the snapshot test replayed the new feedback recordings in the wrong mode. Fixed in the next commit; from then on, tests before commits, every time.

**Blog angle:** "the smaller model won two out of three". Model choice depends on the code. Haiku is better and twelve times cheaper per bug when the rules are written down; Sonnet earns its price when the rules live only in the code, which describes most legacy systems.

**Blog angle:** "let the checker talk back". The strict checker that keeps out invented findings was also throwing away a quarter of a stronger model's correct ones. One round of feedback fixed that without loosening the check.

## 2026-12-09 (late): feedback becomes the default, and a test that couldn't fail

Spec 013 is the follow-up to 008: checker feedback, which never hurt precision and turned all 12 of Sonnet's misplaced-line drops into hits, is now on unless you say `--no-checker-feedback`. No live runs and no re-recording: 008 had already recorded all four configurations, and replay picks recordings by mode, so the switch only changed which nine recordings a plain `auditor eval` replays. 497 tests pass and the pinned scores didn't move.

Two small design choices were worth the time. The internal functions (`AuditTools`, `agent_hash`, `recordings_for`) lost their defaults altogether, so every caller has to say which mode it means; that touched about twenty test call sites, and in the process showed that the "the prompt gives nothing away" test had only ever checked the tool descriptions in one mode. And every output now names the mode, on or off, because a saved `eval.md` outlives whatever the default was when it was written.

**The catch was in the deliberate break.** To prove the new tests guard the default, I flipped `ScanSettings` back to off. One test failed. The CLI had its own literal `True`, so every CLI test stayed green while the setting the spec called "the one place the default lives" said the opposite. The fix was one line: the CLI reads its default from `ScanSettings`. The same break then failed five tests. The other CLI options still repeat their defaults, which is now on the backlog.

I also slipped undoing that break: `git checkout` on the file threw away my real change along with the break. The empty diff gave it away before anything was committed.

**Blog angle:** "break it on purpose, then count". A deliberate break that fails one test isn't proof the tests guard a behaviour; it can mean the behaviour lives in two places and you're only testing one of them.

## 2026-12-09 (night): getting ready to go public

Spec 011 gets the repo ready to be seen. It's not public yet: the switch waits for me to say "go" after I've read the PR. The prep was mostly a check that nothing in 110 commits would embarrass me. gitleaks found no secrets. The only email addresses anywhere in the history are `example.com` ones in the sample data and my GitHub noreply address. Every home-directory path is a placeholder the tests use on purpose (`C:\Users\x`, `someone`). Committing with the noreply address and gitignoring `runs/` from day one paid off here: there was nothing to rewrite.

An audit only covers today, so there's now a test for tomorrow. `test_public_ready.py` reads every tracked file and fails on a real-looking email address, a home path, a `runs/` file or anything over 1 MiB, which are the things gitleaks doesn't look for. **Its first run failed on itself.** The planted examples in its own test cases were real-looking addresses and paths, and the regex source `/Users/|/home/` matched its own pattern. The fixes were to build the planted values at run time (`"js" + "mith"`) and to leave `|` out of a user name. A tripwire has to be able to stand on its own wire. Its first real catch came an hour later, in my own report for this spec: I'd quoted GitHub's generic committer address and written a placeholder home path. I reworded both rather than loosen the test.

The other change finished 013's catch: every CLI default now comes from `ScanSettings`. The spec's planned deliberate break was backwards. It said to change `ScanSettings` and expect a test to fail, but with one source of truth that change carries through and nothing fails, which is the whole point. The right break is to put a hard-coded value back in the CLI.

The README is now a front page for someone arriving from ianpotts.dev: the "model writes, dumb check reads" idea, a small diagram, the 008 results with feedback, and links to every spec, report and decision. The process is half of what's worth showing.

**Blog angle:** "audit before you publish". What going public actually takes for a project built in the open with an AI: what's in 110 commits, what a test can keep out from now on, and why a noreply address and a gitignored `runs/` on day one meant nothing needed rewriting.

**Later the same night: it's public.** I merged 011 and said go. Five `gh` commands, each read back afterwards: public visibility, secret scanning with push protection, Dependabot alerts, `main` protected against force-pushes and deletion (for me too), and the repo page tidied. A last gitleaks run over 112 commits was clean, and the repo and its licence load without logging in. Within a minute, GitHub's dependency graph had found the loans sample's own `pyproject.toml` as well as the project's, a reminder that a public repo gets read by machines before people.

## 2026-12-09 (late night): writing it up

Spec 014 put Auditor on ianpotts.dev: a case study page, listed second in "Selected work" next to the AI agents I use at work, and four draft posts, one each on isolation, the fair test, the model comparison and checker feedback. The drafts sit in `_drafts/`, where CI builds and tests them but the live site doesn't publish them. Publishing is a separate decision from merging.

**The rule for the writing was the same as for the code: nothing unsourced.** Every number in the page and the posts is in a fact table in the report, with the file it came from. Writing it caught five things in my own drafts before they were committed: a sentence explaining *why* the SDK's caps overshoot, which no source supports; "precision went up" where it went up on two samples and held on the third; "the one leak" where the init message listed plugin skills too; a link to "part 2" that pointed at the case study; and nav icons I'd retyped by hand with broken SVG numbers, replaced with a byte-for-byte copy.

The portfolio's tests had their own surprise: plain `npm test` fails one link test on `main`, because the home page links to a post that only exists in the Jekyll build, and a stale `_site` failed "every page exists". A fresh Docker build passed all 53.

**Blog angle:** "fact-check your own blog post like a pull request". A fact table with a source per number turns "I think that's right" into a review anyone can do, and it caught more in my writing than the tests caught in the code that week.

## 2026-12-09: End of a long day

From a C# sample in the morning to a public repo and a live case study by midnight: specs 007, 012, 008, 013, 011 and 014 all built, reviewed and merged, plus 015 drafted. The model comparison was the only part that spent anything (27 live runs, about $1.96 estimated); everything after it replayed recordings for free.

The thread through the day was the answer key. 008 found that one of my decoys is a real bug, and the write-up kept pointing at the same gap: the eval still counts real problems the models find against them. Spec 015 is the fix, written so it can't flatter a run. Extras need a proof, they can't raise recall, and every recording's score change gets listed. The first step is the least glamorous: reading all 67 findings the eval currently calls false positives and deciding, one by one, which are real.

**Blog angle:** "when the student is right and the exam is wrong". What to do when your benchmark marks a correct answer wrong, without turning the fix into a way to raise your own score.

## 2026-12-10: the exam was wrong more often than the student

Spec 015 went through all 67 findings the eval had marked as false positives, one by one. **38 of them were real.** They come down to 7 defects nobody planted: an overflow the invoicing `catch` misses (it was sitting under one of my decoys), a size limit skipped for streams that can't seek, a series booking that half-succeeds, a room search blind to anything after midnight, and three check-then-write races. Each is now a "known extra" in its sample's key, with a proof. Four of the proofs are runnable tests that fail the moment someone fixes the defect, which I checked by fixing three of them for a minute. The three races only get a skipped test saying why no test can make them happen, which is the weakest evidence in the set and is flagged as such.

The rest: 23 findings say "no test covers this", which is true but deliberate (the samples' suites have to pass with the bugs in), and 5 are just wrong. Sonnet flagged a precedence problem and in the same breath said "this probably works".

The rule is written so it can't flatter a run. An extra takes a finding out of precision and nothing else. A test scores every recording with and without the extras and checks that recall doesn't move, and it didn't move in any of the 36. Precision with feedback went from 0.64 to 0.84 for Haiku on rooms, and from 0.84 to 1.00 for Sonnet: on the sample with no written rules, every finding Sonnet kept that wasn't a planted bug was a real defect anyway. Recall, tokens and cost matched 008's table to the digit, which was the check that only precision had changed.

I caught one mistake of my own while writing the report: I'd counted 8 extras, and had written that into a commit message, when there are 7. Checking every number in the report against the snapshot found it before it reached the README.

**Blog angle:** "when the student is right and the exam is wrong", part two. What the triage found, why a missing test doesn't count, why races get the weakest proof, and the one test that stops the fix becoming a way to raise your own score.

**Later the same evening:** I accepted every 015 recommendation, keeping the 3 races as extras with their skipped proofs, and chose the next spec: hardening the tools before anything scans someone else's code. The 016 draft fixes the two gaps the 002 report parked (a hard link to a file outside the repo, and a folder swapped for a link between the check and the read) in-process, without the Docker sandbox the backlog had assumed. The idea is to open the file first, then prove the open handle is the file the repo's path names, by comparing file identity numbers. Before writing that down I checked on this Windows machine that Python reports those numbers for an open handle on NTFS, and that making a hard link needs no special privilege, so the tests can run here and not only in CI.

**Blog angle:** "the race you can test without threads": a check-then-use race made deterministic with a hook between the steps, and why proving identity after the open beats trying to stop the swap.

## 2026-12-10 (night): hardening, and a break that failed nothing

Spec 016 closes the two holes the 002 report parked for "before we scan anyone else's code": a hard link inside the repo pointing at a file outside it, and a folder swapped for a link between the moment the path is checked and the moment it's read. The backlog had assumed this needed a Docker sandbox. It didn't. Every read now goes through one function, which checks the path, opens the file, checks the path again and insists the open file is the same one (by device and file id), then reads only from what it opened. Hard-linked files are refused outright, because nothing can tell where the other name points.

**The deliberate break that failed nothing was the best moment of the build.** I switched off the file-identity comparison, the heart of the fix, and every test still passed. My swap tests all left the path pointing outside the repo, so the second path check caught them on its own; the identity check was never being tested. The attack it exists for is subtler: point the folder outside just long enough for the open, then put it back before the second check. I wrote that test, it runs on Windows, and with the check switched off it now fails, as it should.

Windows had its own surprise: it won't let you move a folder while a file inside it is open, so the "swap after the open" attack can't even be staged here. Those tests run in CI on Linux, and to see the third deliberate break (read from the path instead of the open file) fail, I ran the tests once in a throwaway Linux container. Building it also turned up a third hole: on Linux, asking `read_file` for a named pipe would have hung the tool forever.

Nothing re-recorded, nothing live: all 36 recordings replay byte for byte.

**Blog angle:** "a deliberate break that fails nothing is a finding": how switching off the core of a security fix exposed that the tests were proving something easier, and the race test that needs no threads.

**Later still: 010 drafted.** With 016 merged, the PR-comment Action has its prerequisite. Drafting it made me notice that this is the first time anything the model writes will be shown on a public page, so "model text is hostile" now covers the comment's formatting as well as its facts. The checker already proves every quote is in the code. The new part is making sure a finding can't ping a team, link off-site or break out of its code block. The draft has one overclaim I caught before committing: I'd written that the two-checkout split stops a PR changing "the code that holds the API key". It stops a PR changing the scanner, but on `pull_request` GitHub runs the workflow file from the PR's own branch. The draft now says so, and the risk is spelled out.

## 2026-12-10 (late): findings on a pull request

Spec 010 is built: add the `audit` label to a pull request, and a workflow scans it and posts the verified findings as one comment. The interesting work wasn't the posting, it was the escaping. This is the first time anything the model writes lands on a public page, and a repo can steer what the model writes. So every title, explanation and fix gets its HTML and Markdown escaped, its paragraphs flattened so no line can become a heading or a table, an invisible WORD JOINER after every `@` and `#` so nobody gets pinged and no issue gets linked, and quoted code goes in a fence longer than any backticks inside it. I didn't trust my own tests on that, so I sent the nastiest fixture I could write through GitHub's own Markdown renderer: the only links in the HTML were the two I put there.

The safe design has a funny consequence: the workflow takes the scanner from `main`, so a PR can't change the code that holds the API key, which means the first real run can only happen after I merge it. The demo PR waits for that, and for me to add the key.

**I broke my own file with a test script.** My script for deliberate breaks undid each break with `replace(broken, original)`. One break replaced a line with nothing, and Python's `str.replace("", x)` inserts `x` between every character: `comment.py` grew 19,000 lines. The script's own "is it restored?" check caught it. Nothing uncommitted was in the file, so `git restore` put it back, and the script now writes the saved original bytes instead.

**Blog angle:** "your AI's output is user input": the comment-escaping checklist, checked against GitHub's renderer, and why the scanner shouldn't come from the pull request it scans.

## 2026-12-10: End of a long day

Four specs merged in one day: 015 (known extras: 38 of the 67 "false positives" were real), 016 (the tools hardened for untrusted repos), 010 (findings posted on pull requests), plus two portfolio PRs that put the re-scored precision and the current build figures on the case study. No live model runs all day; everything was re-scored from recordings. Auditor is now 15 specs and 19 architectural decisions in nine days, with 648 tests.

What's left is the first live run of the Action, and it can't happen yet for a reason I like. The scanner comes from `main`, so the PR that added it couldn't run it. It also needs something new: **an API key, which is money on top of my Pro subscription.** The API is billed separately and Pro includes no API credits, so the demo needs at least the $5 minimum in Console credits, of which one Haiku scan of the demo folder should use about a cent. I've written the setup down in the README, with the prepaid balance (auto-reload off) as the real spending cap.

**Blog angle:** "the free part ends at CI": a project built entirely on a subscription meets the one place it can't use it, and why that's the right line (Anthropic's terms ask SDK tools to use an API key, and a key in CI should be prepaid and capped anyway).

## 2026-12-14: the demo, without the key

I didn't want to buy API credits just to watch one comment appear, so the PR-comment demo ran by hand. I opened demo PR #16, which changes the three-for-two offer to give every *second* item free (`items // 3` became `items // 2`). It also changes the test's expected saving from 600 to 900, so the tests still pass, which is exactly how a real bug gets through review. Then I ran a local Haiku scan of the folder on my Claude login, built the comment with `auditor comment` and posted it with `gh pr comment`.

Seven turns, 12 seconds and an estimated $0.0025, all on my subscription. It found the planted bug at `basket.py:41`. Without being asked, it also flagged that the test had been edited to lock in the wrong 900: "the test passes on wrong behaviour and would fail once the bug is fixed". The checker kept both and dropped nothing. GitHub's own Markdown renderer shows one link in the comment (the footer's) and no mentions or images. [The comment](https://github.com/bobdigi80/auditor/pull/16#issuecomment-7691777956).

What this doesn't prove is the workflow. `action.yml` and `audit-pr` have still never run end to end, and the README now says so instead of implying otherwise.

**Blog angle:** "the test that agreed with the bug": the planted change came with an edited test, the way it does in real life, and the reviewer that read the docstring caught both.

I also said yes to the marker-based comment lookup, so it's in the backlog.

## 2026-12-14: End of session

A short one. Spec 010 is closed out: all three decisions are answered, the demo comment is real, and the case study links it under a new "On a pull request" section (portfolio PR #29, merged and checked live). The one live model run cost an estimated $0.0025, on my subscription. The section says plainly that the Action hasn't run live, because I chose not to buy an API key for it. A case study that claimed otherwise would be the kind of unverified finding Auditor exists to drop.

The session also started with the wrong prompt: I asked Claude Code to continue "spec 009, run queue and workers", which belongs to another project. Spec 009 here was retired long ago. It checked the docs, the branches and the history, said the spec didn't exist, and asked instead of inventing one.

**Blog angle:** "it asked instead of guessing": a prompt that named a spec that didn't exist, and why "stop and raise it" in the playbook matters most when the person giving the orders is the one who's wrong.

Next session: nothing is in flight. The backlog and the four unpublished drafts wait for my call.

## 2026-12-14: spec 017, the test that passed before the fix

I picked the smallest backlog item: strip a UTF-8 byte order mark, the invisible three bytes many .NET files start with. Its backlog note, from spec 007, said two things. A quote of line 1 of such a file wouldn't match, and the fix would make every recording stale, so it would mean a full re-record. Claude Code checked the second claim before drafting the spec: no file in any sample has a BOM, so no tool output changes and no recording goes stale. The fix went from "a re-record" to free.

The first claim didn't survive the build. Working tests-first, the checker test (quote line 1 of a BOM file, expect it kept) passed before any fix. The checker matches a quote as a substring of the joined lines, and a quote's first line only has to be the end of a code line, so `using System;` is found inside the BOM-prefixed line. Line 1 can never be the middle of a quote, so the BOM never got in the way. The note was wrong, the spec copied it, and I approved it. Claude Code stopped and asked instead of quietly rewriting the goal. I said build it anyway: the model was still being shown an invisible character on line 1 of every such file, by both `read_file` and `grep`, and those tests did fail first.

While there, `eval.json` stopped recording an absolute local path when `--recordings-dir` is one. Neither change touched a recording: 36 replayed unchanged, 661 tests.

The irony: the Write tool turned the escaped BOM in my test file into a real invisible BOM, and the spec had carried five of them through two commits without anyone seeing. A file about invisible characters, full of invisible characters.

**Blog angle:** "the test that passed before the fix": writing the test first is how you find out the bug you were about to fix isn't there, and the backlog note that said there was one had sat unchallenged since spec 007.

## 2026-12-14: spec 018, a second place for a known extra

The lost-update race in the invoicing sample (E02) was reported twice in the 008 runs: once where the stale balance gets written back, which is where the key puts it, and once where it's read, in `PaymentService.cs`. The second report counted against Haiku as a near miss of B09, the bug two lines below. Spec 015 left it like that, because extras couldn't have `also` locations. This spec was meant to be a one-line schema change.

It wasn't, and the gap only turned up while the spec was being written: `also` only ever meant "elsewhere in the same file". E02 sits in `InvoiceRepository.cs`, and its second place is in `PaymentService.cs`. So every location now carries its own file. Every lookup that used to ask "is this the entry's file?" (matching, near misses, the no-overlap rule, the sample checks) now asks it per location.

The range choice mattered more than I expected. E02's natural range was lines 10–12, the read through the stale sum. B09 is line 13, and a tie between two entries goes to the one that starts first. So a B09 report quoting lines 12–13 would have been given to E02, and recall would have dropped. Line 10 alone leaves a gap.

The numbers moved exactly as predicted before any code was written: one finding in one recording, a near miss becoming E02, so that run's precision went from 0.90 to 1.00, and Haiku-on-invoicing without feedback from 0.83 to 0.87. Recall didn't move, and the published case study's numbers (with feedback) didn't either. No model was run.

**Blog angle:** "predict the diff, then make it": writing down exactly which pinned score should change, and by how much, before touching the key, so a re-score is a check rather than a surprise.

## 2026-12-14: spec 019, Auditor only edits its own comment

The PR-comment Action used `gh pr comment --edit-last`, which edits whatever the bot user commented last. Every workflow comments as `github-actions[bot]`, so in a busy repo Auditor could have overwritten a coverage report. Now every Auditor comment starts with an invisible HTML marker, and the Action only updates a comment that has both the marker and the right author. Anyone can type an HTML comment, so the author check matters as much as the marker.

I put the lookup in Python rather than in a `jq` line in the YAML, because the Action has never run live: logic in YAML can only be checked by reading it, and logic in Python gets 27 tests. The update goes through `gh api --input` with a JSON body, not `-F body=@file`. `gh` treats `{owner}` and `{repo}` in `-F` values as placeholders to fill in, and model output that quotes code could contain exactly that.

The test I wrote first caught my own spec out again. The spec said model text can't produce the marker, because `<` is escaped. But the evidence quote isn't model text: it's the repo's own code, shown as it is inside a code fence. A repo containing `<!-- auditor:pr-comment -->` would put it in the comment a second time. Inside a fence it's visible text, not a comment, and the lookup only looks at the start of a body, so it's harmless. The test now says that exactly, instead of the "exactly once" the spec promised.

Three specs in one session, all free: 017, 018 and 019, 59 new tests (648 to 707), and no model run.

**Blog angle:** "the two keys on the door": why "is it marked?" and "who wrote it?" are both needed before a bot edits a comment, and why the lookup lives in tested Python, not in untestable YAML.

## 2026-12-14: the marker, live

PR #19 merged, so I ran the new post step's own commands by hand on the closed demo PR, reusing this morning's saved scan. No model ran. The first lookup found nothing, even though the PR already had an Auditor comment by me from the 010 demo, because that one has no marker. That's the point: same author, no marker, left alone. So it posted [a new comment](https://github.com/bobdigi80/auditor/pull/16#issuecomment-7698037502). The second lookup found that comment's id. The PATCH updated it in place (`updated_at` moved on 13 seconds), the comment count stayed at three, and the live body matched what was sent, 1,611 characters out of 1,611. GitHub's rendered HTML drops the marker entirely, so the comment still starts at its heading.

CI also caught me today. The format check failed on PR #19 because ruff formats Python inside Markdown code blocks, and I'd only checked `src` and `tests`, following a gotcha I'd written into the handoff a few hours earlier. The gotcha was the bug. It now says to check everything, as CI does.

The workflow itself still hasn't run, and won't without an API key, but every command it runs to post has now run against the real API.

**Blog angle:** "the advice I wrote this morning broke the build this afternoon": a handoff note is code too, and it can be wrong.

## 2026-12-14: End of session

A long one, and entirely free: no model ran. Three specs went through the whole loop: 017 (the BOM), 018 (`also` on extras, in any file) and 019 (the PR comment finds its own). There was a hand demo of 019 against the real API, a tiny follow-up PR, and the first Auditor post published, ["The test that passed before the fix"](https://ianpotts.dev/writing/building-auditor-the-test-that-passed-before-the-fix/). Auditor is now 18 specs, 21 decisions and 707 tests in thirteen days, and the case study says so.

The pattern of the day was the plan being wrong and the first check catching it:

- 017's backlog note claimed a checker bug that the first test showed was never there;
- 018's "one-line schema change" turned out to need `also` to work across files, which I found while writing the spec;
- 019's spec promised the marker could appear only once, and the first test showed the quoted code can carry it too;
- a handoff gotcha I'd written that morning sent the format check down the wrong path, and CI caught it;
- fact-checking the post turned up a test comment still giving 017's disproved reason, which became PR #20.

None of these reached `main` wrong.

**Blog angle:** "five times the plan was wrong in one day": not a story of mistakes, but of where each was caught, and how cheap each catch was because the check ran first.

## 2026-12-14: A command reference, from outside the loop

After the handoff, I tried a separate orchestrator tool on Auditor. It added a "Command reference" section to the README: the six commands, the options `scan` and `eval` share with their defaults, and the options only `eval` has. It worked in its own branches and worktrees, outside the playbook, and I merged it as PR #21. The next session found branches the handoff didn't mention, checked the section line by line against `cli.py` and `ScanSettings` (every option name and default matched), and went to bring it into `main`, only to have the push rejected because it was already there. Tests, format and lint are all green with it in.

**Blog angle:** "two agents, one `main`": a handoff is only true until something else writes to the repo, so fetch before assuming it's current.

## 2026-12-14: Spec 020, one comment per folder, and the bug the backlog didn't mention

The backlog said that if the Action scanned two folders of one PR, both scans would update the same comment. Reading `action.yml` to write the spec turned up two more problems behind that one. Both scans used the same scratch folder, and the scan step picks up the first `result.json` it finds, so the second scan could quietly post the **first** folder's findings under its own comment. And both uploaded an artefact called `auditor-report`, which `upload-artifact` refuses the second time, so the job would have failed anyway. Fixing only the marker would have swapped one visible bug for a silent one.

The fix is one key per folder that names all three: a slug of the path plus 8 hex digits of its SHA-256, so `examples/pr-demo` becomes `examples-pr-demo-2ba35ff6`. The slug is for people reading the Actions UI. The hash keeps `services/api`, `services-api` and `services_api` apart. The key only ever holds letters, digits and single hyphens, which makes it safe in an HTML comment (no `--`), a file name and an artefact name, and a seeded test throws 500 hostile paths at it to check. Whole-repo scans keep the old marker exactly, and the comment snapshot didn't move by a byte.

Tests first again: 27 new, every one red before the code. Three deliberate breaks each failed the tests they should. One surprise: the test helper that splits `action.yml` into steps had been returning empty pieces for the blank lines all along, and no test had noticed, because none had indexed into a step before. Free again: 734 tests, no model run.

**Blog angle:** "the bug behind the bug": the backlog named a visible collision, and reading the code to spec it found a silent one that would have posted the wrong folder's findings.

## 2026-12-14: End of session, and Part 1 goes out

I merged 020 (PR #22) after accepting its three small deviations. Auditor now stands at 19 specs, 22 decisions and 734 tests in thirteen days, with no model run all day. Then the first part of the "Building Auditor" series, "Read the first message", went up for publishing as portfolio PR #32. Before it moved out of drafts, its numbers were checked again against the spec 005 report and the code, five days after they were first traced: 44,592 input tokens, $0.0066, 12 turns, 253 tests, 15 of 16 breaks caught, and the isolation options still in `agent/options.py`. All of them held. The case study's build line moved up to match.

Part 1 went live, and Part 2, "A fair test for an AI code reviewer", followed as portfolio PR #33. Its facts got the same second check against the samples themselves: loans still has 10 bugs, 3 decoys and 329 lines outside its tests, `FreeNoticeHours = 48` is still on line 5 of the rooms policy, and the triage still says 38 of 67 false positives were 7 real defects. Publishing a part now also turns the previous part's "Next" line into a link.

Part 3, "The smaller model won two out of three", went up as portfolio PR #34. It was the one most at risk of going stale, because two later specs re-scored the comparison. They only touched precision, though: every recall cell in the 015 and 018 tables matches 008's, and the post quotes recall and cost only. The cost per bug ($0.0011 for Haiku, $0.014 for Sonnet) only works out if you remember the table's cost column is per cell of three runs, not per run. Per run, you get numbers three times too big.

Part 4, "Let the checker talk back", closed the series as portfolio PR #35, so `_drafts/` is empty. It was the part I most expected to be stale, because it quotes precision, and precision is what the answer-key fixes changed. It wasn't: the draft had already been updated after 015 to give both sets of figures, and 018 only moved a Haiku cell the post doesn't quote. Each part linked back to the one before as it went out, so the four now read in order. Four posts in one evening, each checked against the repository on the day it went out, not against what the repository said five days earlier.

**Blog angle:** "fact-check at publish time, not write time": a draft's numbers are true when traced, and every later spec is a chance for them to drift.

## 2026-12-14: End of session, the series is out

The second session of the day, and still no model run. One spec went through the whole loop. 020 gives each scanned folder its own comment, and on the way it fixed two quieter bugs the backlog hadn't named. Then the whole four-part series went out, one post per PR, followed by two small PRs that link it from the case study and the home page. Auditor finishes the day at 19 specs, 22 decisions and 734 tests, and the site has five posts about it.

Two things went slightly wrong, and both were caught before anything broke:

- **020's decisions commit missed the merge.** I merged PR #22 a moment before the commit recording "deviations accepted" reached the branch, so `main` had the code without the decision. Writing the next handoff turned it up, and it went onto `main` as a cherry-pick.
- **Building on an open PR.** I said "merged" about Part 4 before I'd pressed the button. The follow-up stopped and said so, rather than building the links on a post that wasn't live and would have failed the site's "every page exists" check.

The day started with branches the handoff didn't know about, from a different tool, and the merge history is now the record of what actually happened, not the handoff. The new first step for every session is `git fetch`.

**Blog angle:** "the handoff is a claim, `main` is the fact": three times today what a note or a message said about the repo wasn't what the repo said, and each time the check against the repo was what caught it.

## 2026-12-15: Is it hard to use? (spec 021)

I came back to Auditor after a day on the blog series and asked the obvious question: what was it for again, and would I actually use it? The answer to the second was "not comfortably". You had to clone it and run it from inside its own repo. Its results landed wherever you were standing, and the terminal told you how many findings there were but not what they were. I'd been the only user for twenty specs and had stopped noticing.

I asked about a UI. Claude's advice was to fix the command line first, and to look at who the user is. That's me, for now, so spec 021 makes `auditor` an installed command that runs from any folder, lists the findings in the terminal, and writes its runs to a `.auditor/` folder in the scanned repo.

Writing the spec turned up the real problem. Once `auditor` is installed, the old default (`runs/` under the current folder) puts the output *inside the repo being scanned*. The next scan's tools would then show the model its own previous report. Before writing any code, I had a test try it: the checker happily **kept** a finding that quoted an old `report.md`, because the quote really was in the repo. The fix is a folder the tools treat like `.git`, and that carries its own one-line `.gitignore`, so neither git nor the agent ever sees it.

The review caught one more thing. I'd refused a `.auditor` that's a symlink, but a hostile repo could just as well commit `.auditor/runs` or `.auditor/.gitignore` as a link, and send the writes elsewhere. Now all three are checked, and the `.gitignore` is created with `open("x")`, which won't write through a link.

The other thread was the terminal. A finding's title is model text, and the model reads code I don't control, so a title could carry an escape sequence that recolours or retitles my terminal. The schema already refuses line breaks in a title, but it doesn't refuse control codes. Everything printed now goes through one small function that replaces them. And the Write tool did its 017 trick again: the `\u2060` escapes I typed became real invisible characters in two source files and the report. This time the formatter's output showed them, a script turned them back, and none were committed.

44 new tests, 778 in all, no new dependencies, no recording stale, and nothing run live.

**Blog angle:** "your tool's output is its next input": once an AI tool writes into the folder it reads, it can end up marking its own homework. The dumb fix (a folder it can't see) beats a clever one.

## 2026-12-15: A page to read the findings on (spec 022)

The first live run of the installed tool went fine: plain `auditor scan` on a copy of the loans sample took 18 seconds and used $0.0050 estimated, with 7 findings kept and `git status` still clean. It also showed one small thing. Sent to a file, the output had no terminal width to fit, so it fell back to 80 columns and cut every title to a stub. That became a line in the next spec.

That spec was the HTML report: a `report.html` beside every `report.md`, with a card per finding, the code around it, a link into VS Code, and the checker's dropped findings out in the open rather than in a list at the bottom. The page shows model text and code from the repo being audited, so both are untrusted. In a browser, a missed escape isn't just ugly; it's script running on my machine.

So the page has two locks. Every value is escaped, and the tests check the page's *structure* (one script, no event handlers, no outside links) with a hostile finding, not just whether `<script>` appears in it. Behind that is a Content-Security-Policy. The spec only said "allow the page's own inline script". The obvious way to write that, `'unsafe-inline'`, would also have let an injected script run, which defeats the point. The policy lists the SHA-256 of our one script and one style, computed from the code, so it can't drift.

I wanted to see it hold, not just trust the test. No browser was connected to the session, so Claude used headless Edge with `--screenshot`. It added one extra inline script to a copy of the page, which would have changed the "3 of 3 shown" counter to "INJECTED RAN". The screenshot still says "3 of 3 shown". Unticking "High" before load gave "1 of 3 shown". The full suite caught one embarrassing thing on the way: my approved spec's own example path, `C:/Users/...`, tripped the public-readiness test that stops home-folder paths being committed.

798 tests, no new dependencies, nothing stale, nothing live.

**Blog angle:** "prove the lock, don't just fit it": a CSP written the obvious way would have passed every test and protected nothing; one screenshot of a blocked script is worth more than the green tick.

## 2026-12-15: End of session, two specs merged

I started the day not remembering what Auditor was for, and ended it with two specs built on the answer. It's for me to learn on and to show, and the product is "the model writes, a dumb check reads". Asked plainly whether I'd use it, the honest answer was "not comfortably". So 021 made it a command I can run anywhere, and 022 gave it a page worth reading. I merged both tonight, along with the orchestrator's README reference (#24). That makes 21 specs and 24 decisions, with `main` at 798 tests.

One live run all day: $0.0050 estimated, the first time the installed tool ran for real. Twice the build found something that would have looked fine in a demo: a scan that could read its own previous report, and a security header that, written the obvious way, would have protected nothing. Both were caught by testing the bad case first.

The handoff itself was the last lesson. I merged three PRs while Claude was writing it, so its first draft described open PRs, and its push bounced. The orchestrator's README reference had been written before 021, so it already said `scan` had no options of its own. The fix is a small README PR (#26). Two tools documenting one moving target need the same rule as two people: look at `main` before you write about it.

**Blog angle:** "the user was me": twenty specs in, the first time I asked whether I'd actually use it, the answer reshaped the next two.

## 2026-12-16: Report polish (spec 023)

The day started by finishing yesterday's loose ends. I installed Auditor for real with `uv tool install` (uv's tool folder wasn't on my PATH yet, a one-line fix). Then I ran the live demo 022 had been waiting for: one Haiku scan of a copy of the loans sample, 17 seconds and $0.0049 estimated, 8 findings kept and none dropped. `--open` put the page in front of me, while the terminal still pointed at `report.md`.

So spec 023 tidied four things: the terminal points at `report.html`; `--no-links` makes a page I can share without my folder path in every link; the GitHub Action uploads the page too (and leaves the links out, since links into a CI runner's checkout are useless); and `report.md` can't send escape codes to my terminal when I `cat` it, or let a run of backticks in the quoted code break out of its block.

The interesting moment was a test that passed too early. Writing tests first, I gave a hostile finding a title with a line break and a terminal escape code in it, and asserted the escape never reached the report. Before I'd written a line of the fix, that test passed. The findings schema already refuses a multi-line title, so the checker had thrown the whole finding out as invalid, and the hostile text never got near the report. The test was proving nothing. Now the tests assert the finding is *kept* first, and then that it's clean. Four deliberate breaks afterwards (turning each safeguard off in turn) each failed at least one test.

There was also a small design catch while drafting: reusing the PR comment's fence helpers from the report code would have made two modules import each other, so they moved into their own small module instead.

801 tests pass and 10 skip, with no new dependencies, nothing stale, and one live run all day ($0.0049).

**Blog angle:** "a test that passes before the fix is a test of something else": the safety test was green because an earlier, unrelated rule had already thrown the input away. Check that the hostile input actually reaches the code you think you're testing.

## 2026-12-16: End of session

A short session with a clean ending: yesterday's decisions recorded, the tool installed on my machine for real, one spec built and merged, and the upgrade path proven. After #27 merged, `uv tool upgrade auditor` pulled the new `main` and the installed command grew `--no-links`. That was the one part of "install it from GitHub" nobody had seen work.

One live run all session ($0.0049). One thing is still open: I haven't yet clicked a `file:line` link through to VS Code, which is the reason the HTML page exists.

**Blog angle:** "close the loop on your own machine": installing the tool the way a user would, and upgrading it after a merge, is a cheap test that no amount of `uv run` from the clone gives you.

**Later the same evening:** the first VS Code click. My first try said "Path does not exist", because I'd opened the test snapshot, whose links hold a `<root>` placeholder, not the page from the live scan. Even that showed the link handler worked. On the real page, `loans/catalogue.py:27` opened the file in VS Code at the line. That's the reason the HTML page exists, and it now works end to end. A banner on the snapshot is in the backlog, so nobody makes my mistake again.

## 2026-12-16: Findings in the standard format (spec 024)

Auditor now writes a third report beside the Markdown and the page: `report.sarif`, in SARIF 2.1.0, the format every static-analysis tool speaks. The point is to put Auditor's findings where other tools' findings already go: VS Code's SARIF Viewer now, and GitHub's code scanning one day.

The decisions were mostly about what the file must *not* hold. Only findings the checker kept become results, since a SARIF file goes to other tools and other people, and nothing the dumb check rejected should reach them as a finding. Paths are relative to the repo, with no absolute root anywhere, so the file can be shared as it is. Yesterday's HTML page needed a `--no-links` option for that; this one never needs it.

I asked for the file to be checked by Microsoft's own validator, Sarif.Multitool, rather than just by our tests. It found the one thing the tests couldn't: I'd given each rule a readable name ("Bug") that matched its id ("bug") once case is ignored, which SARIF says you mustn't do. One small commit later, every file passed with no errors and no warnings: the pinned snapshot, a hostile sample, a capped run, an empty one, and a file rebuilt from this morning's live scan. The validator is a .NET tool, so my old toolbox checked my new one.

821 tests, no new project dependency, nothing stale, nothing live.

**Blog angle:** "test against the reference, not just your reading of the spec": twenty structural tests agreed with my reading of SARIF, and the reference validator disagreed on a rule I hadn't read. When a standard has a reference checker, run it.

## 2026-12-16: Looking back at a scan (spec 025)

The last daily-use gap: once a scan's output scrolled away, the only way back to it was digging through `.auditor/runs/`. Now `auditor runs` lists a repo's scans, newest first, and `auditor show` prints one again exactly as the scan did, sharing the very function `scan` ends with. On this morning's demo run it reprinted the original eight findings line for line.

The design question was trust. A run's `result.json` lives inside the repo being scanned, so a hostile repo can commit a fake one. Both commands treat it like any other untrusted input: size-capped, validated, links refused, every printed string made safe for the terminal.

And the hostile test earned its keep again. I planted a `result.json` whose model name carried a terminal escape code and a right-to-left override, and `show` printed both straight to the terminal. The summary line, written back in spec 005, never cleaned the model name, because back then the name always came from our own settings. Nothing had changed in that code; what changed was where its input could come from. The fix went in at the source, so the scan output, the Markdown report and the page all got it at once.

A second, smaller lesson: my first tests of "a run id can't climb out of the runs folder" passed even with the check deleted, because the folder they tried to climb to didn't exist. The new test puts a real run where `../` would find it.

858 tests, no new dependencies, nothing stale, nothing live.

**Blog angle:** "code doesn't change, its callers do": a line that was safe for three months became a hole the day a new command fed it a file from somewhere else. Re-ask "where can this input come from?" whenever you add a caller.

## 2026-12-16: End of session, the daily-use run complete

A long day, and the most productive yet: one loose end closed, three specs built (023, 024, 025), two of them merged, the third waiting in a green PR. Auditor is now something I'd actually use. I install it from GitHub, scan any folder, read the findings on a page that links into VS Code, share it without leaking my folder path, open the findings in a standard format that other tools read, and look back at any earlier scan without paying for a new one.

The cost of all that: one live model run, $0.0049 estimated. Everything else ran on tests, fakes and saved results.

The pattern of the day was safety tests that lied. Three times a test meant to prove something hostile was kept out passed before the fix existed. The hostile input had been thrown away earlier, or pointed at nothing, or the code had simply never been fed that input before. Each time the fix was the same habit: first prove the hostile input actually reaches the code, then prove it comes out clean, then break the safeguard on purpose and watch a test fail. And twice an outside reference beat my own reading: Microsoft's SARIF validator, and my own click on a link I'd only tested by format.

**Blog angle:** "green for the wrong reason": a series on the safety tests that passed before the fix, and the three-step habit that catches them (prove the input arrives, prove it's clean, break it on purpose).

## 2026-12-17: Tidy-ups (spec 026)

A short morning. First I recorded yesterday's 025 decisions, upgraded my installed copy, and saw `auditor runs` and `auditor show` working outside the repo for the first time: one past scan of loans, 8 findings, $0.0049, printed again exactly as it was. Then three small items from the backlog, with no model run and no cost:
- the test snapshot of `report.html` now says it's a test page, so nobody else clicks its dead links the way I did;
- each finding in `report.sarif` carries the code around it;
- each SARIF rule links to a new README section for its category.

Two small lessons. First, my break-it-on-purpose pass found a gap again. Every SARIF test called the writer directly, so if `scan` had stopped handing it the repo, every scan would quietly have lost its code context and every test would still have passed. One test at the level of a real scan closes it.

Second, I'd misread the validator's notes yesterday. Report 024 said Sarif.Multitool's SARIF2012 was about help links. It's really two notes under one number: help links and a "friendly name" for each rule. Today's help links cleared the first, and the second is a separate backlog item. Reading the validator's raw output, not my summary of it, showed the difference.

870 tests, no new dependencies, nothing stale, nothing live.

**Blog angle:** "test the wiring, not just the parts": a feature can be fully tested and still never switched on, if no test goes through the path a user actually takes.

## 2026-12-17: End of session, and a pause

A short session: 025's decisions recorded, my installed copy upgraded, and 026 drafted, approved, built and merged in one sitting. No live runs and nothing spent. That makes six specs in three days (021 to 026) that turned Auditor from an eval harness into a tool I'd use on my own code: install it, scan a folder, read the findings on a page or in VS Code's SARIF viewer, and look back at old scans.

So I'm pausing here. The backlog still has bigger items (findings in GitHub's Security tab, a config file, more eval work), but nothing I'm reaching for yet. The one loose end is mine: looking at the findings in the SARIF viewer and saying what I saw.

**Blog angle:** "know when to stop": after a run of small, shipped specs, a pause with a clean `main` and no open PRs is a fine place to stand.

**Later:** the last loose end is tied. In VS Code's SARIF Viewer, the demo scan's 8 findings showed up and each one opened its file at the line: Auditor's findings, read by Microsoft's tool, with nothing of ours in between. That's what a standard format buys.

## 2026-12-17: Findings in GitHub code scanning (spec 027)

The pause lasted about half an hour. I asked what was left in the backlog and picked the SARIF upload: the Action can now send its findings to GitHub code scanning, where each one becomes an alert on the lines it cites and closes itself once a later scan stops finding it.

The surprise came before any code: I'd expected a repository-settings change, and there wasn't one. A read-only API call on this public repo answered "no analysis found", not "not enabled", so code scanning was already there waiting. The only new permission is one line in the workflow.

The real design problem was paths. Our `report.sarif` gives paths relative to the scanned folder, which is what VS Code's viewer wants. GitHub reads them from the repository root, and the Action scans a subfolder. So there's a new command, `auditor sarif`, that writes a second copy with the folder prefixed, and refuses any prefix that could climb out of the repo.

Then a deflating discovery while writing the docs: the repo has no API key secret and no `audit` label, so the workflow I'd planned to demo after merging can't run at all. The README has said "not yet run live" since spec 010. I should have checked before writing "label a test PR" into the spec. The report offers a hand demo instead.

902 tests, one new pinned action (MIT), nothing stale, nothing live.

**Blog angle:** "check the ground before you plan the demo": I wrote a live-demo plan into an approved spec without checking that the repo could run it. One `gh secret list` would have caught it.

**Later:** the hand demo worked. I opened a draft pull request with the old three-for-two bug, scanned it locally (Haiku, 15 seconds, $0.003 estimated), wrote the SARIF with the new command, and posted it to GitHub's code scanning API. A minute later the pull request had an "Auditor" check with two annotations, sitting exactly on the two lines the PR changed: the bug, and the test that pinned the wrong answer. Two things surprised me. The extra token permission I'd struggled to grant turned out not to be needed for a public repo. And the check went red, because GitHub fails a pull request's check on any error-level alert. So an Auditor "high" finding can now block a merge, which is either exactly what you want or a reason to think twice before switching it on.

## 2026-12-17: Effort, not the model (spec 028)

The question had sat in the backlog since spec 008: Sonnet, the bigger model, missed two of invoicing's subtle bugs in every run, while the cheaper Haiku found them. One was `Math.Round` using banker's rounding when the README says halves round away from zero; the other was a test that can't fail because it computes its expected value with the code under test. Was that the model, or the effort setting? In 008 I'd run Sonnet at `medium` to match Haiku, but its default is `high`.

One label fix later (the comparison table couldn't tell the two efforts apart), I ran Sonnet at `high`, three times. It found all ten planted bugs in every run. Both written-rule misses went from 0 of 3 to 3 of 3, precision didn't move, and nothing it kept was invented. The batch took about three minutes and an estimated $0.63, against $0.43 at `medium`.

So the answer is effort, at least on this sample. It also takes some shine off the headline I'd been quoting, "the smaller model won two samples out of three": that was at equal, deliberately reduced effort. Haiku at `medium` still gets 0.93 for $0.04, but the fair next question is what Haiku does at `high`.

906 tests, 3 new recordings, $0.63 estimated (on my subscription, not charged).

**Blog angle:** "check the knob before blaming the model": a fair comparison held the effort equal, and in doing so hid what the bigger model could do at its own default.

## 2026-12-17: End of session

A day that was meant to be a pause and turned into three specs. 026 tidied the SARIF output. 027 put Auditor's findings into GitHub code scanning, and a hand demo left a pull request with an "Auditor" check marking the planted bug, which I'm keeping up as a live example. 028 answered a question that had sat in the backlog for a week: Sonnet's misses on invoicing were the effort setting, not the model. Total live spend: about $0.63 estimated, all on my subscription.

The thread through all three was checking before claiming. A validator note I'd summarised wrongly, a demo planned for a repo that couldn't run it, a token count I'd read per run when it was per cell, a break result written up before it was run. Each was caught before it reached `main`, but each time by a second look rather than the first.

**Blog angle:** "the second look": four small wrong claims in one day, all caught, none by the first draft. The habit that matters isn't being right first time; it's re-reading what you're about to commit against its source.

## 2026-12-18: The fair counterpart (spec 029)

Yesterday's result left an obvious hole. Sonnet only looked weaker on invoicing because I'd run it at `medium`, below its default. So what does Haiku do at `high`? If it jumped too, "the cheap model is the better buy" would survive; if Sonnet's gain was unique, the advice would change.

Three Haiku runs at `high`, about three minutes and an estimated $0.044. Recall went from 0.93 to 0.97. The only planted bug that moved was the test that can't fail, from 1 run in 3 to 2 in 3, which is the smallest change three runs can show. Haiku was already near its ceiling here; there wasn't much left to find. The one curiosity: at `high` it found the lost update on concurrent payments in two runs, a real defect that neither Haiku at `medium` nor Sonnet at `high` found at all.

So the per-bug arithmetic barely moves: Haiku at `high` costs about $0.0015 a bug found, Sonnet at `high` $0.021, roughly 14 times as much. Sonnet's extra buys reliability on the single hardest bug, and nothing else on this sample. The default stays Haiku at `medium`.

Both replayed baselines matched their committed numbers to the cent before I used them, which is now a habit rather than a check I remember to do.

909 tests, 3 new recordings, $0.044 estimated (on my subscription, not charged).

**Blog angle:** "effort isn't a free lunch for every model": the same knob that took Sonnet from 0.77 to 1.00 moved Haiku from 0.93 to 0.97, because Haiku had less headroom left. Turning effort up helps where the model was falling short of the task, not everywhere.

## 2026-12-18: Where the rules are implied (spec 030)

Two effort specs in, one sample left that mattered: rooms, where nothing is written down and the code's intent has to be inferred from other code. Haiku had scored 0.67 there at `medium`, Sonnet 0.87, and neither had ever found B10, a pair of search tests that run against an empty diary and so never exercise the overlap check.

Six runs, about seven minutes, $0.64 estimated. This time Haiku moved: 0.67 to 0.83, with both off-by-one bugs going from one run in three to all three. Sonnet went to 0.97 and found B10 in two runs out of three, after fifteen other runs on this sample had all missed it. Put next to yesterday's results it makes a tidy rule: each model gains most where it was weakest. Sonnet's weakness was written rules; Haiku's was implied ones.

The catch was precision. Haiku fell from 0.84 to 0.61, Sonnet from a perfect 1.00 to 0.73. Reading the findings one by one, most of the "false positives" were true. Eighteen were test gaps pointing at the planted bugs. Four were real defects nobody had put in the key: reminders that stop for everyone when one notification fails, bookings allowed on closed days, a waitlist that promotes a 30-person meeting into an 8-seat room (the hole I'd spotted myself in 015 and noted no run had found), and a join method that validates nothing. And Haiku's two "decoy hits" turned out to be a correct dead-code finding that happened to sit on the decoy's lines; the scorer matches decoys by location, not by what the finding says.

So the precision number is currently measuring the answer key as much as the model. That's the next spec: triage the new findings into the key, as I did in 015, before quoting rooms' precision anywhere.

915 tests, 6 new recordings, $0.64 estimated (on my subscription, not charged).

**Blog angle:** "the answer key is the thing under test too": a model that looks harder finds things the key-writer missed, and the precision metric punishes it for that. Every jump in recall in this project has eventually meant going back to the key.

## 2026-12-18: Going back to the key (spec 031)

The triage I'd promised myself. Three of 030's "false positives" were real defects, so each got a C# test that shows it happening: a 30-person waitlist entry promoted into an 8-seat room; a reminder run that throws on the first organiser it can't reach and never reminds the next; a room booked on Christmas Day while the search, correctly, offers nothing. Each test asserts the wrong behaviour, so it passes today and will fail the day someone fixes the bug.

Before re-scoring I wrote down which recordings should change and to what. Five, all from 030's `high` runs, and the regenerated numbers matched to the fourth decimal. Haiku's precision at `high` went from 0.61 to 0.70, Sonnet's from 0.73 to 0.76, and nobody's recall moved, which is the rule: an extra can only remove a penalty.

The more interesting result is what's left. Every remaining false positive in both `high` cells is either a test that lets a planted bug through, which the sample has on purpose, or Haiku's perfectly correct "this method is never called", scored as a trap because it happens to sit on the decoy's lines. Not one kept finding is wrong about the code. Precision on rooms now mostly measures how keen a model is to point out untested code.

I nearly widened one extra to catch a fourth report of the waitlist hole, cited a few lines lower in an old run. It would have been tidy, and it was also outside what I'd approved, so it went in the report as a question instead.

925 tests, no live runs, $0.

**Blog angle:** "write the prediction down first": predicting exactly which five recordings would move, and by how much, turned a re-score from "the numbers look better" into a check that could have failed.

## 2026-12-18: Flipping the default (spec 032)

Four specs of measuring, one line of code: Haiku now runs at `high` effort by default. Before writing the spec I flipped the default on a scratch copy and ran the suite to see what leaned on it. Exactly nine tests failed, all pinning `medium` in a header or a settings check, and nothing else in the code held the value. Knowing the blast radius before writing the plan made the plan short.

The catch was the eval. A plain `auditor eval` replays the recordings for the default settings, and loans had none at `high`. So, three more runs on loans: 0.90 recall against 0.87, for a tenth of a cent more. Like invoicing, the textbook sample barely moved. Haiku had already found almost everything it was going to find.

What it found, and didn't, was the interesting bit. Every Haiku run on loans, at either effort, misses B01, a fine that's a day short. One run this time reported the same bug from the other end: the overdue list and the fine disagree about the first late day. True, and arguably B01, but cited a few lines away from where the key looks, so it scored as a miss. That's the second "same defect, other side" case today, after the waitlist in rooms, and both now wait for one small key spec.

929 tests, 3 new recordings, $0.02 estimated. Today's live spend in all: about $0.70 estimated, on my subscription.

**Blog angle:** "measure, then change one line": four specs and about $0.70 of runs to justify a single default, and a scratch flip of that default to find the nine tests that cared before planning the change.

## 2026-12-18: The other side of the same bug (spec 033)

The last spec of the day was the smallest. Two findings had named a known defect from the far end. One was Haiku pointing at the overdue query rather than the fine. The other was Sonnet pointing at the waitlist's selection rather than its booking. The key had an `also` mechanism for exactly this since 018, so each got one extra line. I replayed every configuration first and found exactly two findings at those lines, predicted the two recordings and their numbers, and the re-score matched.

Unlike the extras in 015 and 031, this key change raised recall, and I was conscious of it: it's the one direction where "fixing the key" could look like flattering the model. The safeguards are dull and they're the point. It's one line each. It's the same defect, with the finding's own words quoted in the report. And it applies to every run of every model at once.

One break surprised me. I'd planned to prove the loader refuses an `also` that overlaps another bug, but my range also overlapped the entry's own lines, and a different rule caught it first. Right refusal, wrong reason; the narrower range showed the one I meant.

933 tests, no live runs.

**Blog angle:** "a break that passes for the wrong reason isn't a test": the overlap check refused my bad key, but not for the reason I was testing. Reading the error message, not just the exit code, is what told them apart.

## 2026-12-18: End of session

Six specs in a morning, all pulling on one thread: how hard should the model think? Yesterday showed that effort, not the model, explained Sonnet's misses on written rules. Today filled in the rest of the grid. Each model gains most from `high` where it was weakest at `medium`: Sonnet on invoicing's written rules, Haiku on rooms' implied ones. On textbook bugs, neither had much left to find. So Auditor now runs Haiku at `high` by default, for under a cent more a scan.

The bigger lesson was about the answer key. Every time recall went up, precision went down, and every time I read the "false positives" one by one, most were true: test gaps the sample has on purpose, three real defects nobody had planted, a correct dead-code finding sitting on a decoy's lines, and two findings that described a known bug from its far end. Three of today's six specs were fixes to the key rather than to the tool. Each was predicted before it was applied, and each prediction held exactly.

Total live spend: about $0.70 estimated, on my subscription.

**Blog angle:** "the benchmark is under test too": when a model gets better, the first thing it exposes is what the answer key missed. A measured project has to budget for going back to the key, and has to do it in the open: one line, one quote, one predicted number at a time.

## 2026-12-20: The last cell (spec 034)

One empty square was left in the effort grid: Sonnet at `high` on loans, the textbook sample. It was also the oddest result in the whole study. At `medium`, Sonnet scored 0.67 on the easiest code we have, below Haiku, and never once found a mutable default argument, which is about as textbook as Python bugs get.

Three runs at `high` for $0.36 estimated: 0.93 recall, precision still 1.00, and the mutable default and the check that can't fail found in every run. At `medium` it had stopped after nine turns. At `high` it took thirteen in every run and wrote twice as much. Same story as invoicing: the misses were the model not looking, not the model not knowing.

So the grid is full. At `high`, Sonnet is level with or ahead of Haiku on every sample. On loans that's level, at about 18 times the cost per bug found, which is why Haiku stays the default. The two models even miss different things: Sonnet finds the fine's off-by-one that Haiku never has, and Haiku catches the bare `except` every time.

The free checks did their job. Both baselines replayed to the penny before I used them, the snapshot diff was exactly the three new runs I predicted, and none of the 29 kept findings needed triage. I also caught myself writing that Sonnet at `medium` "found less than Haiku at `high` on every sample" for the README. It's false on rooms, where it's the other way round, so the sentence got narrower.

936 tests, 3 new recordings, $0.36 estimated.

**Blog angle:** "the easy sample was the hard one": the bigger model's worst score came on the simplest code, and the fix wasn't a better model but letting it think for four more turns.

## 2026-12-20: End of session

A short session with two halves. The first closed the effort study: one live batch, $0.36 estimated, and the grid is full. At `high`, Sonnet is level with or ahead of Haiku on every sample, and Haiku stays the default because "level" on textbook code costs about 18 times as much per bug.

The second half was about working differently. I want to set a goal running over approved specs and come back to pull requests, rather than steering each build. That only works if every decision is made before the build starts, so I had Claude sort the backlog into what can run unattended and what can't. Anything that costs money, touches secrets or repo settings, changes the findings schema or gives the agent a new kind of tool needs me in the loop. Five small specs didn't, and I approved them in one pass with every recommendation accepted: SARIF rule names and a pinned results grid, an HTML eval report, rebuilding old runs' reports, a re-anchor helper for answer keys, and a per-repo config file.

The config file was the interesting one to design. It lives in the repo being scanned, so on a pull request it's written by whoever opened the PR. The spec treats it as untrusted: it can lower the caps but never raise them, it can only name Haiku or Sonnet, and the GitHub Action ignores it altogether.

Two small catches. While drafting, I'd claimed README's results table had gone stale twice; a replay showed it hadn't, so the claim came out. And I merged #39 while the handoff was being written, so the first version described a pull request that no longer existed. That's the third time that's happened, which is why the handoff now checks for it.

Live spend this session: $0.36 estimated, on my subscription.

**Blog angle:** "decide first, then let it run": an unattended build is only as safe as the decisions written into its specs, so every open question got answered on paper before anything was built.
