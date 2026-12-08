# Report: 006 The eval runner, `auditor eval`
Date: 2026-12-08

## Summary
The agent can now be measured. `auditor eval` scores the findings the checker kept against each sample's answer key and reports:
- recall, and precision against the key;
- decoys flagged and near misses;
- unlisted findings, listed for review;
- invented findings the checker dropped;
- category agreement;
- tokens, the estimated cost and time.

For N runs it gives the spread and, per bug, "found in k of N runs". Replaying recordings is the default, and it's free. Replay runs the real tools again and fails loudly if a recording is stale. CI replays every committed recording and pins its scores in a snapshot.

The matching rules are ADR-011. They take in all three points carried over from 005:
- a quote that overlaps a bug's lines is a hit, which fixes the B08 case;
- B06 can be found at its caller, through the new `also` locations in the key;
- several runs per setting.

There are 324 tests now (71 new). None starts Claude Code. Breaking the code on purpose 22 ways, all 22 were caught.

**What's left is the live recording run, which needs your approval:** three Haiku runs of `loans`. Until it happens, nothing is committed under `tests/recordings/`, and the pinned snapshot is empty.

## Added
- **`src/auditor/evals/score.py`:**
  - `score_run(check, key) -> RunScore` (ADR-011);
  - `summarise(key, runs) -> SampleSummary`;
  - `Outcome`, `ScoredFinding` and `Spread`.
- **`src/auditor/evals/recordings.py`:**
  - the `Recording` format (`RecordingMeta`; `TextEvent`, `ToolUseEvent` and `ToolResultEvent`; `RecordedResult`);
  - `from_messages` (scrubbed), `refuse_local_paths`, `save`, `load` and `recordings_for`;
  - `replay_query`, `agent_hash`, `RecordingError` and `RecordingStale`.
- **`src/auditor/evals/runner.py`:**
  - `run_eval(...)`;
  - `EvalResult`, `SampleEval`, `EvalRun` and `RunDone`;
  - `available_samples` and `EvalError`.
- **`reporting.py`:** `write_eval`, `eval_summary_lines` and `render_eval`.
- **`cli.py`: `auditor eval`.** Its options are shared with `scan` through `Annotated` aliases, alongside `_settings` and `_refuse_api_key`.
- **The answer key:** `Location`, and `PlantedBug.also`. `locations` now lists every place an entry can be reported, and the overlap rule covers `also` ranges.
- **`samples/loans/answer_key.toml`:** B06 gains `also = [{ lines = [64, 65], anchor = "renew(conn, loan_id, today)" }]`, approved in this spec (Q2).
- **Tests:**
  - `tests/test_score.py` (28): every matching rule and metric, plus the two 005 findings word for word;
  - `tests/test_recordings.py` (17): scrubbing, refusing local paths, round trips, faithful replay, staleness;
  - `tests/test_eval.py` (15): live and replay through the CLI, exit codes, the key guard, the runner;
  - `tests/test_committed_recordings.py`: replays every committed recording, checks it for local paths, and pins its scores;
  - new `also` cases in `tests/test_answer_key.py` (2 tests and 6 rejection cases), and the loans integrity tests now cover `also` anchors.
- **`tests/snapshots/recordings.scores.json`:** `{}` until the live run.
- **ADR-011:** the matching rules.

## Changed
- **`agent/run.py`:**
  - `duration_s` now comes from the SDK's `ResultMessage.duration_ms`, falling back to our own clock when there's no result (deviation 1);
  - `REJECTED_INPUT` and `result_text` are now public, because replay needs them.
- **`checker.py`:** a public `evidence_line_count`, so the eval counts a quote's lines exactly as the checker matches them. No checker rule changes.
- **`reporting.run_folder`** takes a folder name instead of a repo path, so `scan` and `eval` share it.
- **Docs:**
  - `docs/APPLICATION_ARCHITECTURE.md`: the components, the eval data flow, the AnswerKey model and a new "Eval" section;
  - `README.md`: a new "Measure it" section, and the sample's `also`;
  - `CLAUDE.md`: the eval commands, with the live one marked "ask me first".

## Deviations from spec
1. **`run_scan` takes its duration from the SDK** (005 code). Without this, every replay would report a duration of about 0 seconds, and "replay reproduces the totals" would fail on time. The live value barely changes: it's the SDK's own wall time for the same run.
2. **Two extra options, `--samples-dir` and `--recordings-dir`,** with defaults `samples` and `tests/recordings`. The tests need them to replay recordings written to a temporary folder. They also let an eval run from outside the repo root.
3. **Duplicates apply to bugs only.** A second finding at the same decoy counts as a second decoy outcome (a false positive), not as a duplicate. The spec defined duplicates only for planted bugs. Flagging a decoy twice is making the same mistake twice. `decoys_hit` still lists each decoy once.
4. **The pinned replay test has no hand-made recording before the live run.** The spec's test plan suggested committing a scripted recording in the meantime. I didn't: a fake file in `tests/recordings/loans/` would be picked up by `auditor eval` as if it were real. Replay of scripted recordings is covered in `tests/test_recordings.py` and `tests/test_eval.py`, using temporary folders. The snapshot test runs from day one; it pins `{}` until the live run.
5. **Recordings keep the API's tool-use ids** (`toolu_…`). Replay needs them to pair each call with its result. They're random per call, and not session or account identifiers.

