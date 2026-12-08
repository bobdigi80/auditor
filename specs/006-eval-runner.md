# 006: The eval runner, `auditor eval`
Status: Built (2026-12-08); see reports/006-eval-runner-report.md. Approved 2026-12-08. Q1–Q7: recommendations accepted (location-only hits with category agreement reported, `also` for B06, unlisted count against precision, duplicates neutral, 3 runs, stale recordings fail, own scrubbed format).

## Goal
Measure the agent against the sample repos and their answer keys.

`auditor eval` runs the agent on each sample, or replays recorded runs. It scores the findings the checker kept against the key and reports:
- recall and precision;
- decoys hit;
- invented findings the checker dropped;
- tokens, the estimated cost and time.

Each setting gets several runs, because one run is an anecdote: spec 005's two identical runs found a different 7 of the 10 bugs.

Replays are free and deterministic, so CI scores the committed recordings on every push (ADR-006).

This spec also writes down the **matching rules** (ADR-011). As with the checker's rules in ADR-008, every number the eval produces depends on them.

## Scope
- **`src/auditor/evals/score.py`:** match one scan's kept findings to an answer key, and compute that run's metrics.
- **`src/auditor/evals/recordings.py`:** the recording format, saving a live run as a scrubbed recording, and replaying one as a `QueryFn`.
- **`src/auditor/evals/runner.py`:** `run_eval(...)`, which takes one or more samples, N runs each, live or replayed, and aggregates the results.
- **Eval rendering in `reporting.py`:** `eval.json` and `eval.md`.
- **`auditor eval`,** the CLI command.
- **An answer-key change:** an optional alternative location for a planted bug (`also`), used for B06 (Q2). The loader, the integrity tests and ADR-009's consequences are updated to match.
- **The first committed recordings:** three live Haiku runs of `samples/loans`, after approval.
- **ADR-011:** the matching rules.

## Out of scope
- Model or prompt comparisons (008). This spec makes them possible with `--model`, `--effort` and `--runs`, but it doesn't run them.
- Telling the model why the checker dropped a finding (008).
- The C# sample (007).
- Changing the checker's rules (ADR-008) or the findings schema.
- Extending the loans key with real problems the agent finds that aren't planted. Those are listed for me to review (Q3), and adding any of them to a key needs its own approval.

## Design

### Matching a finding to the key (ADR-011)
The input is one scan's `CheckResult.kept`, so every finding has already been verified. Each kept finding gets one outcome.

**1. Its span.** A finding's span runs from `matched_line` to `matched_line + n - 1`, where `n` is the number of lines in its evidence (trailing blank lines ignored). The span starts at `matched_line`, where the checker actually found the quote, not at the line the model cited.

**2. Its location in the key.** A finding is **at** an entry when:
- the file is the same (repo-relative POSIX, compared exactly); and
- its span overlaps the entry's line range, or any of the entry's `also` ranges (Q2).

This is the 005 decision: the B08 finding quoted the `return` on line 103 through the dead lines 104–105, so its span overlaps the key's 104–105 and it's a hit.

**3. If it's at more than one entry,** it goes to the entry with the most overlapping lines. A tie goes to the entry that starts first. Entries never overlap each other (ADR-009), so this only happens with long quotes.

**4. The outcome:**

| Outcome | When | Counts as |
|---|---|---|
| `hit` | at a planted bug, and the first finding there | true positive |
| `duplicate` | at a planted bug that an earlier finding in the same run already hit | neither (Q4) |
| `decoy` | at a decoy | false positive |
| `near_miss` | at no entry, but within `WINDOW` (3) lines of a planted bug's range or `also` range in the same file | false positive, reported separately |
| `unlisted` | anything else | false positive, listed for review (Q3) |

"Earlier" means earlier in the order the model reported its findings.

**5. Category is recorded, not required (Q1).** A hit whose category differs from the key's still counts as a hit. The run also reports **category agreement**: hits with the key's category, out of all hits.

**Per-run metrics:**
- `recall` = bugs hit / bugs in the key.
- `precision` = hits / (hits + decoy + near_miss + unlisted). It's `None` when nothing was kept, shown as "n/a".
- `category_agreement`.
- **Checker drops, by reason**, from `CheckResult.dropped`. `evidence_not_found`, `line_out_of_range` and `file_rejected` together are "invented or misquoted findings dropped"; `invalid` and `duplicate` are reported on their own.
- From the `ScanResult`: status, turns, tokens, estimated cost, duration, tool calls and report rejections.

