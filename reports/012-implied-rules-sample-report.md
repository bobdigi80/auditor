# 012: Implied-rules sample (rooms, C#): report
Spec: `specs/012-implied-rules-sample.md`, approved 2026-12-09 (Q1–Q5: recommendations accepted). Built 2026-12-09 on `spec/012-implied-rules-sample`, PR #8.

## Summary
- **The sample:** `samples/rooms/`, meeting-room booking in C# on .NET 10.
  - About 590 lines of library code, plus 16 xUnit tests that pass with every bug in place.
  - **No rule is written down.** The README describes features only, and a test enforces that.
  - 10 planted bugs: 3 `textbook` controls and 7 `subtle`. Each subtle bug's key entry cites the in-repo evidence of intent: a name, a passing test or a sibling method.
  - 3 decoys, each using a bug's own pattern where it's correct.
- **Bug proofs:** `samples/<name>/proofs/` for rooms and invoicing, outside the agent's reach. There is one xUnit test per planted bug that asserts the wrong behaviour, or a skipped test with an `n/a:` reason. pytest checks every bug has one, and runs them.
- **The live baseline (approved):** three Haiku runs, estimated at $0.030 in total.
  - Recall **0.60**: textbook 0.67, **subtle 0.57**, against invoicing's 0.93.
  - Precision 0.62 against the key, and no decoys flagged.
  - That's the headroom 008 needed.
- **A second narrowing of the recorder's path guard,** approved during the build. The model's example `'C:/x'` was refused as a local path. A drive path now needs two segments.
- **Checks:** 435 tests pass locally (5 Windows symlink skips), plus ruff, ruff format and pyright strict. CI is green on Linux, with 433 passed and the proofs running rather than skipping. All 8 deliberate breaks were caught.

## Added
- `samples/rooms/repo/`:
  - `README.md` (features only), `Rooms.slnx`, `Directory.Build.props`, `global.json` and `.gitignore`;
  - `src/Rooms/`: models, database, repository, booking service, room search, recurrence, cancellation policy, waitlist, closures, reminder job, attachments, calendar sync and door sign;
  - `tests/Rooms.Tests/`.
- `samples/rooms/answer_key.toml`: B01 and B10 have `also` locations, and every subtle description says `Intent:`.
- `samples/rooms/proofs/` and `samples/invoicing/proofs/`: `*.Proofs.csproj`, `global.json` and `BugProofs.cs`.
  - Rooms: 9 proven, 1 `n/a` (B02).
  - Invoicing: 8 proven, 2 `n/a` (B02, B03).
- `tests/dotnet.py`: one `dotnet_test` helper (skip locally, fail under CI, telemetry off) and `build_leftovers`.
- `tests/test_sample_rooms.py`:
  - the key's shape;
  - `intent:` on every subtle non-test bug;
  - no rule words in `//` comments or the README;
  - LF endings across `repo/` and `proofs/`;
  - `dotnet test`.
- In `tests/test_samples.py`:
  - every C# sample has proofs;
  - every bug id has exactly one proof test;
  - skipped proofs give an `n/a:` reason;
  - the proofs pass;
  - `proofs/` is out of the agent's reach.
- `tests/recordings/rooms/`: three recordings, with scores pinned in `tests/snapshots/recordings.scores.json`.
- ADR-013. A row for spec 012 in the PLAN table.

## Changed
- `tests/test_sample_invoicing.py` uses the shared dotnet helper.
- `tests/test_eval.py`: three samples now.
- `.gitattributes`: `samples/rooms/**` is LF too.
- `src/auditor/evals/recordings.py`: drive paths need two segments (deviation 9).
- README, the architecture doc and PLAN. The backlog's implied-rules item is marked done.

## Deviations from spec
1. **B03 changed.** `throw ex;` is a compile error here: CA2200 fires under warnings-as-errors, and suppressing it would put `CA2200` in the build config, a giveaway. B03 is now a rethrow as a *new* `HttpRequestException` without the original as `InnerException`, which loses the stack trace and `HttpRequestError`. The category and difficulty are unchanged.
2. **B06 and D03 use `clock.GetLocalNow()`, not `DateTime.Now`.** The same call is wrong in the server's reminder job and right on the door screen, which is a tighter mirror. **D02 moved to `DoorSign.cs`,** whose greeting really does want `TimeOfDay.Hours`.
3. **Q4's `n/a` lives in the proofs, not the key.** A bug no test can observe has a `[Fact(Skip = "n/a: ...")]` named after its id. No key-schema change was needed, and invoicing's key is untouched, as Q3 required. The `n/a` bugs are rooms B02 (undisposed `HttpClient`) and invoicing B02 (`System.Random`) and B03 (undisposed connection and reader).
4. **The rule-word check reads whole-line `//` comments and the README.** It skips trailing comments and `/* */`, and the sample uses neither.
5. **The library is about 590 lines,** under the spec's 650–800. Each file does one job, and padding it would add surface for unplanted findings.
6. **One shared `tests/dotnet.py` helper** replaced the copy in the invoicing test. I also added a check that every C# sample has proofs.
7. **007's B01 check was right for the wrong reason.** Its payload, `' OR '1'='1`, only matched through `LIKE '%'`; the injected `'1'='1%'` is false. The committed proof uses `zzz' OR 1=1 OR name LIKE '`, and checks that a plain search for `zzz` finds nothing. B01 is a real injection; the old check just didn't show it.
8. **Rooms B03's proof connects to `127.0.0.1:1`** (loopback, refused) to get a real `HttpRequestException`. Nothing leaves the machine.
9. **The path guard was narrowed again** (approved 2026-12-09, mid-build).
   - Live run 3's explanation of path traversal said "`'/etc/x'` or `'C:/x'`", and the guard refused it as a local path.
   - A drive path now needs two segments (`C:\Users\x`, `c:/src/repo`). New tests pin `C:\Windows\System32` and escaped `C:\\Users\\...` as still refused, and the example as allowed.
   - As in 007, run 3's recording was rebuilt from its `messages.jsonl` through the real `from_messages`. Replay matches the live `eval.json` in every field of every run.
