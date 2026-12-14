# 019: Marker-based PR-comment lookup
Status: Built (2026-12-14); hand demo done on PR #16 the same day. Deviation 1: the marker can appear inside the evidence fence (see the report). Approved (2026-12-14). Q1–Q4: recommendations accepted (a `comment-author` input; the lookup in Python; one fixed marker; a hand demo on PR #16 after merge, asking before each post).

## Goal
Make the PR-comment Action update **only its own comment**. Today the post step uses `gh pr comment --edit-last --create-if-none`, which edits the last comment written by the token's user. With the default `GITHUB_TOKEN`, that user is `github-actions[bot]`. In a repo where another workflow also comments as the bot, Auditor could overwrite that workflow's comment. (Backlog, from the spec 010 report, decision 3; approved 2026-12-14.)

## Scope
- **A marker.** Every comment `render_comment` writes starts with one fixed line, `<!-- auditor:pr-comment -->`. It's an HTML comment, so GitHub doesn't render it.
- **A pure lookup.** `comment.find_own_comment(comments, author) -> int | None` returns the id of the newest comment written by `author` whose body starts with the marker, or `None`.
- **Two CLI additions** (Q2):
  - `auditor find-comment <comments.json> --author <login>`: reads what `gh api --paginate .../issues/<n>/comments` printed and prints the id or nothing. It exits 0 either way, and 2 on unreadable input.
  - `auditor comment ... --json-out <path>`: also writes the comment as an API request body, `{"body": "..."}`.
- **`action.yml`'s post step:**
  - lists the PR's comments into a file;
  - runs `find-comment`;
  - if an id came back, updates that comment with `gh api --method PATCH repos/$GITHUB_REPOSITORY/issues/comments/$ID --input comment.json`;
  - otherwise creates one with `gh pr comment --body-file`.

  Values reach the script through `env:` only, as today.
