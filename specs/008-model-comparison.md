# 008: Model and checker-feedback comparison
Status: Built (2026-12-09). Approved 2026-12-09. Q1–Q5: recommendations accepted (3 runs per cell on all three samples; one feedback round; Sonnet at medium effort; `auditor compare` as a tested command; feedback stays opt-in).

## Goal
Measure two changes against the Haiku baseline on all three samples (loans, invoicing, rooms):
- **A bigger model:** Sonnet 5.5 instead of Haiku 5.5.
- **Checker feedback:** when the agent reports, the checker's verdict goes straight back to it, and it gets one chance to correct quotes the checker couldn't find.

The result is a table, model × feedback × sample, of recall (overall and by difficulty), precision, decoys, invented findings dropped, per-bug "k of N", turns and estimated cost. Every run is recorded, so CI replays the whole comparison for free.

## Scope
- **Checker feedback as a scan option,** off by default: `--checker-feedback` on `auditor scan` and `auditor eval`.
- **Recordings that know their configuration.** Replay picks recordings by model, effort and feedback. The existing nine Haiku recordings stay valid unchanged.
- **`auditor compare`:** reads several `eval.json` files and writes one Markdown comparison table, with no model calls.
- **The comparison itself:** 27 live runs, in three batches, each approved at the time (see "Live use and cost"). Recorded and committed, with scores pinned.
- **A report** that reads the numbers: per bug, per difficulty and per sample, not just means.

## Out of scope
- Prompt rewording, other effort levels, Opus, and any change to the checker's matching rules (ADR-008) or the eval's scoring (ADR-011).
- Making feedback the default. That's a decision for after the numbers (see Q5).
- A hand-written Messages API loop (still in the PLAN backlog).

## Design

### Checker feedback (`AuditTools`, `ScanSettings`)
- `ScanSettings.checker_feedback: bool = False`.
- **When off, nothing changes:** the same tool descriptions, prompts, handler output and `agent_hash`. That's pinned by a test asserting today's hash.
- **When on, the `report_findings` handler runs `checker.check(root, raw)` on the reported list.**
  - **Everything kept:** it replies as today ("Recorded N findings. You're done; stop now.").
  - **Anything dropped, on the first report only:** it replies with one line per dropped finding: its index, title, reason and the checker's `detail`. The detail already says where else in the file the quote appears, if anywhere (spec 003, built for this). The reply ends: "Kept K of N. You may call report_findings once more with the complete, corrected list; the last call counts."
  - **The second report:** always accepted, with the plain reply. That bounds feedback to one round, so a run can't loop.
- **The `report_findings` description gains one sentence in feedback mode,** saying the checker will reply. The prompts are unchanged.
- `agent_hash(root, checker_feedback=...)` fingerprints the definitions the run actually used, so feedback recordings have their own hash.
- `ScanResult` gains:
  - `checker_feedback: bool`;
  - `feedback_given: bool`, whether a feedback reply was sent;
  - `dropped_before_feedback: int`, how many the checker dropped from the first report.

  The final `check` is still computed on the last report, as today.

### Recordings and replay
- `RecordingMeta.checker_feedback: bool = False`. The default keeps every existing recording valid without rewriting it.
- `recordings_for(sample, model, effort, checker_feedback)` filters on all three.
- Replay re-runs `report_findings` through the real handler, which now includes the checker, so a feedback recording proves the checker still gives the same verdict. A checker change makes it stale, which is the point.
- File names gain `-fb` in feedback mode: `claude-sonnet-5-5-fb-<stamp>-<n>.json`.

### CLI
- `auditor scan PATH [--checker-feedback]` and `auditor eval [SAMPLES] [--model ...] [--checker-feedback] [--live --runs N --record]`.
- `auditor compare EVAL_JSON...`:
  - **Output:** one Markdown table, printed and written to `--out` (default `runs/<stamp>-compare.md`). It has a row per configuration and sample: model, feedback, recall (mean, low–high, textbook, subtle), precision, decoys, invented dropped, turns, tokens and estimated cost.
  - **Per-bug grid:** a second table with bugs as rows and configurations as columns, giving "k of N".
  - **Inputs:** `eval.json` from replay or live runs alike. It never calls a model.
- **The default `--max-budget` stays $0.50.** The Sonnet batches pass `--max-budget 1.50` (see the cost section). If a Sonnet run hits the cap, the run reports `budget_cap`, as it does today.

### Comparison plan
Four configurations: {Haiku, Sonnet} × {no feedback, feedback}. Each runs 3 times on each of the 3 samples.

| Batch | Configuration | New runs | Status |
|---|---|---|---|
| 0 | Haiku, no feedback | 0 (9 recorded already) | done (004–012) |
| 1 | Haiku, feedback | 9 | live, approval at the time |
| 2 | Sonnet, no feedback | 9 | live, approval at the time |
| 3 | Sonnet, feedback | 9 | live, approval at the time |

The batches run in separate sittings, so the Sonnet runs are spread across usage windows. After each batch: commit its recordings, pin their scores, and check that free replay matches live.

### Reading the results (what the report must answer)
1. **Does Sonnet find the cross-file bugs Haiku misses on rooms?** B04, B07 and B08 were found 1 of 3; B03 and B10 0 of 3. Is subtle recall above 0.57?
2. **Does Sonnet flag decoys or invent more?** Precision, decoys and invented drops, read alongside the unlisted findings (most so far are real extras).
3. **What does feedback recover?** Dropped findings before feedback against after, and whether feedback ever turns a drop into a *hit* or only into an unlisted finding. Spec 006's B10 wrong-file drop was the motivating case.
4. **What does each gain cost?** Estimated cost and turns per hit, per configuration.
5. **Is any difference bigger than run-to-run noise?** With 3 runs, say so plainly when it isn't. Per-bug "k of N" across 9 runs per configuration is the most honest view.

