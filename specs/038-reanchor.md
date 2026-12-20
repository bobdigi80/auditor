# 038: A re-anchor helper for answer keys
Status: Approved (2026-12-20). All open questions: recommendations accepted.

## Goal
Every answer-key entry names a line range and an `anchor`, a one-line quote of the range's first line. When a sample's code is edited, the ranges go stale and `test_each_anchor_is_on_the_first_line_of_its_range` fails, but it doesn't say where each anchor has gone. Add `auditor anchors`, which checks every place in a sample's key and proposes updated line ranges. It never edits a key: changing an answer key after its spec is built needs my approval (CLAUDE.md), so the helper only reports.

## Scope
1. **`auditor anchors [SAMPLE...]`** (all samples by default). For each place in each key (every bug, decoy and extra, and each of their `also` places), it reports one of:
   - `ok`: the anchor is on the range's first line;
   - `moved`: the anchor is no longer there but occurs exactly once in the file; it proposes the range shifted by the same number of lines (`lines = [81, 81]` → `[83, 83]`, `+2`);
   - `ambiguous`: it occurs more than once; it lists the candidate lines, nearest first, and proposes none;
   - `missing`: it's nowhere in the file, or the file is gone.
2. **Output:** a table per sample in the terminal, and with `--toml`, a ready-to-paste `lines = [a, b]` line for each `moved` place, labelled with the entry id. Exit code 0 when every place is `ok`, 1 when any isn't, and 2 for a key that won't load.
3. A note in the architecture's samples section and README's "Adding a sample" (or the nearest section) on using it after editing a sample. PLAN (backlog item done), the journal.

## Out of scope
- Writing to any answer key, and any `--fix` mode (see Q1).
- Proposing new anchors, or checking that a moved range still covers the bug. Only a person can judge that; the proposal is a starting point.
- C# proofs: they test behaviour, not line numbers, so they don't go stale when lines move.

## Design
- A new module, `src/auditor/evals/anchors.py`: `check_anchors(key: AnswerKey, root: RepoRoot) -> list[AnchorCheck]`, where `AnchorCheck` is a frozen dataclass holding the entry id, the place's file, the old range, the status and, for `moved`, the new range, or for `ambiguous`, the candidate lines.
- It uses the same comparison as the test that fails: `checker.normalise(anchor) in normalise(line)`. That way `ok` here always agrees with the test.
- Files are read through `RepoRoot` and `load_text_lines`, like every other read of a sample (the `test_no_module_reads_a_file_directly` rule).
- A shifted range keeps its length. If the shifted end runs past the file's last line, the place is reported as `missing` with the reason "the range no longer fits in the file", not proposed.
- The CLI command uses `available_samples` and `sample_paths` to find each key, and `load_answer_key` to load it.

## New dependencies needing approval
None.

| Package | Version | Licence | Why |
|---|---|---|---|
| (none) | | | |

## Live API use and cost
None.

## Acceptance criteria
- [ ] On the committed samples, `auditor anchors` reports every place `ok` and exits 0. A test asserts this, so it agrees with `test_samples.py`.
- [ ] On a copy of loans in `tmp_path` with 2 lines inserted above B01, B01 is `moved` with `[83, 83]` (`+2`), and its `also` place at line 90 is `moved` to 92. Places above the insertion stay `ok`. Exit code 1.
- [ ] An anchor duplicated in its file is `ambiguous`, with both candidate lines, nearest first, and no proposal.
- [ ] An anchor deleted from its file, or a deleted file, is `missing`. A shift past the end of the file is `missing` with its reason.
- [ ] `--toml` prints one `lines = [a, b]` line per `moved` place, labelled with the entry id.
- [ ] No key file is written: the test compares the key's bytes before and after.
- [ ] A broken key exits 2 with the loader's message.
- [ ] ruff, ruff format, pyright strict and the full pytest run pass.

## Test plan
Tests first for `check_anchors` over small keys and files built in `tmp_path`, then the CLI on a copied sample. Deliberate breaks:
1. compare anchors without `normalise`: the "every committed place is ok" test fails, which shows the two comparisons are tied;
2. drop the `also` places from the walk: the moved-`also` test fails.

## Risks and open questions
- **Q1: report only, or a `--fix` that rewrites the key?** (a) Report only; (b) `--fix` writes `moved` ranges into the TOML. **Recommend (a).** A key change after a spec is built needs approval, so the change should be a reviewed diff a person makes. Writing TOML in place while keeping its comments would also need a new package (`tomlkit`, MIT).
- **Q2: a CLI command, or a script under `scripts/`?** (a) `auditor anchors`; (b) a dev script. **Recommend (a).** It reuses the CLI's sample discovery, and `auditor --help` lists it, so it's found. It reads only the samples, so it's harmless in the installed tool.
- **Risk: a moved range that no longer covers the bug.** For example, an insertion inside a multi-line range. The output says "proposal: check the range still covers the bug", and the existing anchor and checker tests still guard the committed keys.
