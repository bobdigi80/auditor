# 003: Findings schema and checker
Status: Built (2026-12-02). Approved 2026-12-02; Q1–Q5: recommendations accepted (six categories, ±3 window, 6-character minimum, verify command now, drop invalid findings one by one).

## Goal
Define what a finding is (a pydantic schema), and build the plain, deterministic checker that keeps a finding only if its evidence quote really is at the cited place in the code (ADR-005). There's no AI in this spec. The checker is the piece that makes the model's output trustworthy, so it's built and tested before any model exists.

## Scope
- `findings.py`: `Category`, `Severity`, `Finding`, and the checker's result types.
- `checker.py`:
  - `parse_findings` validates the model's raw output, finding by finding;
  - `verify` checks each valid finding against the repo;
  - `check` runs both.
- A small refactor in `tools/files.py`: one shared function loads a text file as lines, so `read_file` and the checker always agree on line numbers.
- A snapshot of the finding's JSON schema, committed, so any schema change shows up in a diff.
- A CLI command, `auditor verify <repo> <findings.json>`, so the checker can be tried by hand (see Q4).

## Out of scope
- `ScanResult` (model, turns, tokens, cost). The architecture doc put it in this spec, but those numbers come from the agent loop, so it moves to 005.
- Sending the checker's reasons back to the model so it can retry. That's spec 008's "with and without checker feedback" comparison.
- Scoring against an answer key (006). Answer-key files (004).
- Markdown report output (005).

## Design

### Findings (`findings.py`)
`Category` and `Severity` are `StrEnum`s, so their values are plain strings in JSON:
- **Category:**
  - `bug`
  - `security`
  - `error_handling`
  - `resource_leak`
  - `dead_code`
  - `test_gap`

  This is the first-cut list from PLAN §2, with snake_case values. See Q1.
- **Severity:** `low`, `medium` or `high`.

**`Finding`** is a pydantic `BaseModel`. It's frozen (immutable) and forbids extra fields:

| Field | Type and rules |
|---|---|
| `file` | `str`, 1–500 characters. A repo-relative path; either separator is allowed. |
| `line` | `int`, at least 1. Must be a real integer: `"12"`, `12.0` and `true` are all rejected, with no coercion. |
| `category` | `Category`. Exact lower-case value; `"Bug"` is rejected. |
| `severity` | `Severity` |
| `title` | `str`, 1–120 characters. One line, for reports. |
| `evidence` | `str`, 1–2,000 characters and at most 20 lines. An exact quote from the code. |
| `explanation` | `str`, 1–2,000 characters. Why it's a problem. |
| `suggested_fix` | `str`, 1–2,000 characters. |

These rules were checked while writing this spec, on pydantic 2.14.4:
- `Field(strict=True)` on `line` rejects `"3"`, `3.0` and `True`;
- the enums reject the wrong case;
- `extra="forbid"` rejects unknown fields.

The JSON schema (`Finding.model_json_schema()`) becomes the input schema of the `report_findings` tool in 005. It's snapshotted at `tests/snapshots/finding.schema.json`, and a test fails if it changes without the snapshot being updated. That makes schema changes visible in review, which matters because changing the schema outside a spec is on the ask-before list.

**Checker results:** also frozen pydantic models, so 005 can write them straight to JSON.
- `VerifiedFinding`:
  - `finding: Finding`, exactly as the model wrote it;
  - `file: str`, normalised to a repo-relative POSIX path;
  - `matched_line: int`, where the quote actually starts.
- `DroppedFinding`:
  - `index: int`, the finding's position in the model's output;
  - `reason: DropReason`;
  - `detail: str`, a short message written for the model, as with `ToolError`;
  - `finding: Finding | None`, which is `None` when the finding failed validation.
- `DropReason` (`StrEnum`):
  - `invalid`: failed the schema;
  - `file_rejected`: missing, outside the repo, ignored, binary or too large; `detail` carries the `ToolError` message;
  - `line_out_of_range`;
  - `evidence_too_short`;
  - `evidence_not_found`;
  - `duplicate`.
- `CheckResult`: `kept: tuple[VerifiedFinding, ...]` and `dropped: tuple[DroppedFinding, ...]`. Both are in input order.

