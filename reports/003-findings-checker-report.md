# Report: 003 Findings schema and checker
Date: 2026-12-02

## Summary
The project's core rule now exists in code: a finding is kept only if its evidence quote is really in the file, within 3 lines of where the model says it is. This spec adds:
- `Finding`, a strict pydantic schema;
- the checker, which drops anything it can't confirm and records why;
- `auditor verify`, so you can run the checker by hand on a demo.

There are 124 tests. The checker's tests were checked by deliberately breaking the checker. The first round of that exposed two gaps in the tests, which are now closed.

## Added
- `src/auditor/findings.py`:
  - `Category`, `Severity`, `Finding`, `DropReason`, `VerifiedFinding`, `DroppedFinding` and `CheckResult`.
  - The field descriptions are written for the model, because this schema becomes its tool definition in spec 005.
- `src/auditor/checker.py`: `check`, `verify`, `parse_findings` and `normalise`, with the constants `WINDOW = 3` and `MIN_EVIDENCE_CHARS = 6`.
- The `auditor verify REPO FINDINGS [--json]` command in `cli.py`.
- `examples/verify-demo/`: a 22-line, deliberately buggy `app.py`, and `findings.json` with 9 findings that exercise every drop reason.
- `tests/test_findings.py`: schema validation, immutability, and the schema snapshot.
- `tests/test_checker.py`: kept, dropped, nearest-match, duplicate, CRLF, invalid UTF-8 and ordering.
- `tests/snapshots/finding.schema.json`.
- More tests in `tests/test_cli.py`.

## Changed
- `tools/files.py`: the new `load_text_lines` and `TextFile` hold all the file checks and the line splitting. `read_file` now uses them, and its tests pass unchanged.
- `tests/tools/conftest.py` moved to `tests/conftest.py`, so the checker tests can use the same fake repo. It also gained a `finding_data()` helper.
- `pyproject.toml`: ruff now skips `examples/` and `samples/`, whose bugs are deliberate.
- `README.md` (a "Try the checker" section and the status), `CLAUDE.md` (commands) and `docs/APPLICATION_ARCHITECTURE.md` (the data model, a "Checker" section, and `ScanResult` moved to 005).

## Deviations from spec
1. **The demo has its own tiny repo** (`examples/verify-demo/repo/app.py`) rather than quoting auditor's own `src/`. Quotes of our own code would break every time the code changed, and the CLI test would break with them. A deliberately buggy app also makes a better demo.
2. **`examples/` and `samples/` are excluded from ruff.** Not in the spec, but needed: the demo's bare `except:` would fail lint, and so will the planted bugs in spec 004.
3. **The multi-line rule is stated more precisely.** The spec said a multi-line quote's "first line must start on line *s*". As built:
   - the first evidence line may be the *end* of line *s*;
   - the last may be the *start* of the last line;
   - every line in between must match whole.

   That's what "a contiguous block" means once fragments are allowed, and it's tested both ways.
4. **The title must be a single line.** The spec said "one line"; it's now enforced.

## Acceptance criteria
- [x] **`Finding` validation.**
  - A valid finding validates; 18 parametrized rejection cases, covering every listed case plus an empty file path and a multi-line title.
  - Immutability is tested.
  - Tests: `test_a_valid_finding_validates`, `test_invalid_findings_are_rejected`, `test_twenty_lines_of_evidence_is_allowed`, `test_findings_are_immutable`.
- [x] **The JSON schema matches the committed snapshot.** `test_json_schema_matches_the_snapshot`. Its docstring gives the regenerate command for PowerShell and bash.
- [x] **`parse_findings`** keeps valid items and drops invalid ones, including `"text"`, `None` and `42`; the `detail` names the field. `test_parse_drops_invalid_items_and_keeps_the_rest`.
- [x] **`verify` keeps:**
  - an exact line, a fragment, different spacing, surrounding blank lines;
  - two multi-line cases;
  - a quote 3 lines above and 3 below.

  `test_keeps_quotes_found_near_the_cited_line` (8 cases) checks `matched_line` and the normalised `file`; `test_normalises_the_file_path` covers `.\src\app.py` → `src/app.py`.
- [x] **`verify` drops, with the right reason** (`test_drops_with_a_reason`, 14 cases):
  - a missing file, an escape, a file in `.git`, a binary file;
  - a line out of range;
  - a quote 4 lines away in each direction, with the "appears at line 20" detail;
  - an invented quote, a changed-case quote;
  - two quotes that are too short;
  - three multi-line quotes that aren't contiguous.

  Each case also asserts that the detail doesn't contain the absolute path. `test_drops_duplicates_but_not_other_categories_on_the_same_line` covers duplicates.
- [x] **The nearest repeated quote wins.** `test_the_nearest_repeated_quote_wins`: cited 47 matches 45, and cited 48 matches 50.
- [x] **CRLF and invalid UTF-8 verify correctly.** `test_crlf_files_verify`, `test_invalid_utf8_does_not_shift_lines`.
- [x] **`check` keeps input order** across parse and verify drops. `test_check_keeps_input_order_across_parse_and_verify`.
- [x] **`read_file` uses `load_text_lines`,** and all 13 `read_file` tests pass unchanged.
- [x] **`auditor verify`:**
  - the demo gives 4 kept and 5 dropped, and exits with 0;
  - `--json` parses back into a `CheckResult`;
  - a missing repo, broken JSON and a non-list each exit with 1.

  Tests: `test_verify_the_demo`, `test_verify_json_parses_back_into_a_check_result`, `test_verify_a_missing_repo_fails`, `test_verify_a_bad_findings_file_fails`.