**Across N runs of one sample and setting:**
- mean, minimum and maximum recall and precision;
- **per bug:** found in k of N runs;
- **per decoy:** flagged in k of N runs;
- total tokens and estimated cost, and the mean duration;
- runs by status.

A run that doesn't complete (a cap, `no_report`, a refusal or an error) is still scored on whatever the checker kept. Its status is shown beside its numbers, so a capped run's low recall isn't mistaken for a bad model.

### The answer-key change: `also` (Q2)
A planted bug may list alternative locations where reporting it is just as correct, each with its own anchor:
```toml
[[bug]]
id = "B06"
file = "loans/lending.py"
lines = [47, 48]
anchor = "except LoanNotFound:"
also = [{ lines = [64, 65], anchor = "renew(conn, loan_id, today)" }]
...
```
- **The rules for `also`:**
  - each one is in the same file as its bug;
  - each is validated like the main range: start ≤ end, and a one-line anchor on its first line;
  - the overlap rule (ADR-009) covers them: no `also` range may overlap another entry or its `also` ranges.
- **Only bugs have `also`;** decoys don't.
- **For B06,** lines 64–65 are the caller ignoring `renew`'s `None` and counting the loan anyway. The key's own description of B06 already names this. Both 005 runs reported it there.
- **The integrity tests in `tests/test_sample_loans.py`** cover `also` anchors: each is on the first line of its range, and the checker keeps a quote of it.

### Recordings (`recordings.py`)
A **recording** is one live scan, saved so it can be replayed exactly. It's our own small, scrubbed JSON format, not the raw `messages.jsonl` (Q7).

`Recording` is a frozen pydantic model with:
- **`meta`:**
  - sample, model, effort and caps;
  - `recorded_at` (UTC);
  - the versions of auditor, `claude-agent-sdk` and Claude Code (from the init message);
  - **`agent_hash`:** a SHA-256 of the system prompt, the user prompt, and every tool's name, description and input schema.
- **`events`, in order:**
  - `text`: assistant text;
  - `tool_use`: id, short tool name and input;
  - `tool_result`: id, `is_error` and text.
- **`result`:**
  - subtype, `num_turns`, `duration_ms`, `is_error`, `stop_reason`;
  - `usage`, `total_cost_usd` and `errors`.

**Scrubbing,** when a live run is saved:
- **Dropped entirely:**
  - `SystemMessage`s (the init message has the absolute `cwd`, session id, and tool, skill, plugin and connector lists);
  - `RateLimitEvent`s;
  - thinking blocks;
  - session ids and uuids.
- **Kept:** only the fields listed above.
- **Refused:** a recording is not written if any string in it contains an absolute path. That means a drive letter, a UNC path, the user's home directory, or the sample's absolute path.

gitleaks still checks every commit.

**Replay** (`replay_query(recording) -> QueryFn`):
1. Yields the recorded text and tool calls as SDK `AssistantMessage`s.
2. For each tool call, **runs our real handler again** against the sample, which is in the repo, and checks its output against the recorded result. If they differ, the recording is **stale**: the sample or the tool formats changed since it was made.
3. Yields the recorded result as a `ResultMessage`.

Because the handlers really run, `report_findings` sets `tools.reported` exactly as it did live. The rest of `run_scan` then works unchanged: checker, statuses and totals.

**Stale recordings fail (Q6).** A replay stops with `RecordingStale` in two cases:
- the recording's `agent_hash` doesn't match the current prompts and tools;
- a tool's output differs from the recording.

`auditor eval` reports the stale recording and exits 1, and so the CI test fails. The fix is to re-record, which is a live run and needs my approval. ADR-006 already says recordings must be refreshed when the prompt or tools change; this makes that impossible to forget.

**Where they live:** `tests/recordings/<sample>/<model>-<UTC yyyymmdd-HHMM>-<n>.json`. A live eval with `--record` writes them there. They show up in `git status` and are reviewed, like any change, before they're committed.

### The runner (`runner.py`)
`run_eval(samples, settings, *, mode, runs, record, query=...) -> EvalResult`:
- **`mode="replay"`** (the default) scores every recording under `tests/recordings/<sample>/` whose `meta` matches the requested model and effort. `runs` is ignored. If there are no matching recordings, the sample shows "no recordings" and the command exits 1.
- **`mode="live"`** runs `run_scan` N times per sample, one after another. With `record=True`, it saves each run as a recording.
- **`EvalResult`** is a frozen pydantic model: the settings, the mode, and per sample, each run's `ScanResult` and `RunScore`, plus the `SampleSummary` aggregate.