### The checker (`checker.py`)
**`parse_findings(raw: Sequence[object]) -> tuple[list[tuple[int, Finding]], list[DroppedFinding]]`**
- Validates each item separately. One malformed finding is dropped with reason `invalid`, and the rest still count (Q5).
- The `detail` text summarises the pydantic errors in one line, giving the field names and error types.

**`verify(root: RepoRoot, findings) -> CheckResult`**

For each finding, in order:
1. **Load the file.** `load_text_lines(root, finding.file)` comes from the tools (below). Any `ToolError` drops the finding with `file_rejected`. Each file is loaded once per call.
2. **Check the line.** `line` past the end of the file drops the finding with `line_out_of_range`.
3. **Normalise.** Both the evidence and the code are normalised the same way:
   - split with `split_lines`;
   - each line stripped, and runs of whitespace collapsed to a single space, because models often re-indent quotes;
   - blank lines at the start and end of the evidence removed.

   Case and punctuation are left alone.
4. **Check the quote is specific enough.** Evidence with fewer than 6 non-whitespace characters drops with `evidence_too_short`. Otherwise `}` or `return` would match almost anywhere (Q3).
5. **Find the quote.** The evidence has *n* lines. For each start line *s* within ±3 of `line` (the window, Q2), take code lines *s* to *s+n−1*, normalise them, and join them with `\n`. The finding passes if the normalised evidence is a substring of that block.
   - So a one-line quote can be part of a line (`password = "admin"` inside a longer statement).
   - A multi-line quote must cover consecutive lines, and its first line must start on line *s*.
   - The nearest *s* to `line` wins, and the earlier one on a tie. That becomes `matched_line`.
   - No match in the window drops the finding with `evidence_not_found`. The `detail` says whether the quote appears elsewhere in the file ("found at line 87, not within 3 lines of 40"), which helps spec 008's feedback experiment and debugging.
6. **Check for duplicates.** A finding with the same normalised `file`, `matched_line` and `category` as one already kept drops with `duplicate`.

Behaviour is fixed by module constants, `WINDOW = 3` and `MIN_EVIDENCE_CHARS = 6` (D2: not settings).

**`check(root, raw) -> CheckResult`** = `parse_findings` then `verify`, with the dropped findings from both steps merged in input order.

### Shared line loading (`tools/files.py`)
- A new `load_text_lines(root, path) -> TextFile`, where `TextFile` has `path` (repo-relative) and `lines: tuple[str, ...]`.
- It carries all of `read_file`'s file checks: resolve, exists, not a directory, size limit, binary, UTF-8 with replacement, `split_lines`.
- `read_file` is refactored to use it, so the checker and the tool the model reads with can't disagree about line numbers. Lines are *not* cut to 1,000 characters here; cutting is only for display.
- The existing `read_file` tests must pass unchanged.

### CLI: `auditor verify REPO FINDINGS`
- `FINDINGS` is a JSON file holding a list of findings.
- Prints one line per finding:
  ```
  KEPT     src/app/db.py:41  security  Hard-coded database password
  DROPPED  #3  evidence_not_found  quote not found within 3 lines of 40 (found at line 87)
  ```
  followed by a total. `--json` prints the whole `CheckResult` as JSON instead.
- Exit code 0, even when findings are dropped: dropping them is the checker doing its job. Exit code 1 for a bad repo path or an unreadable or invalid JSON file, with the message on stderr.
- `examples/verify-demo.json` is a committed demo of a handful of findings against auditor's own `src/`: some real quotes, one re-indented, one invented, one at the wrong line, one invalid. The README and the report use it.

## New dependencies needing approval
None. pydantic is already installed through typer and was accepted in ADR-007.

## Live API use and cost
None.

## Acceptance criteria
- [ ] **`Finding` validation.** A valid finding validates. Each of these is rejected by a parametrized test:
  - a missing field or an unknown field;
  - `line` of 0, `"12"`, `12.0` or `true`;
  - an unknown or wrongly-cased category or severity;
  - an empty or over-length string;
  - evidence over 20 lines;
  - a mutation attempt on a frozen model.
- [ ] **The JSON schema matches the committed snapshot.** The test explains how to update the snapshot.
- [ ] **`parse_findings`** keeps valid items and drops invalid ones as `invalid`, with the field named in `detail`. A non-dict item (a string, `None`) is dropped, not a crash.
- [ ] **`verify` keeps:**
  - an exact one-line quote at the cited line;
  - a fragment of a line;
  - a quote with different indentation or internal spacing;
  - a quote with blank lines around it;
  - a multi-line quote;
  - a quote 3 lines away from the cited line.

  Each records the correct `matched_line` and a normalised `file`; for example, `.\src\app.py` becomes `src/app.py`.
