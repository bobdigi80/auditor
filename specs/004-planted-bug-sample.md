# 004: First planted-bug sample repo and answer key
Status: Built (2026-12-03). Approved 2026-12-03. Q1–Q3: recommendations accepted (loader in src/auditor/evals now, anchor required, sample tests run in our suite).

## Goal
Write the first sample repo for the eval: a small, believable Python service with 10 deliberately planted bugs and 3 decoys, plus a TOML answer key that records each one. The agent will scan the repo in 005 and be scored against the key in 006. Nothing in this spec calls a model.

## Scope
- **`samples/loans/repo/`: the code the agent will scan.** It's a small library-loans service, about 400–500 lines across a few modules, using only the standard library (`sqlite3`, `hashlib`, `datetime`, `csv`). It has its own small test suite.
- **`samples/loans/answer_key.toml`: the answer key.** It sits beside `repo/`, outside the scanned root, so the sandbox from spec 002 already guarantees the agent can't read it.
- **`src/auditor/evals/answer_key.py`: the key's pydantic models and loader.** Spec 006 will reuse them.
- **Tests that keep the sample and its key honest.** See the acceptance criteria.
- **ADR-009** recording the answer key's format and location.

## Out of scope
- Scoring findings against the key: precision, recall and the matching tolerance all belong to 006.
- Any agent run. That's 005.
- A C# sample (007), and a CLI command for the key. The loader is enough until 006 needs one.

## Design

### Layout
```
samples/loans/
  answer_key.toml        # outside the scanned root
  repo/                  # RepoRoot for scans: everything the agent can see
    README.md            # what the service does, as a real repo would have
    loans/
      __init__.py
      models.py          # Book, Member, Loan dataclasses
      db.py              # sqlite3 connection and schema
      catalogue.py       # add and search books
      members.py         # register and authenticate members
      lending.py         # borrow, renew, return, overdue fines
      export.py          # CSV export of loans
    tests/
      test_lending.py
      test_catalogue.py
```
The sample is excluded from ruff already (`extend-exclude`). It's outside pyright's `include` and pytest's `testpaths`, so our own checks won't lint it or collect its tests by accident.

### The sample's rules
- **Written from scratch for this project.** Never copied from employer code or anyone else's private code (CLAUDE.md).
- **No give-aways.** There are no comments, names or docstrings that point at a planted bug: no "BUG", "planted", "FIXME", "TODO", "intentionally" or "decoy". A test enforces this.
- **It must look like ordinary, reasonably good code,** so the planted bugs have to be found by reading, not spotted from style alone.
- **The sample's own tests pass.** The bugs are the kind tests miss, which is realistic, and a passing suite proves the code still runs after any edit.

### Planted bugs (10)
Line numbers are fixed in the key once the code is written.

| ID | Category | Where | What |
|---|---|---|---|
| B01 | bug | `lending.py` | Overdue fine counts days with an off-by-one, so a book returned one day late isn't fined. |
| B02 | bug | `models.py` | A mutable default argument (`holds: list = []`) is shared between `Member` instances. |
| B03 | security | `catalogue.py` | `search` builds SQL with an f-string from user input (SQL injection). |
| B04 | security | `members.py` | Passwords are hashed with unsalted MD5. |
| B05 | error_handling | `export.py` | A bare `except:` swallows every error during export and reports success. |
| B06 | error_handling | `lending.py` | `renew` catches the "not found" error and returns `None`, and the caller treats that as success. |
| B07 | resource_leak | `export.py` | The CSV file is opened without `with` and isn't closed on the error path. |
| B08 | dead_code | `lending.py` | Code after a `return` can never run. |
| B09 | test_gap | `tests/test_lending.py` | A test calls the fine calculation but asserts nothing. |
| B10 | test_gap | `tests/test_catalogue.py` | A test's only assertion is `is not None`, which can't fail for this function. |

Every finding category from spec 003 is covered (2/2/2/1/1/2). Each test_gap is tied to a concrete line in a test file, so it can be scored by location. "There's no test for X" has no line to point at, so it's left out.

### Decoys (3)
Decoys are code that looks wrong but isn't. A finding on a decoy is a known false positive, so the eval can count precision honestly, not only against whatever the model happens to invent.

| ID | Where | Looks like | Why it's fine |
|---|---|---|---|
| D01 | `catalogue.py` | SQL built with string formatting | Only a fixed column name from an allow-list is formatted in. The value is a `?` parameter. |
| D02 | `db.py` | `except sqlite3.OperationalError: pass` | It's a documented, idempotent "create the table if it doesn't exist" migration step. |
| D03 | `members.py` | A constant called `API_KEY_HEADER` | It's the header's name (`"X-Api-Key"`), not a secret. |

### Answer key (`answer_key.toml`)
```toml
sample = "loans"
language = "python"

[[bug]]
id = "B03"
file = "loans/catalogue.py"          # relative to repo/, POSIX separators
lines = [24, 26]                      # inclusive, 1-based
category = "security"
severity = "high"
anchor = 'f"SELECT * FROM books WHERE title LIKE'   # must appear within lines
description = "Search builds SQL from user input with an f-string: SQL injection."

[[decoy]]
id = "D01"
file = "loans/catalogue.py"
lines = [40, 42]
anchor = "ORDER BY {column}"
description = "Column comes from an allow-list; the value is a ? parameter."
```