10. **pytest is slower:** about 26 seconds locally (from about 10) and 47 seconds in CI, because it builds and tests four .NET projects.

## Acceptance criteria
- [x] **The key loads** with 10 bugs (3 textbook, 7 subtle), 3 decoys and `language = "csharp"`, and every subtle bug cites `intent:`. Proved by `test_sample_rooms.py::test_the_key_has_three_textbook_and_seven_subtle_bugs_and_three_decoys` and `::test_every_subtle_bug_cites_its_evidence_of_intent`. B10 is exempt as a test gap.
- [x] **The shared checks pass for rooms.** Proved by `test_samples.py`, parametrised `[rooms]`: anchors, checker round-trip, reach (now including `proofs/`), give-aways and no BOM.
- [x] **No rule is written down.** Proved by `test_sample_rooms.py::test_no_rule_is_written_down`.
- [x] **The sample builds and its own tests pass, leaving nothing in `repo/`.** Proved by `test_sample_rooms.py::test_the_sample_builds_and_its_own_tests_pass`.
- [x] **Every planted bug is proven.** Proved by `test_samples.py::test_every_planted_bug_has_exactly_one_proof[invoicing|rooms]` and `::test_the_bug_proofs_pass[invoicing|rooms]`.
- [x] **A fixed bug fails its proof.** Deliberate breaks: fixing rooms B05 (`.Hours` to `.TotalHours`) and invoicing B09 both failed `test_the_bug_proofs_pass`.
- [x] **CI runs the proofs green.** PR #8: 433 passed, and the only skip is the Windows-only junction test.
- [x] **The baseline is committed.** Three rooms recordings, with scores pinned, and free replay matches live.
- [x] **All checks pass.** ruff, ruff format, pyright strict (0 errors) and pytest (435 passed), locally and in CI.

**Deliberate breaks:** all 8 were caught.
- fixing rooms B05;
- fixing invoicing B09;
- moving B07's anchor;
- "inclusive" written in a comment;
- "should never" written in the README;
- renaming one proof so B08 has none;
- a skip reason without `n/a:`;
- `Intent:` removed from B05's description.

## Review findings (REVIEW_CHECKLIST.md)
- **D1:** no new production types; the test helpers return typed values.
- **D2:** no new settings.
- **D6:** the samples take a `TimeProvider`, so proofs and tests control time without globals.
- **D7, S10:** no new packages. The NuGet packages are the ones approved and audited in 007 (`dotnet list package --vulnerable` was clean then).
- **S7:**
  - the guard change is narrower but still refuses deep drive paths, UNC paths, the sample root and the home folder, and tests pin both sides;
  - I grepped the rooms recordings for user names, home paths, `AppData` and session ids, and found none.
- **P2:** no test reaches a model. The one network touch is a refused loopback connection inside a sample proof.
- **P5:** the agent's tools are unchanged.
- **P6:** the sample was written from scratch for this project.
- **O2:** proof and dotnet failures include dotnet's full output.
- **Caught while building:** 007's B01 probe passed for the wrong reason (deviation 7). The new proofs exist to catch exactly that.

## Risks
- **B03, my "textbook" control, was missed in 3 of 3 runs.** Wrapping an exception without its inner one is a well-known mistake, but evidently not a loud one. I judged it `textbook` before any run and won't relabel it after seeing results. It means textbook recall here (0.67) mostly measures B03.
- **Precision against the key understates real precision again.** The unlisted findings are mostly real and unplanted:
  - the 20 MB limit is skipped for non-seekable streams;
  - `BookSeries` isn't atomic, so a clash partway through leaves a partial series;
  - room search only looks at bookings on the start day, so it misses slots that cross midnight;
  - test gaps I left on purpose.

  These belong on the "known extras" backlog item.
- **Three runs per sample is a small sample.** Subtle recall ranged from 0.43 to 0.71 across runs. 008 should read the per-bug "k of N" counts, not just the means.
- **The SDK's error wording and the path guard are still string heuristics.** Each failure so far was loud and caught by replay.