- [ ] **`verify` drops, with the right reason:**
  - a missing file, an escape (`../x`), a file in `.git`, a binary file;
  - a line past the end of the file;
  - a quote 4 lines away from the cited line, with the "found at line N" detail;
  - an invented quote;
  - a case-changed quote;
  - a quote under 6 characters;
  - a multi-line quote whose lines aren't consecutive in the file;
  - a duplicate.

  No `detail` contains the repo's absolute path.
- [ ] When the quote appears more than once in the window, the occurrence nearest the cited line is chosen.
- [ ] CRLF files and files with invalid UTF-8 verify correctly.
- [ ] `check` returns kept and dropped findings in input order, across both parse and verify drops.
- [ ] `read_file` uses `load_text_lines`, and all the existing `read_file` tests pass unchanged.
- [ ] **`auditor verify`:**
  - on `examples/verify-demo.json`, prints the expected kept and dropped lines and exits with 0;
  - `--json` output parses back into a `CheckResult`;
  - a missing repo or malformed JSON exits with 1 and a clear message.
- [ ] `ruff check`, `ruff format --check`, `pyright` (strict) and `pytest` pass locally and in CI.

## Test plan
- **Unit tests** for `findings.py` and `checker.py`, using the `repo` fixture from spec 002, plus a few extra files written by each test: a 60-line file with known content, a CRLF file and a file with a repeated line.
- A `make_finding(**overrides)` helper in the tests builds valid findings, so each test only states what it changes.
- **Snapshot test:** the schema is compared with the committed file. When the schema is changed on purpose, regenerating the snapshot is one documented command.
- **CLI tests** use typer's `CliRunner`, as in 001.
- Nothing calls the API. No new fixtures beyond the demo file and the snapshot.

## Risks and open questions
1. **Q1: Categories.** Options:
   - (a) the six above;
   - (b) add `performance` and `maintainability`.

   **Recommend (a).** The answer keys in 004 and 007 are written against these, and the planted bugs fit them. "Maintainability" findings are vague and hard to score, so they'd dilute precision. Adding a category later is an additive change made in its own spec.
2. **Q2: The window.** How far the quote may be from the cited line. Options: (a) ±3 lines; (b) exact line only; (c) ±10. **Recommend (a).** Models are often off by a line or two, especially on multi-line statements, and exact-only would mostly measure line counting, not finding bugs. ±10 is loose enough that a quote of a common line could match by chance. The eval reports how often the matched line differs from the cited one, so the window can be tuned with evidence.
3. **Q3: The minimum quote.** Options: (a) 6 non-whitespace characters; (b) 10; (c) no minimum. **Recommend (a).**
   - It drops `}`, `pass` and `else:`, but keeps `except:` (7 characters), the classic bare-except finding.
   - 10 would drop that unless the model quotes more.
   - The 005 prompt will ask for the whole line, so most quotes will be far longer anyway.
4. **Q4: The `auditor verify` CLI command.** Options: (a) build it now; (b) leave it until 005. **Recommend (a).** It's small, it makes the checker something you can try by hand ("How to see it working"), and it's a second typer command to learn on before the real `scan`.
5. **Q5: One bad finding.** Options: (a) drop only the invalid finding, with reason `invalid`; (b) reject the whole response. **Recommend (a).** One malformed finding shouldn't throw away nine good ones, and each drop is recorded and counted, so the eval still sees it. This is still "rejected, not repaired": nothing invalid is fixed up and kept.
6. **Risk: How 005 shows file contents to the model.** If `read_file` output shows line numbers as a prefix (`41: code`), models sometimes copy the prefix into the quote, and the checker would rightly drop it. Spec 005 must choose a format that keeps line numbers visibly separate from the code, and the prompt must say to quote code only. The eval will show whether it's a problem.
7. **Risk: Lines over 1,000 characters.** `read_file` shows these cut, ending in `…`, so a quote copied from the cut text won't match. This is rare in real code. If evals show it, stripping a trailing `…` from the evidence is a small follow-up.