- **A new action input, `comment-author`**, defaulting to `github-actions[bot]` (Q1). It's documented in the README for anyone using another token.
- Docs: ADR-021 (it amends ADR-019's "updated in place (`--edit-last`)"), architecture (PR comments), README ("Use it on pull requests"), PLAN (backlog item done), journal and handoff.

## Out of scope
- Several Auditor comments on one PR, e.g. one per scanned folder (Q3).
- Finding or migrating comments written before this change. The one on demo PR #16 has no marker, so a later run there would add a new comment rather than edit it.
- Any change to what the comment says or how model text is escaped. The marker is added by our code, outside any escaped text.
- Running the workflow live. There's still no API key, so the Action's end-to-end run stays untested (README and ADR-019 say so). A hand demo of the post step, with no model run, is Q4.

## Design

### Why model text can't forge the marker
`escape_text` entity-escapes `<` in everything the model wrote (spec 010), and quotes sit inside code fences. So `<!--` can't appear in a rendered comment from model text. The marker can only come from `render_comment` itself. A test renders a hostile finding whose title, explanation, fix and evidence all contain the marker. It asserts the comment has the marker exactly once, as the first line.

### The lookup
```python
MARKER = "<!-- auditor:pr-comment -->"


def find_own_comment(comments: Iterable[Mapping[str, object]], author: str) -> int | None:
    """The newest comment by `author` that starts with MARKER, or None."""
```
- It matches on **both** the author and the marker:
  - the author check stops Auditor editing a comment someone else wrote that happens to start with the marker (anyone can type an HTML comment). With `pull-requests: write`, the token might be allowed to edit it;
  - the marker check stops it editing another workflow's bot comment, which is the bug this spec fixes.
- "Newest" means the largest `created_at`, with the largest id breaking ties. It doesn't depend on list order.
- Malformed items (no `user`, a non-string `body`, a non-integer `id`) are skipped, never trusted.

`find-comment` reads the raw output of `gh api --paginate`, which is several JSON arrays back to back, one per page. It uses `json.JSONDecoder.raw_decode` in a loop. Each value must be a list of objects, and anything else is an error. This avoids depending on how `gh --jq` lays out its output.

### Why a JSON body for the update
`gh api -F body=@file` would read the file, but `gh` applies magic conversion and `{owner}`/`{repo}` placeholder substitution to `-F` values. A comment quoting code with `{repo}` in it could be altered. `--input comment.json` sends the bytes as they are. `json.dumps` writes it, with `ensure_ascii=False` so the WORD JOINERs stay one character each.

### The post step
```yaml
- name: Post or update the comment
  shell: bash
  working-directory: ${{ github.action_path }}
  env:
    GH_TOKEN: ${{ inputs.github-token }}
    PR: ${{ inputs.pr-number }}
    AUTHOR: ${{ inputs.comment-author }}
    OUT: ${{ runner.temp }}/auditor
  run: |
    gh api --paginate "repos/$GITHUB_REPOSITORY/issues/$PR/comments" > "$OUT/comments.json"
    id=$(uv run --no-dev auditor find-comment "$OUT/comments.json" --author "$AUTHOR")
    if [ -n "$id" ]; then
      gh api --method PATCH "repos/$GITHUB_REPOSITORY/issues/comments/$id" \
        --input "$OUT/comment.json" > /dev/null
    else
      gh pr comment "$PR" --repo "$GITHUB_REPOSITORY" --body-file "$OUT/comment.md"
    fi
```
`id` is printed by our own code as digits only, and a test pins that, so it's safe in the URL. The "Write the comment" step adds `--json-out "$OUT/comment.json"`.

## New dependencies needing approval
None. `gh` and `jq` are already on GitHub's runners, and this doesn't use `jq`.

## Live API use and cost
None. No model runs. If Q4 is (a), the hand demo posts or edits one comment on demo PR #16, with your go-ahead at the time. It reuses the earlier demo's `result.json` in gitignored `runs/`, so no model runs then either.

## Acceptance criteria
- [ ] Every rendered comment starts with `MARKER` on its own line, exactly once, including for unfinished scans and scans with no findings. The comment snapshot is updated for the one new line only.
- [ ] A finding whose every text field and quote contains the marker still yields exactly one marker, the first line.
- [ ] `find_own_comment`:
  - returns the newest matching id;
  - ignores comments by others that carry the marker, and the author's comments that don't;
  - returns `None` when there's no match;
  - skips malformed items.
- [ ] `auditor find-comment`:
  - reads multi-page `--paginate` output (several arrays back to back, pretty or compact);
  - prints the id or nothing, and exits 0;
  - on input that isn't arrays of objects, exits 2 with a message and prints nothing to stdout.
- [ ] `auditor comment --json-out` writes `{"body": <the same text as --out>}` as UTF-8 JSON, which round-trips to the identical string.
- [ ] `action.yml`:
  - no longer uses `--edit-last`;
  - has the `comment-author` input, defaulting to `github-actions[bot]`;
  - its post step uses `find-comment`, `--input` and `comment.json`;
  - every value still comes through `env:` (the existing tests);
  - the marker string in `comment.py` isn't duplicated in `action.yml`, which only calls the CLI.
- [ ] ADR-021, architecture, README, PLAN, journal and handoff updated. The README still says the workflow hasn't run live.
- [ ] pytest, ruff (lint and format) and pyright pass.

## Test plan
Tests first in `tests/test_comment.py`:
- the marker line;
- the hostile-marker case;
- `find_own_comment` on hand-built comment lists;
- `--json-out` round-trip.

`find-comment` gets CLI tests (typer `CliRunner`) on fixture text shaped like `gh api --paginate` output: two pages, pretty and compact, empty, and garbage. `tests/test_workflows.py` gets the `action.yml` text checks. For the review, two deliberate breaks:
- drop the author check: the "someone else's marker" test must fail;
- drop the marker check: the "another bot comment" test must fail.

## Risks and open questions
- **Q1. How the action knows its own author.** Options:
  - (a) an input, `comment-author`, defaulting to `github-actions[bot]`;
  - (b) ask the API who the token is (`gh api user` fails for `GITHUB_TOKEN`; GraphQL `viewer` may work for app tokens, but I can't verify that without a live run);
  - (c) the marker only, no author check.

  **Recommend (a).** It's deterministic and testable, and right for the default token. (b) depends on behaviour I can't check here. (c) would let anyone who types the marker get their comment overwritten.
- **Q2. Where the lookup lives.** Options:
  - (a) Python (`find-comment`), unit-tested;
  - (b) a `jq` filter inside `action.yml`.

  **Recommend (a).** The action can't run live, so logic inside it can only be checked by reading. In Python, every case is a test.
- **Q3. One comment per PR, or one per scanned folder.** Options:
  - (a) one fixed marker;
  - (b) a marker that includes the scanned path.

  **Recommend (a)** for now, with (b) in the backlog. The workflow scans one folder, and a path in an HTML comment would need its own escaping (`--`, `>`).
- **Q4. A hand demo of the post step.** Options:
  - (a) after merge, run the new post step's commands by hand against closed demo PR #16, twice: the first creates a marked comment, and the second edits it in place. I'd ask you before each, since it posts publicly;
  - (b) no demo; the README keeps saying the Action hasn't run live.

  **Recommend (a).** It proves the lookup and the PATCH against the real API, for free, without the API key. The workflow file itself still won't have run, and the README keeps saying so.