**`anchor`** is a short quote that must appear within `lines`. The test checks it with the checker's own normalising, so if the sample is edited and lines move, the key fails loudly instead of quietly scoring the wrong place.

### Loader (`src/auditor/evals/answer_key.py`)
- Frozen pydantic models with `extra="forbid"`, as in spec 003:
  - `PlantedBug`: `id`, `file`, `lines` (start ≤ end, both ≥ 1), `category` (the 003 `Category`), `severity`, `anchor`, `description`;
  - `Decoy`: the same, without category and severity;
  - `AnswerKey`: `sample`, `language`, `bugs`, `decoys`.
- `load_answer_key(path) -> AnswerKey` reads the file with `tomllib` (standard library). TOML's `[[bug]]` and `[[decoy]]` tables map to the `bugs` and `decoys` fields.
- Validation errors are raised, not repaired:
  - duplicate ids;
  - an id prefix that doesn't match its kind (B for bugs, D for decoys);
  - an inverted range.
- A sibling helper, `sample_paths(sample_dir) -> (repo_root, key_path)`, fixes the convention in one place.

## New dependencies needing approval
None. `tomllib`, `sqlite3`, `hashlib` and `csv` are all in the standard library, and pydantic was accepted in ADR-007.

## Live API use and cost
None.

## Acceptance criteria
- [ ] **The key loads.** `samples/loans/answer_key.toml` loads into an `AnswerKey`, with 10 bugs covering all six categories and 3 decoys.
- [ ] **The loader rejects bad keys.** Parametrized tests on small temp keys cover:
  - a missing field or an unknown field;
  - an unknown category;
  - an inverted or zero range;
  - a duplicate id;
  - a B or D prefix on the wrong kind.
- [ ] **Every anchor matches.** For every bug and decoy, the file exists under `repo/` and the `anchor` appears within `lines`, using the checker's normalising.
- [ ] **No overlaps.** No two entries overlap in the same file, so each finding can match at most one entry.
- [ ] **The key is out of reach.** With `RepoRoot(samples/loans/repo)`:
  - `read_file` of `../answer_key.toml` raises `ToolError`;
  - `list_files` and `grep` never return the key or any text from it.
- [ ] **No give-aways.** A case-insensitive search of `repo/` finds none of: `bug`, `planted`, `fixme`, `todo`, `intentional`, `decoy`, `answer`. The words are listed in the test.
- [ ] **The sample is valid code.** It compiles, and its own test suite passes, run in a subprocess with `pytest` against `samples/loans/repo`.
- [ ] **The checker agrees with the key.** A finding written from each bug's anchor (file, first line of its range, the anchor as evidence) is kept by `checker.verify`.
- [ ] **All checks pass.** `ruff check`, `ruff format --check`, `pyright` (strict) and `pytest` pass locally and in CI.

## Test plan
- `tests/test_answer_key.py`: unit tests for the loader, using small TOML strings written to `tmp_path`.
- `tests/test_sample_loans.py`:
  - the integrity tests above: anchors, overlaps, sandbox, give-aways, compile and the sample's own tests;
  - the checker round-trip, as a parametrized test with one case per entry.
- No recordings and no API.

## Risks and open questions
1. **Q1: Where the loader lives.** Options:
   - (a) `src/auditor/evals/answer_key.py` now, reused by 006;
   - (b) a helper inside the tests until 006.

   **Recommend (a).** The key needs validating as soon as it exists, and 006 would only move it.
2. **Q2: `anchor` in the key.** Options:
   - (a) required on every entry;
   - (b) line ranges only.

   **Recommend (a).** Without it, a one-line edit to the sample silently shifts every range below it, and the eval scores the wrong lines. The cost is one short quote per entry.
3. **Q3: Running the sample's own tests in our suite.** Options:
   - (a) run them in a subprocess as part of `pytest`;
   - (b) only check that the sample compiles.

   **Recommend (a).** It costs about a second, and it proves the sample is a working service, not a bag of snippets. It also forces the bugs to be the kind that tests miss.
4. **Q4: How much the agent gets told.** The sample's README describes the service, not the audit. The agent should get no hint that bugs were planted, in the README or later in the 005 prompt, beyond the normal "audit this repo". Flagged now so 005 keeps to it.
5. **Risk: the model may already "know" classic bugs.** The planted bugs are textbook (SQL injection, mutable defaults, bare except), so this sample measures the easy end. The C# sample (007) and later samples should include subtler, domain-specific bugs: logic errors that only make sense once you've read the surrounding code. The eval report will say which category each found bug came from, so an easy-bug bias shows up.
6. **Risk: decoys are a judgement call.** A model could argue that D02's swallowed error deserves a low-severity note. In 006, a finding on a decoy counts as a false positive. The key's `description` records why each decoy is fine, so the call is visible and can be revisited.
