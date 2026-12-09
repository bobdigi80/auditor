# 007: C# planted-bug sample (invoicing): report
Spec: `specs/007-csharp-sample.md`, approved 2026-12-09 (Q1–Q5: recommendations accepted). Built 2026-12-09 on `spec/007-csharp-sample`, PR #7.

## Summary
- **The sample:** `samples/invoicing/`, a C# invoicing service on .NET 10.
  - About 680 lines of library code on SQLite, plus 27 xUnit v3 tests that pass with every bug in place.
  - 10 planted bugs: 5 `textbook` and 5 `subtle`. The subtle ones break billing rules that the sample's README states.
  - 3 decoys.
- **`difficulty` on planted bugs.** The eval reports recall per difficulty. The loans bugs are all marked `textbook`.
- **The sample checks now run for every sample.** C#-specific checks build the sample and run its own tests with `dotnet test`. CI installs the .NET SDK.
- **The live baseline (approved).** Three Haiku runs, estimated at $0.034 in total:
  - recall 0.97, with textbook 1.00 and subtle 0.93;
  - precision 0.79 against the key;
  - no decoys flagged and no invented findings.
- **The live run exposed two latent bugs in 005/006 code,** both now fixed with tests:
  - the SDK has a second wording for rejected tool input, which went uncounted live and broke replay;
  - the recorder's UNC-path guard flagged escaped C# strings.
- **Checks:** 384 tests pass locally (5 symlink and junction skips on Windows), plus ruff, ruff format and pyright strict. CI is green on Linux, where the dotnet test runs rather than skips. All 8 deliberate breaks were caught.

## Added
- `samples/invoicing/repo/`, the code the agent scans:
  - `README.md` with the billing rules;
  - `Invoicing.slnx`, `Directory.Build.props` (net10.0, nullable, warnings as errors), `global.json` (opts into Microsoft Testing Platform) and `.gitignore`;
  - `src/Invoicing/`: models, database, two repositories, pricing, payment terms, payments, the invoice service, payment links, reminders and CSV export;
  - `tests/Invoicing.Tests/`: pricing, payment terms and payment service tests, and an in-memory test database.
- `samples/invoicing/answer_key.toml`: 10 bugs (B02 and B05 have `also` locations) and 3 decoys.
- `PlantedBug.difficulty` and `Difficulty` (`textbook`, `subtle`); `AnswerKey.difficulties`; the validation rule that a key marks every bug or none.
- `SampleSummary.recall_by_difficulty`, a `DifficultyRecall` per difficulty. In the CLI summary that's a line per difficulty, and in `eval.md` a Difficulty column.
- `tests/test_samples.py`: the shared checks, parametrised over every sample with a key:
  - anchors on the first line of each range;
  - the checker round-trip;
  - the key out of reach, now also checking that no entry's description can be grepped from the repo;
  - no give-away words;
  - no BOM.
- `tests/test_sample_invoicing.py`: the key's shape (5 textbook and 5 subtle bugs, the category counts), LF endings, and `dotnet test` passing with no `bin/` or `obj/` left behind.
- `.gitattributes`: `samples/invoicing/** text eol=lf`.
- CI: `actions/setup-dotnet` v6.1.0 (MIT), pinned by SHA, with `dotnet-version: 10.0.x`.
- `tests/recordings/invoicing/`: three recordings. Their scores are in `tests/snapshots/recordings.scores.json`.
- ADR-012. Two PLAN backlog items (stripping BOMs in the tools; a NuGet cache in CI).

## Changed
- `samples/loans/answer_key.toml`: `difficulty = "textbook"` on every bug (Q3). Ranges, anchors and scores are unchanged.
- `tests/test_sample_loans.py` now holds only what's particular to loans. The shared checks moved to `test_samples.py`.
- `tests/test_eval.py`: the assertions about the CLI's sample list and output now expect two samples and the textbook line.
- `src/auditor/agent/run.py`: `REJECTED_INPUT` is now a tuple of the SDK's two wordings, behind `rejected_input(text)`. Both the scan's rejection count and replay use it.
- `src/auditor/evals/recordings.py`: the UNC part of the local-path guard now needs a host and a share (`\\host\share`). A bare `\\` no longer counts.
- README, the architecture doc, PLAN and CLAUDE.md (a .NET note).