- [x] **The checks pass locally:** ruff, ruff format, pyright strict (0 errors) and pytest. Locally: 124 passed, 5 symlink tests skipped on Windows. CI run 46980890277 on Linux: 128 passed, 1 skipped (the Windows-only junction test).

## Review findings
- **Caught while testing: the tests didn't pin the checker's rules.** I broke the checker on purpose, one change at a time, to see whether the tests noticed. In the first round, two breaks passed unnoticed:
  - **changing the window from 3 to 4 lines:** the tests computed the cited line from the `WINDOW` constant, so they moved with it;
  - **loosening the multi-line rule to "each line contains a fragment":** no test quoted a fragment from the middle of a block.

  Fixed: the window tests now use literal line numbers (17, 23, 24 and 16), and two multi-line cases quote non-contiguous fragments. After that, every break failed at least one test: window 2 or 4, minimum length 5 or 7, no normalising, loose multi-line matching, first match instead of nearest, and no duplicate check.
- **P3:** model output is validated, then checked, before anything uses it. This spec is that rule's implementation.
- **O2 and S7:**
  - `detail` messages come from `ToolError` (which never includes absolute paths) or from pydantic's `msg`, which doesn't echo the input value.
  - Tested: no detail contains the root path.
  - gitleaks found nothing; the demo's `"admin123"` is a deliberately weak, fake password.
- **D1:** every result is a frozen pydantic model.
- **D2:** the rules are constants, not settings.
- **D7:** no new dependencies.
- **P2:** no API calls.
- Known false positive: the bugs in `examples/verify-demo/repo/app.py` are deliberate.

## Risks and concerns
- **The checker proves a quote is present, not that the finding is right.** A real quote attached to a wrong explanation passes. That's by design; the answer-key scoring (006) measures it.
- **Line-number prefixes and cut lines** (spec risks 6 and 7) still apply to spec 005's choice of how to show file contents to the model.
- **The schema snapshot can be regenerated without thinking.** Any schema change will show in the PR diff as a change to `tests/snapshots/finding.schema.json`, so review is the safeguard.

## Decisions needing approval
**Answered 2026-12-03: both recommendations accepted (deviations accepted; ADR-008 kept as Accepted).**
1. **Accept the four deviations above.** **Recommend accepting them.**
2. **Record the checker's rules as an ADR.** Options: (a) add ADR-008 now, covering ±3 lines, whitespace-only normalising, the 6-character minimum, invalid findings dropped individually, and `ScanResult` moving to 005; (b) leave them in the spec only. **Recommend (a).** They're the rules the eval numbers will depend on, so changing them later should be a recorded decision. I've drafted ADR-008 in this PR as "Accepted", on the basis of your approval of the spec; reject it if you'd rather it said otherwise.

## Python notes
- **pydantic `BaseModel` ≈ a C# `record` with validation attributes and `System.Text.Json` built in.**
  - `model_validate(dict)` ≈ deserialise and validate in one step.
  - `model_dump_json()` / `model_validate_json()` ≈ serialise and deserialise.
  - `ConfigDict(frozen=True, extra="forbid")` ≈ init-only properties plus `JsonUnmappedMemberHandling.Disallow`.
- **`Annotated[int, Field(strict=True, ge=1)]` ≈ `[Range(1, int.MaxValue)]` on a property,** with the attribute attached to the *type*. `strict=True` turns off pydantic's default type coercion; by default it would happily turn `"12"` into `12`. `AfterValidator(fn)` ≈ a custom `ValidationAttribute`.
- **`StrEnum` ≈ an enum that serialises as its string value,** like `JsonStringEnumConverter`, except the members *are* strings: `Category.BUG == "bug"` is `True`.
- **`ValidationError.errors()`** gives a structured list, like `ModelStateDictionary`. That's how the checker writes one-line reasons.
- **`model_json_schema()`** generates JSON Schema from the class, like Swashbuckle does from a DTO. This is what the model will see as the tool's input schema.
- **`NoReturn` ≈ `[DoesNotReturn]`.** It tells pyright that `_fail()` always raises, so `root` and `raw` count as definitely assigned after the `try` blocks.
- **`cast(list[object], raw)` ≈ a C# cast with no runtime check.** It only informs the type checker. It's used after an `isinstance` check that pyright can't narrow fully for JSON data.
- **`pytest.param(..., id="...")` ≈ `[InlineData]` with a `DisplayName`.** It names each case in the test output.
- **Mutation testing by hand:** breaking the code on purpose to see whether the tests notice. There are tools for it (mutmut for Python, Stryker.NET for C#). Here it was done with a few scripted edits; worth a spec of its own if it keeps paying off.

## How to see it working
```
cd C:\src\auditor
uv run auditor verify examples/verify-demo/repo examples/verify-demo/findings.json
uv run auditor verify examples/verify-demo/repo examples/verify-demo/findings.json --json
uv run pytest tests/test_checker.py -v
```
Edit `examples/verify-demo/findings.json`, for example by changing a quote or a line number, and run it again to watch the checker react.