## Acceptance criteria
- [x] **Matching follows ADR-011.**
  - The span starts at `matched_line`: `test_the_span_starts_where_the_checker_found_the_quote`.
  - Overlap is a hit, including a quote that starts above the range: `test_a_quote_starting_above_the_range_but_running_into_it_is_a_hit` and `test_the_005_b08_finding_is_a_hit`.
  - `also` locations count: `test_an_also_location_is_a_hit` and `test_the_005_b06_finding_at_the_caller_is_a_hit`.
  - Duplicates: `test_a_second_finding_at_a_bug_is_a_duplicate`.
  - Decoys: `test_a_decoy`.
  - Near misses, including the edges of the window: `test_near_misses_are_within_three_lines_of_a_bug` (7 cases) and `test_a_near_miss_names_the_nearest_bug`.
  - The tie and larger-overlap rules: `test_a_span_over_two_entries_goes_to_the_larger_overlap`.
  - Category is recorded, not required: `test_category_is_recorded_not_required`.
- [x] **The metrics:** `test_recall_and_precision`, `test_nothing_kept`, `test_checker_drops_are_counted_by_reason`, `test_a_summary_over_runs` and `test_a_summary_with_no_costs`. On the real key: `test_quoting_every_bug_anchor_scores_full_marks` and `test_quoting_every_decoy_hits_every_decoy`.
- [x] **`also` in the key:**
  - `test_a_bug_may_have_also_locations` and `test_entries_without_also_have_one_location`;
  - 6 rejection cases: on a decoy, inverted, a multi-line anchor, overlapping its own range, overlapping another entry, and no anchor;
  - `B06-also1` in both loans integrity tests.
- [x] **Recordings are safe:** `test_a_recording_round_trips_through_a_file`, `test_the_scrub_drops_everything_replay_doesnt_need`, `test_a_recording_with_a_local_path_is_refused` (5 cases) and `test_urls_are_not_mistaken_for_paths`.
- [x] **Replay reproduces the run:** `test_replay_reproduces_the_run` checks the kept and dropped findings, status, turns, usage, cost, tool calls, errors, rejections and duration. `test_replay_of_a_capped_run` covers a run that hit the turn cap.
- [x] **Stale recordings fail:** `test_a_changed_agent_is_stale`, `test_a_changed_tool_output_is_stale`, `test_a_result_without_its_call_is_stale` and `test_the_agent_hash_covers_the_prompts_and_tools`. Through the CLI, `test_a_stale_recording_exits_1_naming_it`.
- [x] **`auditor eval` with fakes:**
  - live: `test_a_live_eval_scores_each_run_and_records_it`, `test_the_summary_and_report` and `test_live_json_output`;
  - replay: `test_a_replay_gives_the_live_numbers_without_the_agent`, which also shows replay ignores a set key and never calls the agent;
  - exit 1: `test_a_replay_with_no_recordings_exits_1`, `test_a_replay_only_uses_recordings_of_that_model`, `test_an_sdk_error_exits_1` and `test_an_unknown_sample_exits_1`;
  - `--record` without `--live` exits 2: `test_record_needs_live`;
  - the key guard stops `--live`: `test_a_set_key_stops_a_live_eval`.
- [ ] **The committed recordings are scored in CI.** The test and snapshot exist, but they're empty until the live run.
- [x] **No test starts Claude Code.** The 005 `no_real_model` guard is still on, and the replay tests use an agent that fails if it's ever called.
- [x] **The docs:** ADR-011 (which also records the `also` extension of ADR-009), the architecture doc, the README and CLAUDE.md.
- [x] **All checks pass locally:** ruff check, ruff format --check, pyright strict (0 errors) and pytest (324 passed, 6 skipped: the 5 Windows symlink tests, plus the per-recording path check, which has nothing to check yet). CI runs on the PR.
- [ ] **The live recording run is reported.** It's waiting for approval.

## Review findings
Checked against `REVIEW_CHECKLIST.md`:
- **Breaking it on purpose: 22 mutations, all 22 caught.** They covered:
  - the span (one line only, or starting from the cited line), duplicates, tie-breaking and the window edge;
  - which outcomes count as false positives, category agreement, ignoring `also`, the set of "invented" drops, and how empty runs average;
  - `also` missing from `locations`, and `also` overlaps allowed;
  - the hash not checked, or ignoring the system prompt; tool outputs not checked; no path check on save; rejected calls re-run;
  - no live progress; `--record` without `--live`; the key guard off; eval always exiting 0;
  - evidence counted as one line.
- **My own mistakes, caught while building:**
  - The first runner only reported progress after a whole sample had finished, not after each run. I spotted it in review, and fixed it before any test pinned it.
  - The first scorer passed a dict of shared fields with pyright suppressions on every line; it's now a small typed helper.
  - Twice, heredoc escaping broke generated test code. The handoff's gotcha stands.