## Deviations from spec
1. **B06 was redesigned.** The spec's version, a percentage discount applied after VAT instead of before, isn't actually a bug: a percentage gives the same total either way, apart from rounding. B06 is now a fixed-amount discount on the standard-rated lines, with VAT worked out on the undiscounted net. A probe confirmed that a £10 discount on £100 charges £20.00 VAT instead of £18.00.
2. **B07 needed a reduced VAT rate.** At 20%, a penny amount times the rate can never land on a half-penny, so banker's rounding never shows. Lines now carry a rate (standard 20%, reduced 5% or zero). The probe confirmed reduced-rate VAT on £10.10 comes out at £0.50 instead of £0.51.
3. **Two NuGet packages fewer.** xUnit v3 4.x runs on Microsoft Testing Platform (MTP), and the .NET 10 SDK refuses the VSTest bridge, so `global.json` opts in to MTP. That made `xunit.runner.visualstudio` and `Microsoft.NET.Test.Sdk` unnecessary. The sample now references only `Microsoft.Data.Sqlite` 10.0.15 and `xunit.v3` 4.0.3. Their transitive packages are Microsoft's MTP packages, under MIT.
4. **Shared checks are a parametrised test module, not a helper module.** `test_samples.py` runs over every sample automatically. The key-reach check now greps every entry's description, which is stronger than loans' two fixed phrases. The no-BOM check covers all samples.
5. **A key marks difficulty on every bug or none.** This wasn't in the spec. It stops a half-marked key silently leaving bugs out of the per-difficulty recall, and it's what makes the "unset difficulty on one bug" break fail.
6. **The loans eval output isn't unchanged.** The spec said it would be, but Q3 marked every loans bug `textbook`, so the loans summary gains a `textbook` line and `eval.md` a Difficulty column. The scores themselves are unchanged.
7. **`.gitattributes` added.** With `core.autocrlf=true`, a fresh Windows clone would check the sample out as CRLF and fail its LF test. A test worktree confirmed all 23 files stay LF.
8. **Two fixes to 005/006 code,** both found by the live run, both test-first:
   - **The SDK's second rejection wording.** When a `report_findings` call isn't valid JSON, the SDK says `InputValidationError`, not `Input validation error`. Live run 3 therefore counted 0 report rejections instead of 1, and replay re-ran a call the handler never saw. This is risk 1 from the 006 report coming true. It failed loudly, as predicted.
   - **The recorder's UNC check.** `\\[^\\\s]` matched any double backslash. The SDK's error text echoed the model's escaped C# evidence (`$\"SELECT`), so run 3's recording was refused.
9. **Run 3's recording was rebuilt, not recorded live.** The run was fine; only saving it was refused.
   - I rebuilt the SDK messages from the run's own `messages.jsonl` and passed them through the real `from_messages` and `save`. `recorded_at` is the run's actual end time. The script is in the session scratchpad, not the repo.
   - Replaying all three recordings matches the live `eval.json` run for run: identical scores, and identical results except run 3's `report_rejections`, which is now the corrected 1. That saved one live re-run; the alternative is in decision 3.
10. **Package versions:** I pinned versions at least four weeks old rather than the newest. `Microsoft.Data.Sqlite` is 10.0.15, not 11.x, which is for .NET 11.
11. **Telemetry:** the dotnet test subprocess also sets `TESTINGPLATFORM_TELEMETRY_OPTOUT=1`. MTP pulls in a telemetry package.

## Acceptance criteria
- [x] **The key loads** with 10 bugs (5 textbook, 5 subtle), 3 decoys and `language = "csharp"`. Proved by `test_sample_invoicing.py::test_the_key_has_five_textbook_and_five_subtle_bugs_and_three_decoys`.
- [x] **`difficulty` validates.** Proved by:
  - `test_answer_key.py::test_difficulty_is_optional`;
  - `::test_a_key_may_mark_every_bug_with_a_difficulty`;
  - the invalid-key cases "unknown difficulty", "wrong-case difficulty" and "difficulty on some bugs only".

  The loans key still loads (`test_sample_loans.py`).
- [x] **The shared checks pass for both samples.** Proved by `test_samples.py`: anchors, checker round-trip, out of reach, give-aways and no BOM, each parametrised per sample. No overlaps is enforced by the loader.
- [x] **The loans assertions are unchanged.** The same checks run from `test_samples.py`. The reach check is stricter (deviation 4).
- [x] **No BOM, LF only.** Proved by `test_samples.py::test_no_file_starts_with_a_byte_order_mark[invoicing]` and `test_sample_invoicing.py::test_the_sample_has_lf_line_endings`.
- [x] **The sample builds and its own tests pass, with nothing left in `repo/`.** Proved by `test_sample_invoicing.py::test_the_sample_builds_and_its_own_tests_pass`. It skips without dotnet and fails under `CI`.
- [x] **The eval reports difficulty only when the key uses it.** Proved by:
  - `test_score.py::test_recall_by_difficulty`;
  - `::test_without_difficulty_there_is_no_split`;
  - `::test_an_unmarked_key_reports_as_before`;
  - `::test_a_marked_key_reports_recall_by_difficulty`;
  - `test_eval.py::test_the_summary_and_report`.

  Loans gains a line; see deviation 6.