## Live run (approved and run 2026-12-09)
**The command:**
```
uv run auditor eval rooms --live --runs 3 --record
```
It ran on Haiku 5.5 at effort `medium`, through my Claude Code login, with no key variables set. It exited 1 because run 3's recording was refused (deviation 9).

**The summary (identical on free replay):**
```
rooms  3 runs (live, claude-haiku-5-5, medium)
  recall     0.60  (0.50-0.70)    precision  0.62  (0.56-0.70)
    textbook 0.67  (0.67-0.67)    3 bugs
    subtle   0.57  (0.43-0.71)    7 bugs
  decoys hit 0     invented dropped 1    category agreement 1.00
  tokens 355,567 in, 26,010 out   est. cost $0.0304 (estimate; no charge on a subscription)
```

**Per bug:**

| Bug | What | Difficulty | Found |
|---|---|---|---|
| B01 | path traversal | textbook | 3 of 3 |
| B02 | `HttpClient` per call | textbook | 3 of 3 |
| B03 | rethrow without inner exception | textbook | **0 of 3** |
| B04 | search uses `<=` against half-open `Overlaps` | subtle | 1 of 3 |
| B05 | `.Hours` against `FreeNoticeHours = 48` | subtle | 3 of 3 |
| B06 | local time into `...Utc` parameters | subtle | 3 of 3 |
| B07 | series loses its `lastDate` | subtle | 1 of 3 |
| B08 | `ChangeAttendees` skips the capacity check | subtle | 1 of 3 |
| B09 | waitlist promotes the newest | subtle | 3 of 3 |
| B10 | search tests only use an empty diary | subtle | **0 of 3** |

No decoy was flagged in any run. The mirrors (`<=` on whole days, `.Hours` on a time of day, local time on the door screen) all held.

**Reading it:** the implied bugs Haiku always found carry a strong local signal. A constant named 48 next to `.Hours`, `Utc` in a parameter name, and `OrderByDescending` next to a method ranking ascending all sit within a screen of the bug. The ones it mostly missed need a comparison across files or methods: `Overlaps` in `Models.cs` against `RoomSearch.cs`, `Series.Includes` against `Recurrence`, and `Book` against `ChangeAttendees`.

## Decisions needing approval
**Answered 2026-12-09: all recommendations accepted.**
- Deviations 1–10 are accepted.
- B03 stays `textbook`.
- The key stays strict, and the new real findings join the "known extras" backlog item.
- The rebuilt run 3 recording stays.
- Spec 008 is next, across all three samples.

1. **Deviations 1–10.** **Recommend accepting them all.** Deviation 9 (the guard) was approved mid-build and is listed here for the record.
2. **B03 stays `textbook`** despite 0 of 3. Options:
   - (a) keep the label, judged before any run, and note the miss;
   - (b) relabel it `subtle`.

   **Recommend (a).** Relabelling after the results is tuning to the run.
3. **The new real-but-unplanted findings.** Options:
   - (a) leave the key strict, and add these to the "known extras" backlog item as more examples;
   - (b) add them to the key.

   **Recommend (a)**, as decided for invoicing.
4. **Keep run 3's rebuilt recording** (replay proves it reproduces the live run), or re-record all three (about $0.03). **Recommend keeping it.**
5. **Next: spec 008** (Haiku vs Sonnet, with and without checker feedback) across all three samples. **Recommend starting it next.** Rooms now gives the comparison real room: subtle recall 0.57, and four bugs found 0 or 1 times in 3.

## How to see it working
```
uv run pytest tests/test_samples.py tests/test_sample_rooms.py -v
uv run auditor eval                       # free replay of all three samples
cd samples/rooms/proofs && dotnet test --artifacts-path %TEMP%\rooms-proofs   # the bug proofs
```

## Python notes
- **Regexes over source as a lightweight parser.** `PROOF_TEST` and `SKIPPED_PROOF` read C# test names and `Skip` reasons straight from `.cs` files, rather than running the test runner and parsing its output. It's the same trade as a Roslyn-free `Regex` scan in a .NET build task: good enough for a convention we control.
- **`re.findall` with groups** returns a list of the groups: tuples when there are several (`(reason, bug_id)`). It's like `Regex.Matches(...).Select(m => (m.Groups[1].Value, m.Groups[2].Value))`.
- **A non-test helper module in `tests/`** (`tests/dotnet.py`) is imported with `from .dotnet import ...`. pytest only collects `test_*.py`, so helpers can sit beside tests. It's like a shared `TestUtilities` class in the test project.
- **`pytest.fail` and `pytest.skip` inside a helper** end the calling test. They work by raising special exceptions, so a helper can decide the outcome. xUnit's closest equivalent is `Assert.Skip` (v3) or throwing `SkipException`.
- **Adjacent string literals** (`r"...a..." r"|...b..."`) are joined at compile time, so a long regex can be split over lines. C# needs `+` or a verbatim string for the same.
- **`str.casefold()`** is the Unicode-aware lowercase for comparisons. It's like `StringComparison.OrdinalIgnoreCase`, done by normalising the string instead.