### CLI: `auditor eval`
```
auditor eval [SAMPLE ...] [--live] [--runs 3] [--record]
             [--model haiku|sonnet|<id>] [--effort low|medium|high]
             [--max-turns 40] [--max-budget 0.50] [--out runs] [--json]
             [--allow-api-key]
```
- **`SAMPLE`** is a sample name under `samples/` (for example `loans`). The default is every sample that has an `answer_key.toml`.
- **Replay is the default,** and it's free. `--live` runs the agent: that uses my Claude usage, so it needs my approval under CLAUDE.md, and the API-key guard from 005 applies. `--record` is only allowed with `--live`.
- **Progress:** one line per run on stderr, such as `loans run 2/3 ... completed, recall 0.70, precision 0.88`.
- **Summary,** per sample:
  ```
  loans  3 runs (replay, claude-haiku-5-5, medium)
    recall     0.73  (0.70-0.80)    precision  0.92  (0.88-1.00)
    decoys hit 0     invented dropped 1    category agreement 0.86
    tokens 131,500 in, 13,700 out   est. cost $0.0180 (estimate; no charge on a subscription)
  ```
- **Writes `runs/<UTC yyyymmdd-HHMM>-eval/`:**
  - `eval.json` (the `EvalResult`);
  - `eval.md`, with per-sample summaries, the per-bug "found in k of N" table, and every near miss and unlisted finding (file, line, title) for review;
  - for live runs, each run's scan files in `<sample>-<n>/`.
- **Exit codes:**
  - 0 when every run is scored;
  - 1 for an error: an unknown sample, no recordings, a stale recording, an invalid key, an SDK error or a set API key.

  Low scores aren't an error. The CI test pins the replayed numbers instead.

### Testing seams
- `score.py` is pure: kept findings plus a key in, scores out. No I/O.
- `run_eval` takes a `query` the same way `run_scan` does. Live-mode tests pass a `FakeQuery`; replay mode uses `replay_query`.
- The 005 guard (`no_real_model`) stays on for every test.

## New dependencies needing approval
None. `hashlib` and `json` are in the standard library, and pydantic and anyio are already here.

## Live use and cost
**What:** three runs of one command, after approval:
```
uv run auditor eval loans --live --runs 3 --record
```
It runs on Haiku 5.5 at effort `medium`, through my logged-in Claude Code, with no key variables set. This makes the first committed recordings.

**Cost:** **no money.** Each 005 run used about 44,000 input tokens (mostly cached) and 4,600 output, with an SDK estimate of $0.005–0.007. Three runs are about $0.02 notional and about 1.5 minutes, a small slice of a Pro usage window.

**Later:** re-recording after any prompt or tool change is another three runs, each needing approval.

## Acceptance criteria
- [ ] **Matching follows ADR-011,** with a test for each rule:
  - the span runs from `matched_line` over the evidence's lines;
  - overlap with a range or an `also` range is a hit (including B08 quoted from line 103);
  - a second finding at a bug is a `duplicate`;
  - decoys, near misses (within 3 lines) and unlisted findings get their own outcomes;
  - a finding at two entries goes to the larger overlap, and a tie to the earlier entry;
  - a category mismatch is still a hit, and lowers category agreement.
- [ ] **The metrics are right on hand-built cases:**
  - recall and precision, including `None` when nothing was kept;
  - category agreement;
  - checker drops by reason;
  - the N-run aggregates (mean, minimum, maximum, and per-bug and per-decoy "k of N").
- [ ] **`also` works in the key:**
  - the loader accepts it on bugs and rejects it on decoys;
  - it rejects an inverted range, a multi-line anchor, and an overlap with another entry;
  - B06 has `also = [64, 65]`;
  - the loans integrity tests check `also` anchors.
- [ ] **Recordings are safe:**
  - a recording made from a scripted run round-trips through JSON;
  - it contains no `SystemMessage` data, session id, uuid, thinking block or absolute path;
  - a recording with an absolute path in it is refused.
- [ ] **Replay reproduces the run:** the same kept findings, status and totals as the scripted run it was made from.
- [ ] **Stale recordings fail.** A changed `agent_hash`, or a tool output that no longer matches, raises `RecordingStale`, and `auditor eval` exits 1 naming the file.
- [ ] **`auditor eval` with fakes:**
  - in replay and live modes, it writes `eval.json` (parses back into an `EvalResult`) and `eval.md`;
  - it prints the summary, with the cost marked as an estimate;
  - it exits with 0 or 1 as above;
  - `--record` without `--live` is a usage error;
  - the API-key guard stops `--live`.
