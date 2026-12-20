# 035: SARIF rule names and the results grid
Status: Approved (2026-12-20). All open questions: recommendations accepted.

## Goal
Two small tidy-ups with no live runs. First, give every SARIF rule a Pascal-case `name`, which clears Sarif.Multitool's last advisory note (SARIF2012) and gives viewers a readable rule name. Second, replace README's "Results so far" table, still spec 008's `medium` numbers, with the full effort grid that 028–034 completed.

## Scope
1. **SARIF rule names.** Each rule in `report.sarif` gains a `name`:

   | `id` | `name` |
   |---|---|
   | `bug` | `LogicBug` |
   | `security` | `SecurityWeakness` |
   | `error_handling` | `ErrorHandling` |
   | `resource_leak` | `ResourceLeak` |
   | `dead_code` | `DeadCode` |
   | `test_gap` | `TestGap` |

   `bug` gets `LogicBug`, not `Bug`: SARIF1001 says a rule's `name` must differ from its `id`, and 024 found that the check ignores case. `shortDescription` stays the readable name ("Bug", "Security weakness", ...).
2. **The results grid in README.** "Results so far" opens with one table of recall and precision for both models at both efforts on all three samples, from the committed recordings, with feedback. 008's `medium`-only table moves out of README; it stays in `docs/results/008-comparison.md`, which the section links to. The bullets below the table stay, trimmed where they repeat the table.
3. Docs: the SARIF section of README if it lists rule fields, the architecture's SARIF paragraph, the PLAN backlog item (done), the journal.

## Out of scope
- Any other SARIF change (tags, OWASP/CWE, fingerprints).
- New live runs or any change to a recording, key, scorer or the findings schema.
- "Which model?" advice: it was updated in 034 and stays as it is, except for links into the new table.

## Design
### SARIF
`RULES` in `sarif.py` becomes a mapping from `Category` to a small frozen dataclass (or a 3-tuple) holding `name`, `short` and `description`. `_rule` adds `"name": rule.name` and drops the comment about leaving `name` out. Nothing else in the log changes.

Tests (first):
- every rule has a `name` that is Pascal case (`^[A-Z][A-Za-z]+$`) and differs from its `id` ignoring case and underscores (`LogicBug` vs `bug`, `ErrorHandling` vs `error_handling`): this is the SARIF1001 rule, written as a test;
- the names are unique;
- the pinned `tests/snapshots/report.sarif` changes by exactly the 6 added `name` lines. I'll predict that diff before regenerating it.

Check by hand: Sarif.Multitool (installed outside the repo, as in 024) on a fresh `report.sarif`: no errors or warnings, and no SARIF2012 note. If Multitool isn't still in a scratchpad, it's reinstalled with `dotnet tool install Sarif.Multitool --tool-path <scratch>`. It was already approved in 024 and isn't a repo dependency.

### README grid
From the free replays (`auditor eval --model <m> --effort <e>`, all samples, with feedback):

| Sample | What kind of bugs | Haiku `medium` | Haiku `high` (default) | Sonnet `medium` | Sonnet `high` |
|---|---|---|---|---|---|
| loans (Python) | textbook | 0.87 / 1.00 | 0.93 / 1.00 | 0.67 / 1.00 | 0.93 / 1.00 |
| invoicing (C#) | half textbook, half written rules | 0.93 / 0.88 | 0.97 / 0.91 | 0.77 / 0.88 | 1.00 / 0.88 |
| rooms (C#) | mostly implied rules | 0.67 / 0.84 | 0.83 / 0.70 | 0.87 / 1.00 | 0.97 / 0.76 |

Each cell is recall / precision over 3 runs. These were replayed on 2026-12-20 on the current keys. The build replays them again and uses whatever the replay says. If any number differs from this table, it stops and reports that rather than editing the table to fit.

A test pins the grid: `tests/test_readme_results.py` replays each cell from the committed recordings and asserts that README's table holds the same numbers, formatted to 2 places. That stops README going stale when a key changes: 031 changed rooms' key and left README's count of rooms extras wrong until 032 noticed. It's a test over committed files, so no API call.

## New dependencies needing approval
None.

| Package | Version | Licence | Why |
|---|---|---|---|
| (none) | | | |

## Live API use and cost
None. Every number comes from replaying committed recordings.

## Acceptance criteria
- [ ] Every SARIF rule has the `name` in the table above; the tests for Pascal case, uniqueness and "differs from the id" pass, and a deliberate break (`bug`'s name set to `Bug`) fails the "differs" test.
- [ ] The `report.sarif` snapshot changes by exactly the 6 `name` lines.
- [ ] Sarif.Multitool reports no errors, no warnings and no SARIF2012 note on a fresh `report.sarif`.
- [ ] README's "Results so far" opens with the grid, replayed from committed recordings; 008's table is linked, not deleted.
- [ ] `test_readme_results.py` passes, and a deliberate break (one README cell changed) fails it.
- [ ] ruff, ruff format, pyright strict and the full pytest run pass; no recording goes stale.

## Test plan
Unit tests for the rule names first, then the change. The snapshot test pins the SARIF output. The README test replays recordings in-process (as `test_committed_recordings` does) and parses the README table. Two deliberate breaks, each undone by restoring the original bytes.

## Risks and open questions
- **Q1: `LogicBug` or another name for `bug`?** (a) `LogicBug`; (b) `Defect`; (c) `CodeBug`. **Recommend (a).** It says what the category means (logic errors, wrong conditions), and the README's category section can keep the heading `bug`.
- **Q2: pin the README grid with a test?** (a) Yes, as above; (b) no, update it by hand. **Recommend (a).** A key change has already left README stale once (031's extras count), and replaying takes about 10 seconds.
- **Risk: the README test is slow or brittle.** It reuses the replay code the snapshot test already runs, and compares numbers, not whole lines, so rewording the text doesn't break it.