### ADR-014
"Checker feedback is an opt-in, single-round reply from the checker". It records the bounded round, why the default stays off until measured, and that the feedback mode has its own fingerprint and recordings.

## New dependencies needing approval
None.

| Package | Version | Licence | Why |
|---|---|---|---|
| (none) | | | |

## Live use and cost
These are the SDK's **estimates**. On the Pro subscription they're a share of usage allowance, not a charge. Prices are from the Claude API reference: Haiku 5.5 is $0.10/$0.50 per million tokens in and out, and Sonnet 5.5 is $2/$10, so Sonnet is **20×** Haiku per token.
- **Batch 1 (Haiku, feedback): 9 runs.** Haiku runs have cost about $0.010–0.013 each; feedback may add a turn or two. **About $0.10–0.15.**
- **Batch 2 (Sonnet, no feedback): 9 runs.**
  - The same token counts at Sonnet's prices give about $0.20–0.27 a run. Sonnet may read more or less than Haiku, so I'm allowing **$0.15–0.45 a run, about $1.50–4.00 for the batch**.
  - Each run is capped at `--max-budget 1.50`, so no single run can exceed that.
- **Batch 3 (Sonnet, feedback): 9 runs.** About the same as batch 2, plus a little for the feedback round: **about $1.50–4.50**.
- **Total: about $3–9 estimated.** Sonnet counts much more heavily against the Pro usage limits than Haiku. I'll run each batch in its own sitting, ask for approval before each, and stop a batch if a usage-limit message appears.

## Acceptance criteria
- [ ] **Feedback off changes nothing:** the same `agent_hash` as today (pinned), the same tool output, and every committed recording replays and scores as pinned.
- [ ] **Feedback on, all kept:** the plain "Recorded N findings" reply.
- [ ] **Feedback on, something dropped:** the first report gets one line per drop (index, title, reason, detail) and the invitation; a second report is accepted plainly; a third is never prompted for. Tested with the fake agent and the real checker.
- [ ] **Feedback is recorded:** `ScanResult` has `checker_feedback`, `feedback_given` and `dropped_before_feedback`, and the scan report and eval summary show them.
- [ ] **Recordings separate by configuration:** `recordings_for` filters on model, effort and feedback; old recordings load as `checker_feedback = false`; a feedback recording replays through the real checker.
- [ ] **`auditor compare`** builds both tables from two or more `eval.json` files. Its tests use small hand-made inputs.
- [ ] **The comparison is committed:** batches 1–3 recorded, with scores pinned, and free replay matches live for every batch.
- [ ] **The report answers questions 1–5,** with the compare tables and per-bug grids for all three samples.
- [ ] **All checks pass.** ruff, ruff format, pyright strict and pytest, locally and in CI.

## Test plan
- `tests/agent/test_tools.py`: the feedback handler's three cases (all kept; drops on the first report; the second report), and the description in each mode.
- `tests/agent/test_run.py`: `ScanResult`'s feedback fields, through `FakeQuery` and the real checker.
- `tests/test_recordings.py`: meta defaults, filtering, the file-name suffix, feedback replay, and the agent hash in each mode (off is pinned).
- `tests/test_compare.py`: the tables from small `EvalResult` fixtures.
- `tests/test_committed_recordings.py`: every new recording replays and scores as pinned.
- Deliberate breaks before the report:
  - send feedback when nothing was dropped;
  - allow a second feedback round;
  - drop the feedback flag from the meta;
  - change the hash in off mode.
- No model in any test.

## Risks and open questions
1. **Q1: How many runs?** Options:
   - (a) 3 per configuration per sample, as written: 27 new runs, about $3–9 estimated;
   - (b) Sonnet on rooms and invoicing only (skip loans, where Haiku is near its ceiling on textbook bugs): 21 new runs, about $2.50–7;
   - (c) 5 runs per cell for less noise: 45 new runs.

   **Recommend (a).** Loans keeps the comparison complete across languages. With 3 runs, I'll report spreads and k-of-N rather than claim small differences.
2. **Q2: Feedback rounds.** Options:
   - (a) one round, then accept;
   - (b) up to two rounds.

   **Recommend (a).** It's bounded and easy to reason about, and a second round mostly teaches the model to game the quote.
3. **Q3: Effort for Sonnet.** Options:
   - (a) `medium`, the same as the Haiku baseline;
   - (b) Sonnet's own default, `high`.

   **Recommend (a).** One variable at a time. A Sonnet effort sweep can be a later spec.
4. **Q4: `auditor compare` as a command, or a script for the report only?** Options:
   - (a) a small CLI command with tests;
   - (b) a one-off script.

   **Recommend (a).** The portfolio write-up and any future model will want the same table, and it's about 100 lines.
5. **Q5: Make feedback the default if it helps?** Options:
   - (a) not in this spec: recommend it in the report, and change it in a later spec with its own re-recording;
   - (b) flip it here.

   **Recommend (a).** Flipping the default changes the default fingerprint and makes every baseline recording stale.
6. **Risk: feedback may teach the model to fix quotes rather than findings.** The checker still verifies every final finding, so nothing unverified gets through. The report will say whether recovered findings became hits or just unlisted ones.
7. **Risk: Sonnet may hit the usage limits partway through a batch.** The runner records each run as it finishes, so a partial batch still leaves usable recordings. I'll finish the batch in a later sitting rather than raise anything.
8. **Risk: small samples.** 3 runs per cell can't separate a 0.1 difference from noise. The report will lead with per-bug k-of-N and say where differences are within the run-to-run spread.
