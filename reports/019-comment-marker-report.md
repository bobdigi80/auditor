# 019: Marker-based PR-comment lookup — report
Spec: `specs/019-comment-marker.md` (approved 2026-12-14; Q1–Q4 recommendations accepted). Branch: `spec/019-comment-marker`.

## Summary
- Every Auditor PR comment now starts with a hidden marker, `<!-- auditor:pr-comment -->`.
- The Action updates only a comment that has **both** the marker and the expected author (the new `comment-author` input, default `github-actions[bot]`). Otherwise it creates one. `--edit-last` is gone, so another workflow's bot comment can't be overwritten.
- The lookup is in Python (`comment.find_own_comment`, `auditor find-comment`) and fully unit-tested. The update sends a JSON body (`auditor comment --json-out`) through `gh api --method PATCH --input`.
- **Found in the build** (deviation 1): the marker *can* appear a second time, inside the evidence code fence, when the scanned code itself contains that string. There it's inert, and the lookup only reads the start of a body. The spec's "exactly once" is now "exactly once outside code, as the first line".
- No live runs and no new dependencies. ADR-021 added.
- **Checks:** 707 tests (30 new). Locally 698 passed and 9 skipped (the usual Windows skips). ruff, ruff format and pyright strict are clean.
- **The hand demo (Q4) is done** (2026-12-14, after the merge, on your go-ahead): [the comment](https://github.com/bobdigi80/auditor/pull/16#issuecomment-7698037502). Details below.

## Added
- In `comment.py`:
  - `MARKER`;
  - `CommentListError`;
  - `parse_comment_pages`, which reads `gh api --paginate` output: JSON arrays back to back, pretty or compact;
  - `find_own_comment`.
- The CLI command `auditor find-comment COMMENTS_JSON --author LOGIN`. It prints the id or nothing and exits 0, or 2 on bad input.
- The `--json-out` option on `auditor comment`. It writes `{"body": ...}` as UTF-8 with `ensure_ascii=False`.
- The `comment-author` input in `action.yml`.
- **ADR-021.**
- **Tests:**
  - `tests/test_comment.py`, 27:
    - the marker line;
    - forging the marker from every model field;
    - newest wins, and ties go to the larger id;
    - another bot comment without the marker is left alone, which is the bug this spec fixes;
    - someone else's marked comment is left alone;
    - the marker must start the body;
    - an empty list;
    - 8 malformed items;
    - `find-comment` over two pages (compact and pretty), over empty input, and refusing 5 kinds of bad input;
    - a missing `--author`;
    - the `--json-out` round trip.
  - `tests/test_workflows.py`, 3 in place of 1:
    - the post step;
    - the `comment-author` default;
    - the marker living only in Python.

## Changed
- `render_comment` puts `MARKER` first. The comment snapshot gains that one line and nothing else.
- `action.yml`:
  - "Write the comment" adds `--json-out`;
  - "Post or update the comment" lists the comments, runs `find-comment`, then either sends the PATCH or creates a comment. It now runs in the action's folder, so `uv run` finds Auditor.
- Existing comment tests that checked the first line now expect the marker first. The hostile-text test looks at the text between the marker and our footer.
- Docs: architecture (PR comments), README ("Use it on pull requests"), PLAN (the spec row, the backlog item done, and a new backlog item: one comment per scanned folder), the spec's status, journal and handoff.

## Deviations from spec
1. **The marker can appear inside the evidence code fence.** The spec said model text can't produce it, and that a hostile finding yields "exactly once". The test written first failed: the evidence is a verified quote of the repo's code, and `code_block` shows it as it is, inside a fence.
   - On GitHub, a fenced `<!-- ... -->` renders as visible text, not a comment.
   - `find_own_comment` only checks whether a body *starts* with the marker, so an occurrence inside a fence can't be mistaken for Auditor's comment.
   - The test now asserts: the comment starts with the marker; the marker occurs exactly once outside code fences; there's no `<!--` anywhere else outside code; and the lookup still finds the comment.
   - Escaping the quote instead would break ADR-005's promise that evidence is shown exactly as found.
2. **`find_own_comment` takes `Iterable[object]`**, not `Iterable[Mapping[str, object]]`. Its job includes skipping items that aren't objects at all, so the wider type is the honest one, and the test that passes a string needs no type-ignore.
3. **The post step gained `working-directory: ${{ github.action_path }}`.** The spec's YAML sketch left it out, but `uv run` needs the action's own project. It's an expression in a `with`-level key, not in a `run:` script, so the env-only rule still holds (and its test passes).
4. **The bad-input test checks 5 cases,** including a nested array and trailing text, which is a little beyond the spec's "garbage".

## Acceptance criteria
| Criterion | Proved by |
|---|---|
| Every comment starts with `MARKER`, once; snapshot +1 line | `test_every_comment_starts_with_the_marker` (findings, none, error); `git diff tests/snapshots/comment.md`: one added line |
| A hostile finding still yields one marker, first (as amended by deviation 1) | `test_model_text_cant_forge_the_marker` (with and without changed files) |
| `find_own_comment`: newest, ignores others' marked and the author's unmarked comments, `None` on no match, skips malformed items | `test_finds_the_newest_marked_comment_by_the_author`, `test_a_tie_on_time_goes_to_the_larger_id`, `test_someone_elses_marked_comment_is_left_alone`, `test_another_bot_comment_without_the_marker_is_left_alone`, `test_the_marker_must_start_the_body`, `test_nothing_to_find`, `test_malformed_comments_are_skipped` ×8 |
| `find-comment` reads multi-page output; prints id or nothing, exit 0; bad input exits 2 with empty stdout | `test_find_comment_reads_several_pages[compact/pretty]`, `test_find_comment_prints_nothing_when_there_is_none` ×3, `test_find_comment_refuses_what_isnt_pages_of_comments` ×5 |
| `--json-out` round-trips the same text | `test_the_command_writes_the_request_body` (on the hostile fixture, WORD JOINERs written as themselves) |
| `action.yml`: no `--edit-last`; `comment-author` default; `find-comment` + `--input`; env only; marker not duplicated | `test_only_auditors_own_comment_is_updated`, `test_the_comment_author_defaults_to_the_actions_bot`, `test_the_marker_lives_in_python_only`, `test_no_expression_is_spliced_into_a_shell_script[action.yml]` |
| ADR-021 and docs; README still says not run live | ADR-021; architecture, README (the "Not yet run live" note kept), PLAN, journal, handoff |
| pytest, ruff, pyright | 698 passed, 9 skipped; ruff and format clean; pyright 0 errors |

**Tests first:** every new comment and workflow test failed before the implementation, at import or on assertion. After it, one still failed: the forge test (deviation 1). A workflow test then caught my own YAML comment mentioning `--edit-last`, so I reworded the comment.

**Deliberate breaks** (by script, with the original bytes written back afterwards):
| Break | Failed |
|---|---|
| No author check | 1: someone else's marked comment |
| No marker check | 2: another bot comment; the marker must start the body |
| Marker anywhere in the body | 1: the marker must start the body |
| Oldest instead of newest | 4: newest, the tie, and both multi-page CLI cases |
| No marker in the comment | 5: two first-line tests, the snapshot, the marker test and the forge test |

The author check fails exactly one test. That isn't a sign of logic living in two places: it's one condition, and that test is dedicated to it. The break script first crashed reading pytest's output on the Windows console (a non-UTF-8 byte). It now decodes with `errors="replace"`, and the file was confirmed restored.

## Review findings (REVIEW_CHECKLIST.md)
- **S3:** no string-built commands from model input. The shell gets the comment only as a file (`--body-file`, `--input`). The id in the PATCH URL is printed by `find-comment` as an `int` and nothing else (`type(id_) is int`; `True` is rejected).
- **S7 / O2:** no secrets. `GH_TOKEN` stays in the post step's `env`, and `test_the_github_token_is_only_where_gh_needs_it` still holds.
- **P3:** unchanged. Only kept findings are rendered, and the marker is our text, not the model's.
- **D4:** `find-comment` fails fast with exit 2 on bad input. Under `bash -e` in the action, that fails the step instead of creating a duplicate comment.
- **D1:** `find_own_comment` returns `int | None`, and parsing raises a typed `CommentListError`.
- **ADR-019's untested-live caveat still stands.** The README and ADR-021 say so.
- **Caught by CI, not by me:** the first PR run failed `ruff format --check`. Ruff also formats Python code blocks in Markdown, and the spec's sketch needed one more blank line. Locally I had checked only `src tests`, following a handoff gotcha I'd written earlier the same day. That gotcha now says to run the check with no paths, as CI does. Fixed in `1ec2c24`, and CI passes.

## Risks
- **The shell lines are untested live:** `gh api --paginate` and the PATCH call. The Python they hand off to is tested, and the hand demo (Q4) will exercise those exact commands against the real API.
- **Comments made before 019 have no marker.** The next run on such a PR adds a new comment, leaving the old one as it was.
- **A PAT-based setup that forgets `comment-author`** would never find its own comment, so it would add a new one each run. That's noisy but harmless, and the README says to set it.

## Decisions needing approval
**Answered 2026-12-14:** PR #19 merged; CI passed.
1. Deviations 1–4 are accepted.
2. The hand demo on PR #16: go ahead.
3. Next: publish a post.

1. **Accept deviations 1–4?** **Recommend yes.** Deviation 1 corrects the spec to what's true and still safe. 2–4 are small.
2. **After you merge, the hand demo (Q4):** run the post step's commands by hand on closed demo PR #16, using the earlier demo's saved `result.json` (no model run).
   - The first run finds no marked comment, so it **creates a new comment**.
   - The second **edits that same comment** in place.
   - I'll ask before each one, because each changes a public page.
3. **Next.** The free backlog is now done except the per-folder marker. The remaining options:
   - (a) the Sonnet effort sweep (live: I'd estimate the usage first);
   - (b) publish a post;
   - (c) the per-folder marker;
   - (d) the rooms capacity hole.

   **Recommend (b)**, once the demo is done. There are four drafts and several new angles from today.

## The hand demo (2026-12-14)
This ran the merged post step's commands by hand on closed demo PR #16, as `bobdigi80` (so `--author bobdigi80`, not the bot). It used the 010 demo's saved scan (`runs/20261214-0803-pr-demo/result.json`), so no model ran.
1. `auditor comment ... --out comment.md --json-out comment.json`. The comment is 1,611 characters, starts with the marker, and has no local paths or personal details.
2. **Run 1:**
   - PR #16 had 2 comments, both by `bobdigi80`. One is the 010 demo's Auditor comment, which has no marker.
   - `find-comment` printed nothing, so the unmarked comment by the same author was left alone, as designed.
   - `gh pr comment --body-file` created [comment 7698037502](https://github.com/bobdigi80/auditor/pull/16#issuecomment-7698037502), and the PR then had 3 comments.
3. **Run 2:**
   - `find-comment` printed `7698037502`.
   - `gh api --method PATCH --input comment.json` updated it: `updated_at` went from 12:00:00Z to 12:00:13Z.
   - The PR still had 3 comments.
   - The live body equals the sent body (1,611 of 1,611 characters, compared as JSON).
4. **Rendered by GitHub** (`body_html`): the marker is gone, the comment starts at its heading, and there's one link (the footer's).

What this doesn't prove: the workflow file itself. With no API key, `audit-pr` has still never run end to end.

## How to see it working
```
uv run pytest tests/test_comment.py -k "marker or own or find_comment" -v
uv run auditor comment runs/<scan>/result.json --out c.md --json-out c.json   # c.md starts with the marker
gh api --paginate repos/bobdigi80/auditor/issues/16/comments > comments.json
uv run auditor find-comment comments.json --author bobdigi80                 # prints nothing: no marked comment yet
```

## Python notes
- **`json.JSONDecoder().raw_decode(text, pos)`** parses one JSON value starting at `pos` and returns it with the index where it ended. Looping over it reads several values back to back, which `json.loads` refuses. In .NET, it's `Utf8JsonReader` with `SupportMultipleContent = true`.
- **`type(x) is int` rather than `isinstance(x, int)`:** `bool` is a subclass of `int` in Python, so `isinstance(True, int)` is true. An id of `true` would otherwise pass. C# has no such trap, because `bool` and `int` are unrelated types.
- **`typing.cast`** tells pyright what a value is without checking anything at run time, like an unchecked cast. It's used here after `isinstance(item, Mapping)`, because pyright narrows to `Mapping[Unknown, Unknown]`, which strict mode won't accept.
- **`json.dumps(..., ensure_ascii=False)`** writes non-ASCII characters as themselves instead of `\uXXXX` escapes. It's like `JavaScriptEncoder.UnsafeRelaxedJsonEscaping` in `System.Text.Json`. Either form is valid JSON, but this keeps the body readable and the WORD JOINERs one character each.
- **`@app.command("find-comment")`** gives a typer command a hyphenated name. Without it, typer derives the name from the function (`find_comment`, shown as `find-comment` in recent typer versions anyway). Being explicit pins it, much like `[Command("find-comment")]` in `System.CommandLine`'s attribute-based APIs.
- **The walrus operator in a `while`** (`while (position := _skip_space(text, position)) < len(text):`) advances and tests in one expression. It's the Python version of `while ((pos = Skip(text, pos)) < text.Length)`.