- **P2:** no test reaches the SDK. Replay tests use a `refuse_agent` stand-in that fails the test if it's called.
- **P3:** only checker-kept findings are scored. The checker still validates and verifies everything first.
- **P4, O1:** each run's tokens, estimated cost, turns and duration go into `eval.json`, and the summary sums them, labelled as an estimate.
- **S7, O2:**
  - recordings drop system messages (the absolute `cwd`, skill and connector lists), rate-limit events, thinking, and session and message ids;
  - saving refuses drive-letter, UNC, home-directory and sample-root paths;
  - every committed recording is re-checked in CI;
  - gitleaks still runs on each commit.
- **D1, D3, D6:** everything returns frozen pydantic models. `run_eval` takes the `QueryFn`; replay is just another `QueryFn`.
- **D5:** a set key stops `--live`. Replay ignores it, because no model is called.
- **D7:** no new dependencies.
- **P6:** the recordings are of our own sample.

## Risks
- **Rejection detection still relies on a string,** "Input validation error" (spec 005). Replay uses it too, to know the handler didn't run live. If the SDK's wording changes, a rejected call would be re-run on replay and show up as stale. That's loud, not silent.
- **Any edit to a sample makes its recordings stale,** even one far from the lines the agent read, because replay re-runs every tool call. The spec accepted this. Re-recording is three live runs, with approval.
- **The local-path check is a pattern match.** It could refuse a recording whose code legitimately contains something like `C:/`. That fails safe: nothing is written, and the problem is reported.
- **A tiny sample.** One hit moves recall by 0.10. Read the "k of N" table rather than the means.
- **Precision against the key is strict.** A real but unplanted problem counts as a false positive until I approve adding it to the key. `eval.md` lists every unlisted finding, so they're easy to review.

## Live run (waiting for approval)
**The command:**
```
uv run auditor eval loans --live --runs 3 --record
```
It runs on Haiku 5.5 at effort `medium`, with no key variables set (the guard checks).

**The cost:** no money. From the 005 runs, I expect about $0.006 per run on the SDK's estimate, so about $0.02 and 1.5 minutes for all three. That's a small slice of a Pro usage window.

**Afterwards:**
- commit the three recordings under `tests/recordings/loans/`, after checking them;
- regenerate `tests/snapshots/recordings.scores.json`;
- report the per-run and aggregate numbers, the "k of N" table, and every unlisted finding for your review.

## Decisions needing approval
1. **Deviations 1–5.** **Recommend accepting them all.** Deviation 1 is the only one that changes 005 code, and it's what makes replayed totals faithful.
2. **The live recording run above.**

## How to see it working
```
uv run pytest tests/test_score.py tests/test_recordings.py tests/test_eval.py -v
uv run auditor eval                 # replay: reports "No recordings" until the live run, exit 1
uv run auditor eval --help
```

## Python notes
- **Discriminated unions:** `Annotated[TextEvent | ToolUseEvent | ToolResultEvent, Field(discriminator="kind")]`. pydantic reads `kind` and builds the right class. It's like System.Text.Json's `[JsonPolymorphic]` with `[JsonDerivedType(typeof(TextEvent), "text")]`.
- **`model_copy(update={...})`** makes a changed copy of a frozen model. It's C#'s `record with { AgentHash = "..." }`, used in the tests to make a recording stale.
- **The walrus operator,** `while (path := folder / f"...-{n}.json").exists():`, assigns and tests in one expression. C# has no direct equivalent; the nearest is `while (File.Exists(path = ...))`.
- **`collections.Counter`** again, with `.update()` to merge counts across runs. It's like summing `Dictionary<Outcome, int>` values with LINQ, but built in.
- **Raising from an async generator.** `replay_query` raises `RecordingStale` partway through the stream. It surfaces at the `async for` in `run_scan`, and because it isn't a `ClaudeSDKError`, it reaches the runner. That's like throwing from inside an `IAsyncEnumerable` iterator: the exception arrives at the `await foreach`.
- **`importlib.metadata.version("claude-agent-sdk")`** reads an installed package's version at run time. It's like `typeof(X).Assembly.GetName().Version`.
- **`hashlib.sha256(text.encode()).hexdigest()`** is like `Convert.ToHexString(SHA256.HashData(bytes))`. `json.dumps(..., sort_keys=True)` makes the hash input stable.
- **Annotated option aliases,** `ModelOption = Annotated[str, typer.Option(help=...)]`, are defined once and used by both commands. It's like a shared `Option<string>` instance in System.CommandLine.
- **Closures in loops (ruff B023).** A function defined inside a loop sees the loop variable's *latest* value, not the value when it was defined. It only matters if the function runs later. The runner's `announce` runs at once, so a `noqa` explains that. C# changed `foreach` in version 5 to capture per iteration; Python never did.
- **`Path.rglob("*.json")`** walks recursively, like `Directory.EnumerateFiles(dir, "*.json", SearchOption.AllDirectories)`.
