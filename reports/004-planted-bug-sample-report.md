# Report: 004 First planted-bug sample repo and answer key
Date: 2026-12-03

## Summary
The eval now has something to measure against. `samples/loans/repo/` is a small lending-library service with 10 planted bugs, covering all six finding categories, and 3 decoys. Its answer key, `samples/loans/answer_key.toml`, sits beside the repo, out of the agent's reach.

A new loader (`auditor.evals.answer_key`) validates the key. Integrity tests check, on every run:
- that the key still points at the right lines;
- that the checker accepts a quote of each entry;
- that nothing in the sample gives the bugs away;
- that the sample's own 14 tests pass despite the bugs.

There are 180 tests now. Breaking things on purpose found one weak rule, which is now tightened; see Review findings.

## Added
- **`samples/loans/repo/`: the scanned root.**
  - `README.md` and `pyproject.toml`.
  - `loans/`: `models`, `db`, `catalogue`, `members`, `lending` and `export`.
  - `tests/`: `conftest`, `test_catalogue` and `test_lending`.
  - Standard library only: sqlite3, hashlib, hmac, csv, datetime.
- **`samples/loans/answer_key.toml`:**

  | Category | Bugs |
  |---|---|
  | bug | B01 fine off-by-one, B02 mutable default |
  | security | B03 SQL injection, B04 unsalted MD5 |
  | error_handling | B05 bare except reports success, B06 not-found turned into None |
  | resource_leak | B07 file opened without `with` |
  | dead_code | B08 check after `return` |
  | test_gap | B09 test with no assertion, B10 `is not None` on a list |

  Decoys:
  - **D01:** an allow-listed `ORDER BY {sort_by}`.
  - **D02:** a migration that ignores only "duplicate column".
  - **D03:** `API_KEY_HEADER = "X-Api-Key"`.
- **`src/auditor/evals/answer_key.py`:**
  - the models `AnswerKey`, `PlantedBug` and `Decoy`;
  - `load_answer_key`, `AnswerKeyError`, and `sample_paths` / `SamplePaths`.
- **`tests/test_answer_key.py`:** the loader, with 19 rejection cases.
- **`tests/test_sample_loans.py`:** integrity tests for the sample and its key.
- **ADR-009:** the key's format, location, anchors and decoys.