- [x] **CI installs .NET and runs the dotnet test green.** In PR #7's CI, the only skip is the Windows-only junction test.
- [x] **The baseline is committed.** Three recordings, with scores pinned. `test_committed_recordings.py` replays them, and free replay matches the live numbers (deviation 9).
- [x] **All checks pass.** ruff, ruff format, pyright strict (0 errors) and pytest (384 passed), locally and in CI.

**Deliberate breaks:** all 8 were caught.
- moving an anchor line;
- adding a BOM;
- CRLF in one file;
- making a sample test fail;
- breaking the C# build;
- `TODO` in a comment;
- removing `difficulty` from one bug;
- copying a key description into the repo.

## Review findings (REVIEW_CHECKLIST.md)
- **D1:** `DifficultyRecall` is a typed model, not a tuple.
- **D2:** no new settings.
- **D3:** no new seams needed. The rejection wording lives in one helper used by both the scan and replay.
- **D7:** every new dependency is permissive.
  - NuGet: Microsoft.Data.Sqlite (MIT), SQLitePCLRaw (Apache-2.0), xunit.v3 (Apache-2.0), and the transitive MTP and ApplicationInsights packages (MIT).
  - CI: setup-dotnet (MIT).
- **S10:** `dotnet list package --vulnerable --include-transitive` reports no vulnerable packages in either project. A future advisory warns rather than breaking the build (`WarningsNotAsErrors` NU1901–NU1904).
- **S7, P6:** the sample was written from scratch for this project. I grepped the recordings for user names, home paths, session ids and UUIDs and found none; the recorder's guard ran on each.
- **S7, and the guard change:** the guard is narrower but still refuses drive paths, real UNC paths (tests include `\\fileserver\c$\data` and `\\192.168.1.5\builds`), the sample's absolute path and the home directory.
- **P2:** no test reaches a model. The pytest subprocess runs `dotnet`, not Claude, with telemetry off.
- **P5:** the agent's tools are unchanged.
- **O2:** the sample-test failure message includes dotnet's full output.
- **A catch of my own, during review:** running `dotnet list package` restored into `obj/` inside the sample. That's the very thing the test guards against. I removed the folders, and CLAUDE.md now says to build with `--artifacts-path`.

## Risks
- **The "subtle" bugs weren't subtle for Haiku.** Subtle recall was 0.93, with every subtle bug found in at least 2 of 3 runs. The README states every rule the code breaks, so the model only had to compare code with text. That's realistic for well-documented code and generous compared with most legacy code. See decision 5.
- **Precision against the key understates real precision.** Of the 8 non-hits, most are real problems I didn't plant:
  - `OverflowException` on `NET99999999999` escapes the `FormatException` catch;
  - payments are applied read-then-write, so two concurrent payments can lose one;
  - the sample's tests leave out December, a settling part payment and VAT after a discount, which I left out on purpose.

  See decision 4.
- **The SDK's error wording is still a string match,** now on two strings. A third wording would fail loudly on replay, as this one did.
- **The C# test adds about 5–10 seconds locally and about 30 seconds in CI,** including restore. The backlog has a NuGet cache item.
- **`dotnet` must be on PATH** for the full suite locally. Without it the test skips; CI enforces it.

## Live run (approved and run 2026-12-09)
**The command:**
```
uv run auditor eval invoicing --live --runs 3 --record
```
It ran on Haiku 5.5 at effort `medium`, through my Claude Code login, with no key variables set. It exited 1 because run 3's recording was refused (deviations 8 and 9).

**The summary (identical on free replay):**
```
invoicing  3 runs (live, claude-haiku-5-5, medium)
  recall     0.97  (0.90-1.00)    precision  0.79  (0.71-0.83)
    textbook 1.00  (1.00-1.00)    5 bugs
    subtle   0.93  (0.80-1.00)    5 bugs
  decoys hit 0     invented dropped 0    category agreement 1.00
  tokens 311,085 in, 29,375 out   est. cost $0.0341 (estimate; no charge on a subscription)
```

**The runs:**