- [ ] **The committed recordings are scored in CI.** A test replays every recording under `tests/recordings/` and pins its recall, precision and outcomes, so any change to scoring or matching shows up as a diff.
- [ ] **No test starts Claude Code** (the 005 guard).
- [ ] **The docs are updated:**
  - ADR-011, plus ADR-009's consequence about `also`;
  - the architecture doc (evals and recordings);
  - the README (`auditor eval`);
  - PLAN "Later / maybe" if anything new comes up.
- [ ] **All checks pass:** ruff, ruff format, pyright strict and pytest, locally and in CI.
- [ ] **The live recording run is reported,** after approval: the per-run and aggregate numbers, per-bug "k of N", and every unlisted finding for my review.

## Test plan
- **`score.py` unit tests** on hand-built `CheckResult`s against a small hand-written key, with one test per matching rule and per metric. Then the same against the real loans key, using findings quoting each bug's anchor (recall 1.0) and each decoy's (decoy hits).
- **Key loader tests** for `also`, added to `tests/test_answer_key.py`'s rejection cases.
- **Recording tests:**
  - build a recording from a `FakeQuery` run, then save, load and replay it;
  - make it stale by editing the hash, and by editing a recorded tool result;
  - scrub a message list that contains a `SystemMessage`, a `RateLimitEvent` and a thinking block.
- **Runner and CLI tests** with `FakeQuery` (live mode) and recordings written to `tmp_path` (replay mode).
- **One pinned test over `tests/recordings/`.** Until the live run, it covers a hand-made recording of a scripted run; the real ones replace it.
- **Proving the tests:** break the code on purpose, as in 003–005.

## Risks and open questions
1. **Q1: Does a hit need the right category?** Options: (a) location only, with category agreement reported separately; (b) location and category. **Recommend (a).** Category is a judgement call: in 005 the B06 finding was filed as `bug`, not `error_handling`, and it described the problem correctly. Recall should measure finding the problem. Agreement shows whether the model classifies well.
2. **Q2: B06 found at its caller.** Options:
   - (a) add `also` alternative locations to the key format, and give B06 `also = [64, 65]`;
   - (b) leave it as a miss;
   - (c) widen B06's range to cover lines 47–65. That would also cover the rest of `renew` (lines 49–59), so a finding about any unrelated problem in there would count as a B06 hit.

   **Recommend (a).** The key's own description of B06 already names `renew_all`, and both 005 runs reported it there. This changes the loans key after spec 004 was built, so it needs your approval in this spec (CLAUDE.md).
3. **Q3: Findings that match nothing in the key.** Options:
   - (a) count them as false positives, and list them in `eval.md` for me to review;
   - (b) leave them out of precision.

   **Recommend (a).** It's strict and honest: precision is "against the key". A real, unplanted problem would make the sample's key incomplete, and fixing that is an approved key change, not a scoring exception. Neither 005 run had one.
4. **Q4: Several findings at one bug.** Options:
   - (a) the first is the hit, and the others are `duplicate`s, counted in neither precision nor recall, but reported;
   - (b) count the extras as false positives.

   **Recommend (a).** Saying the same true thing twice is noise, not a false claim. The checker already drops exact duplicates (same file, line and category).
5. **Q5: How many runs.** The default `--runs` is 3 for live runs. Replay scores whatever recordings match. **Recommend 3.** It's enough to show variance at about $0.02 notional, and 008 can raise it.
6. **Q6: Stale recordings.** Options:
   - (a) fail: exit 1, and the CI test fails;
   - (b) warn and score anyway.

   **Recommend (a).** A recording made with a different prompt measures a different agent. The cost is a re-record (three live runs, with approval) after any prompt or tool change.
7. **Q7: The recording format.** Options:
   - (a) our own small, scrubbed JSON;
   - (b) the raw `messages.jsonl`, scrubbed.

   **Recommend (a).** The raw stream carries the init message (paths, my skill and connector lists), thinking blocks and session ids. It would also change shape with every SDK release. Our format holds only what replay needs.
8. **Risk: a tiny sample.** Ten bugs means one hit moves recall by 0.10. "k of N" per bug is more telling than the means. The C# sample (007) adds bugs.
9. **Risk: replay re-runs the tools.** That's deliberate, because it catches drift between the sample and its recordings. It does mean editing a sample makes its recordings stale even when the edit is elsewhere in the file. That cost is accepted.
10. **Risk: near misses are false positives.** A near miss within 3 lines is probably the right problem with a loose quote. Counting it against precision is strict, but `eval.md` lists every near miss, so the evidence for loosening the rule builds up. Changing it would need a new ADR.