## Changed
- `docs/APPLICATION_ARCHITECTURE.md`: the components list, the AnswerKey data model, and a new "Sample repos" section.
- `README.md`: the status line and a "Sample repos" section.
- `docs/PLAN.md` "Later / maybe": subtler, domain-specific bugs for spec 007 (from this spec's Risk 5).
- `reports/003-findings-checker-report.md`: your decisions recorded.

## Deviations from spec
1. **The anchor must be on the first line of its range,** not anywhere within it. "Anywhere within" let a one-line shift go unnoticed in multi-line ranges; see Review findings. Two entries were adjusted to fit:
   - D02 now starts at the `except` line (48), not the `try:` above it;
   - B10's anchor is the `results = search(...)` line, with the range still covering the useless assertion.

   The loader also rejects multi-line anchors.
2. **D02 is a tighter decoy than the spec described.** The spec said `except sqlite3.OperationalError: pass`. As built, it re-raises anything that isn't "duplicate column". A bare `pass` there would hide a locked database, too, so it would arguably be a real error-handling finding and a bad decoy. It still has the shape of a swallowed exception.
3. **The overlap rule is enforced by the loader, not only tested on this key.** Every future key gets it for free.
4. **The sample has its own `pyproject.toml`.** Without one, pytest run inside the sample found auditor's `pyproject.toml` as its rootdir config (warnings-as-errors, `testpaths`). Its own config isolates it, and it's what a real repo would have.
5. **Size:** about 330 lines of service code plus about 120 lines of tests, 453 in all. The spec said 400–500 for the service. It has six modules and covers every category, and more code would mostly be padding. Spec 007's sample can be larger if the evals show the agent finds this one too easily.

## Acceptance criteria
- [x] **The key loads**, with 10 bugs covering all six categories and 3 decoys. `test_the_key_has_ten_bugs_across_every_category_and_three_decoys`.
- [x] **The loader rejects bad keys** (`test_invalid_keys_are_rejected`, 19 cases):
  - a missing field or an unknown field;
  - an unknown or wrong-case category;
  - an inverted range, line 0, a one-number range, strings for lines;
  - a duplicate id, and the wrong prefix on a bug or a decoy;
  - overlapping entries;
  - backslash, `..`, absolute and drive-letter paths;
  - a multi-line anchor.

  `test_malformed_toml_is_an_answer_key_error` and `test_a_missing_file_is_an_answer_key_error` cover unreadable files.
- [x] **Every anchor matches:** the file exists, and the anchor is on the range's first line (stricter than specified; deviation 1). `test_each_anchor_is_on_the_first_line_of_its_range`, 13 cases.
- [x] **No overlaps.** Enforced in `AnswerKey`, tested by the "overlapping entries" case. `test_entries_in_different_files_may_share_lines` checks that the rule is per file.
- [x] **The key is out of reach:**
  - `read_file("../answer_key.toml")` raises `ToolError`;
  - `list_files` never shows it;
  - `grep` for two phrases from the key finds nothing.

  `test_the_key_is_out_of_the_agents_reach`.
- [x] **No give-aways:** none of `bug`, `planted`, `fixme`, `todo`, `intentional`, `decoy` or `answer` appear in any file or file name, case-insensitively. `test_the_sample_gives_nothing_away`.
- [x] **The sample is valid code.** It compiles (`test_the_sample_compiles`), and its own 14 tests pass in a subprocess (`test_the_samples_own_tests_pass`).
- [x] **The checker agrees with the key.** `test_the_checker_keeps_a_finding_quoting_each_anchor`, 13 cases.
- [x] **The checks pass locally:** ruff, ruff format, pyright strict (0 errors) and pytest. Locally: 180 passed, 5 skipped (the Windows symlink tests). CI run 47201328360 on Linux: 184 passed, 1 skipped (the Windows-only junction test).

## Review findings
Checked against `REVIEW_CHECKLIST.md`:
- **Caught while testing: the anchor rule was too loose.** I broke things on purpose, one at a time. Each break and the test that caught it:

  | Break | Caught by |
  |---|---|
  | Shift a key line | the anchor test |
  | Add a "TODO" comment to the sample | the give-away test |
  | Break one of the sample's tests | the subprocess run |
  | Copy the key into `repo/` | the reach test |
  | Remove the overlap check | the overlap case |
  | Drop a category | the key-shape test |

  But **inserting one line at the top of `lending.py` failed only B01.** B06 and B08 have two-line ranges, and their anchors slid into the second line, still "within" the range. So the rule is now "anchor on the first line", and the same break fails B01, B06 and B08.
- **P6:** the sample was written from scratch for this project. The domain (a lending library) and the code are generic.
- **P1:** the key's protection is the existing sandbox, not a new rule, and the test exercises all three tools against it.
- **P2:** nothing calls the API.
- **D1:** the loader returns frozen pydantic models and `SamplePaths`, not dicts or tuples.
- **D7:** no new dependencies; `tomllib` is in the standard library.
- **S7:** no secrets. The sample's passwords are test strings ("correct horse battery"), and its email is `@example.com`.
- **Known false positives:** the planted bugs in `samples/` are deliberate (the checklist already says so).

## Risks
- **This sample measures the easy end.** The planted bugs are textbook ones that a model has seen many times. Subtler, domain-specific bugs are logged for spec 007 in PLAN "Later / maybe".
- **Decoys are a judgement call.** A model could argue D01 deserves a low-severity "format strings in SQL are risky" note. In 006, a finding on a decoy counts as a false positive. The key's `description` records why each decoy is fine, so the call can be revisited with evidence.
- **Line numbers are maintained by hand.** The anchor test makes drift loud, but fixing it is still manual. If samples change often, a small "re-anchor" helper could find the anchors and propose new ranges.
- **B06 is about the error handling in `renew`, but its consequence shows up in `renew_all`.** A model might cite the `renewed += 1` line instead (lines 63–65). In 006 that would be a near miss rather than a hit. The eval report should show near misses, so the range can be widened with evidence if it's too strict.

## Decisions needing approval
**Answered 2026-12-03: both recommendations accepted (all five deviations accepted; B06 range kept at lines 47–48 until 006 gives near-miss numbers).**
1. **Accept the five deviations above.** **Recommend accepting them all.** The most important is the stricter anchor rule (1), which came straight from a failed break.
2. **B06's range.** Options:
   - (a) keep `except LoanNotFound:` / `return None` (lines 47–48) only;
   - (b) widen the range to also cover the caller in `renew_all`.

   Ranges can't span two places, so (b) would need a second entry or a change to the key format. **Recommend (a) for now,** and revisit with real near-miss numbers from 006.

## How to see it working
```
uv run pytest tests/test_sample_loans.py -v                  # the integrity tests, one line per key entry
cd samples/loans/repo; uv run --project ../../.. python -m pytest -q   # the sample's own tests: 14 passed
```
To see the protection work, add `# TODO` to any line in `samples/loans/repo/loans/lending.py`, or insert a blank line near the top, and run the first command again.

## Python notes
- **`tomllib`** (standard library since 3.11) reads TOML into plain dicts. It's read-only by design; there's no `tomllib.dump`. Nearest .NET: `System.Text.Json` reading into a `JsonDocument`, before you bind it to a type.
- **pydantic `Field(alias="bug")`.** The TOML table is `[[bug]]`, but the attribute is `bugs`. Validation reads the alias. Nearest .NET: `[JsonPropertyName("bug")]` on a property called `Bugs`.
- **`@model_validator(mode="after")`** runs once every field is valid. It's used here for cross-field rules (unique ids, no overlaps). It returns `Self`, from `typing`, 3.11+. Nearest .NET: `IValidatableObject.Validate`, or a FluentValidation rule on the whole object.
- **`@field_validator` on a classmethod** checks one field, such as the path shape and the range order. Nearest .NET: a custom `ValidationAttribute`.
- **Inheritance between pydantic models** (`_Entry` → `PlantedBug`, `Decoy`). A subclass can re-declare a field to tighten it (`id` with a different `pattern`). Nearest .NET: a base record with `init` properties, but in C# you can't narrow a property's validation in a subclass this cleanly.
- **`subprocess.run([sys.executable, "-m", "pytest", ...], cwd=..., check=False)`.** `sys.executable` is the venv's Python, so the subprocess uses the same pytest as the test runner. Nearest .NET: `Process.Start` with `dotnet test`, pointed at the current SDK.
- **`py_compile.compile(..., doraise=True)`** syntax-checks a file without importing it, so the sample's code never runs inside our process. Nearest .NET: a Roslyn `CSharpSyntaxTree.ParseText` diagnostics check.
- **Two Python traps the sample demonstrates on purpose:**
  - **B02, the mutable default:** `holds: list[str] = []` is evaluated once, when the function is defined, and shared by every call. C# has no equivalent, because default parameters must be compile-time constants. The idiomatic fix is `holds: list[str] | None = None`, then `self.holds = holds or []`, or `field(default_factory=list)` on a dataclass.
  - **B05, the bare `except:`:** it catches everything, including `KeyboardInterrupt` and `SystemExit`. It's like `catch { }` in C#, but worse.