| Run | Recall | Precision | Hits | Near | Unlisted | Report rejections | Turns | Est. cost |
|---|---|---|---|---|---|---|---|---|
| 1 | 0.90 | 0.82 | 9 | 1 | 1 | 0 | 19 | $0.0105 |
| 2 | 1.00 | 0.83 | 10 | 1 | 1 | 1 | 20 | $0.0102 |
| 3 | 1.00 | 0.71 | 10 | 0 | 4 | 1 (live said 0) | 20 | $0.0133 |

**Per bug:** every bug was found in 3 of 3 runs, except B10 (the test that can't fail), found in 2 of 3. No decoy was flagged in any run. The connection factory, D02, sits beside the real leak and wasn't flagged once.

**Compared with loans:** loans' recall was 0.83 with precision 1.00. This sample has more code but found more bugs, with more off-key findings. It used about 104k input tokens a run against loans' 36k.

## Decisions needing approval
**Answered 2026-12-09: all recommendations accepted.**
- Deviations 1–11 are accepted.
- Both 005/006 fixes are accepted, including the narrower local-path guard.
- The rebuilt run 3 recording stays.
- The key stays strict, and "known extras" is on the backlog.
- "Subtle" stays as defined, and the implied-rules sample is on the backlog.
1. **Deviations 1–11.** **Recommend accepting them all.** 1 and 2 make the planted bugs real; the spec's versions weren't. 3 removes two dependencies. 7 prevents a Windows-only test failure.
2. **The two fixes to 005/006 code (deviation 8).** One narrows a privacy guard, so it needs your eye. **Recommend accepting.** Real UNC paths are still refused, with tests; the old pattern would refuse almost any C# recording.
3. **The rebuilt run 3 recording (deviation 9).** Options:
   - (a) keep it: replay proves it reproduces the live run;
   - (b) re-record all three: about $0.035 estimated, and the numbers would change, because it's a new sample of runs.

   **Recommend (a).**
4. **The real but unplanted findings.** Options:
   - (a) leave the key as written before any run, so precision stays a strict lower bound, and add a backlog item for "known extras": real problems found after the fact that count neither way;
   - (b) add the overflow and lost-update problems to the key now, as bugs.

   **Recommend (a).** Changing the key after seeing results is tuning the benchmark to the run. The extras are listed in `eval.md` either way.
5. **What "subtle" means for 008.** Options:
   - (a) keep this sample as it is: it measures "does the code follow the written rules?";
   - (b) also add to the backlog a sample whose rules are only implied by names, tests and call sites, never written down.

   **Recommend (a) now, plus the backlog item in (b).** It's the closer match to legacy code, and the likelier place for Haiku and Sonnet to differ.

## How to see it working
```
uv run pytest tests/test_samples.py tests/test_sample_invoicing.py -v
uv run auditor eval                     # free replay of both samples
cd samples/invoicing/repo && dotnet test --artifacts-path %TEMP%\inv   # the sample's own tests
```

## Python notes
- **`StrEnum`** (`class Difficulty(StrEnum)`) members are real strings: `Difficulty.SUBTLE == "subtle"`, and pydantic validates TOML strings straight into it. It's like a C# `enum` with a `[JsonStringEnumConverter]` that also *is* its string value.
- **Generated test cases with `pytest.param(..., id=...)`.** `test_samples.py` builds its parameter list by looping over every sample's key at import time, with readable ids such as `invoicing-B02-also1`. That's xUnit's `[MemberData]` returning `TheoryData`, with a display name per row.
- **`Counter(...) == {...}`.** A `Counter` is a `dict` subclass, so it compares equal to a plain dict of counts. That's what makes the category assertion one line. In C# you'd `GroupBy` then compare dictionaries.
- **Merging dicts with `{**os.environ, "KEY": "1"}`** builds a new environment for the subprocess without touching ours. It's like `new Dictionary<string, string>(env) { ["KEY"] = "1" }` passed to `ProcessStartInfo.Environment`.
- **`shutil.which("dotnet")`** finds an executable on PATH, or gives `None`. It's like `where.exe`, and there's no single BCL call for it.
- **Relative imports between test modules** (`from .test_samples import text_files`) work because `tests/` is a package (it has `__init__.py`). It's like referencing a helper class in the same test project.
- **`model_copy(update=...)` on a frozen model** made marked variants of a test key without writing TOML. Note that it skips validation, which suits a test but not production code. It's C#'s `with` expression, minus the validation attributes.
- **A typed tuple constant behind a predicate** (`REJECTED_INPUT: tuple[str, ...]` plus `rejected_input(text)`) keeps "what counts as rejected" in one place. It's the Python version of a `static readonly string[]` with a helper method.
