# 020: One Auditor comment per scanned folder
Status: Built (2026-12-14); deviations 1–3 accepted (see the report). Approved (2026-12-14). Q1–Q4: recommendations accepted (a slug plus a short hash; fix the scratch folder and the upload name here too; the folder in the heading; no hand demo).

## Goal
Let one pull request carry **one Auditor comment for each folder** the Action scans, so that a repo that audits two folders on one PR gets two comments, each updated in place, rather than two scans fighting over one. (Backlog, from spec 019, Q3; ADR-021.)

## Why it's broken today
Running the Action twice in one job, with `path: services/api` and then `path: services/web`, fails in three places, not one:

1. **The comment.** Both scans write the same fixed marker (`<!-- auditor:pr-comment -->`), so the second finds the first's comment and overwrites it. The backlog item names only this one.
2. **The result.** Both steps use `OUT=${{ runner.temp }}/auditor`. The scan step finds its result with `find "$OUT" -name result.json | head -n 1`, so the second scan can pick up the **first** scan's `result.json` and post the wrong folder's findings. This was found while reading `action.yml` for this spec.
3. **The artefact.** Both uploads are named `auditor-report`. `upload-artifact` v4 and later refuse a second artefact with the same name in one run, so the second step fails.

Two jobs (a matrix) avoid (2), because each job has its own runner, but still hit (1) and (3).

## Scope
- **A folder key.** `comment.folder_key(path_prefix) -> str` names a scanned folder. It's `""` for the whole repo, so every comment and artefact from a whole-repo scan stays exactly as it is in 019.
- **A marker per folder.** `comment.marker_for(path_prefix) -> str` gives the 019 `MARKER` for the whole repo, and `<!-- auditor:pr-comment folder=<key> -->` for a folder.
- **`render_comment(..., folder=".")`** starts with that folder's marker. For a folder, the heading also names it: `## Auditor: 3 verified findings in `services/api``, so a reader can tell two comments apart (Q3).
- **`find_own_comment(comments, author, folder=".")`** matches the comment whose **first line is exactly** that folder's marker (one trailing `\r` allowed), by `author`, newest first, as today.
- **CLI:**
  - `auditor comment` already takes `--path-prefix`; it now also picks the marker and heading from it.
  - `auditor find-comment` gets `--path-prefix` (default `""`, the whole repo).
  - A new `auditor folder-key <path-prefix>` prints the key, or `repo` for the whole repo. The Action uses it to name its scratch folder and its artefact.
- **`action.yml`:**
  - a first step runs `folder-key` and sets an output;
  - every step's `OUT` becomes `${{ runner.temp }}/auditor/<key>`, so two scans in one job never share a folder;
  - `find-comment` gets `--path-prefix "$PATH_PREFIX"`;
  - the artefact is `auditor-report` for the whole repo and `auditor-report-<key>` for a folder.
- **README:** a short "Scanning more than one folder" example, with two `uses:` steps in one job.
- **Docs:** ADR-022 (amends ADR-021's "one fixed marker, so one Auditor comment per PR"), architecture (PR comments), README, PLAN (backlog item done), journal and handoff.

## Out of scope
- **Finding comments written before this change for a folder scan.** They carry the bare 019 marker, which now means "the whole repo". So the next folder scan on such a PR adds a new comment and leaves the old one. That affects one comment that exists today: the 019 demo comment on closed PR #16, which scanned `examples/pr-demo` (Q4).
- **Two scans of the same folder on one PR,** e.g. with different models. They share a key, so the later one updates the earlier one's comment. That's what "one comment per folder" means.
- **Two runs of the workflow racing on one PR** (the label added twice quickly). Unchanged from 019.
- Running the workflow live. There's still no API key.
- Any change to the escaping of model text.

## Design

### The key
```python
def folder_key(path_prefix: str) -> str:
    """A short name for a scanned folder, safe in an HTML comment, a file name and an
    artefact name: "" for the whole repo."""
```
1. **Normalise** the path the way `scanned_paths` already does: backslashes to `/`, surrounding space stripped, then `PurePosixPath`, which drops `./` and trailing slashes. `""`, `.` and `./` are all the whole repo. `services/api`, `./services/api/` and `services\api` are one folder.
2. **Slug:** every run of characters outside `[A-Za-z0-9]` becomes one `-`, with any `-` at either end dropped, cut to 40 characters (and stripped again).
3. **Hash:** the first 8 hex digits of the SHA-256 of the normalised path, as UTF-8.
4. The key is `<slug>-<hash>`, or just `<hash>` if the slug is empty (a folder named `_`).

So `services/api` becomes `services-api-` plus 8 hex digits.

**Why a slug and a hash.** The slug makes the key readable in the Actions UI and in the raw comment. The hash keeps folders apart whose slugs collide: `services/api`, `services-api` and `Services/API` all slug alike, but they hash differently. **Why not the path itself:** an HTML comment must not contain `--` or `-->`, and an artefact name must not contain `/`, `\`, `:`, `<`, `>`, `|`, `*`, `?`, `"` or a newline (Q1).

**What the key can contain:** only `[A-Za-z0-9-]`, never `--`, never a leading or trailing `-`, and at most 49 characters. Three properties follow, and a test checks each over a few hundred hostile paths (Unicode, `-->`, `--!>`, `<!--`, newlines, spaces, backslashes, a 300-character name):
- the marker is a valid HTML comment that ends where it should;
- the key is a valid artefact name and a safe file name;
- no folder's marker is a prefix of another's, because the marker ends with ` -->` and a key holds no space.

### The marker and the lookup
- `marker_for(".")` is `MARKER`, byte for byte, so every 019 whole-repo comment is still found. A test pins it.
- `find_own_comment` compares the **whole first line**, not `startswith`. With one marker, `startswith` was enough. With many, exact comparison makes "a marker for another folder" impossible to match by construction, not only by the key's alphabet.
- Model text still can't forge a marker: `<` in model text is entity-escaped, and quoted code is fenced, so neither can be the first line (ADR-021, 019 deviation 1). The forge test is extended to a folder marker.

### The scratch folder and the artefact
A new first step, after `setup-uv` and the install:
```yaml
- name: Name this scan
  id: key
  shell: bash
  working-directory: ${{ github.action_path }}
  env:
    PATH_PREFIX: ${{ inputs.path }}
  run: echo "key=$(uv run --no-dev auditor folder-key "$PATH_PREFIX")" >> "$GITHUB_OUTPUT"
```
- Every later step gets `OUT: ${{ runner.temp }}/auditor/${{ steps.key.outputs.key }}`. That's inside `env:`, never in `run:`, which the existing test enforces. The scan step creates the folder. The whole repo uses `auditor/repo`: a folder's key always ends in 8 hex digits after a `-`, so no folder's key can be `repo`.
- The scan's `find "$OUT" -name result.json` now searches only this scan's own folder. The whole repo also gets a subfolder, rather than `auditor/` itself, so that a whole-repo scan's `find` can never descend into a folder scan's results.
- The upload's `name:` is `auditor-report` when the key is empty and `auditor-report-<key>` otherwise, and its `path:` is `${{ runner.temp }}/auditor/<key>/*/...`. These are `with:` values, not shell, so an expression there is fine.

**Why `folder-key` is a command:** as in 019, logic inside `action.yml` can only be checked by reading it, while Python gets tests. The shell only copies the printed key into an output.

## New dependencies needing approval
None. `hashlib` is in the standard library.

## Live API use and cost
None. No model runs, and no comment is posted unless you say yes to Q4.

## Acceptance criteria
- [ ] `folder_key`:
  - is `""` for `""`, `.`, `./` and whitespace;
  - is equal for `a/b`, `./a/b/` and `a\b`;
  - differs for `services/api`, `services-api` and `Services/API`;
  - is the hash alone for `_`.
- [ ] Over a few hundred hostile paths (a seeded generator, so the test is deterministic), every non-empty key matches `[A-Za-z0-9]+(-[A-Za-z0-9]+)*`, is at most 49 characters, and is a valid artefact name.
- [ ] `marker_for(".") == MARKER`. A folder's marker is `<!-- auditor:pr-comment folder=<key> -->`, and no folder's marker is a prefix of another's.
- [ ] `render_comment`:
  - starts with the folder's marker;
  - names the folder in the heading (escaped as a code span) when it isn't the whole repo, and only then;
  - is unchanged for the whole repo: **the existing comment snapshot doesn't move.**
- [ ] A finding whose text and quote carry a folder marker still yields that marker only as the first line.
- [ ] `find_own_comment`:
  - finds a folder's comment and ignores the whole repo's, and the reverse;
  - ignores another folder's comment;
  - still ignores other authors' comments and malformed items (the 019 tests stand);
  - matches a first line ending in `\r`.
- [ ] `auditor find-comment --path-prefix` and `auditor comment --path-prefix` pick the right marker. `auditor folder-key` prints the key, or `repo`, and exits 0.
- [ ] `action.yml`:
  - has the "Name this scan" step;
  - every `OUT` sits under the key;
  - `find-comment` gets `--path-prefix`;
  - the artefact name depends on the key;
  - every value still comes through `env:`;
  - the marker text isn't in `action.yml`.
- [ ] ADR-022, architecture, README (with the two-folder example, and still saying the workflow hasn't run live), PLAN, journal and handoff updated.
- [ ] pytest, ruff (lint and format, Markdown code blocks included) and pyright pass.

## Test plan
Tests first, in `tests/test_comment.py`:
- the key cases;
- the seeded hostile-path property test;
- the marker and no-prefix rules;
- the heading with and without a folder;
- the unchanged snapshot;
- the folder forge case;
- `find_own_comment` across folders and the whole repo.

CLI tests (typer `CliRunner`) for `folder-key` and for `--path-prefix` on `find-comment`. In `tests/test_workflows.py`, the `action.yml` text checks.

For the review, three deliberate breaks:
- make `marker_for` ignore the folder: the "another folder's comment" test must fail;
- go back to `startswith`: a test with a crafted first line, `MARKER` followed by more text, must fail;
- drop the hash from the key: the collision test must fail.

## Risks and open questions
- **Q1. How a folder is named in the marker.** Options:
  - (a) a slug plus a short hash, built in Python (above);
  - (b) the path itself, percent-encoded, with `-` encoded too so `--` can't appear (`services/api` → `services/api`, but `pr-demo` → `pr%2Ddemo`); readable, but it isn't a safe artefact name, so the Action would need a second scheme for that;
  - (c) a hash only: safe everywhere, but unreadable in the Actions UI;
  - (d) a new action input, `comment-key`, set by hand for each folder: explicit, but easy to forget, and two steps that forget it collide again.

  **Recommend (a).** One key serves the marker, the scratch folder and the artefact. Its alphabet is small enough to test exhaustively, and a person can still read it.
- **Q2. The two problems the backlog didn't name** (the shared scratch folder and the artefact name). Options:
  - (a) fix them here;
  - (b) only the comment here, and the others as a later spec.

  **Recommend (a).** Fixing only the marker would let a two-folder workflow post two comments, one of them possibly with the wrong folder's findings, and then fail on the upload. It's not useful until all three are fixed.
- **Q3. Naming the folder in the heading.** Options:
  - (a) name it, only for a folder scan;
  - (b) leave the heading as it is; the marker is invisible, so two comments would look alike.

  **Recommend (a).** It changes nothing for whole-repo comments, so the snapshot stays put.
- **Q4. A hand demo.** Options:
  - (a) after merge, post one folder-marked comment on closed demo PR #16 by hand, then update it, asking you before each post;
  - (b) no demo.

  **Recommend (b).** The API calls are 019's, already proven live, and what's new is pure Python, covered by tests. Demo PR #16 would just get a third Auditor comment, since its 019 comment has the bare marker. The workflow still won't have run end to end either way, and the README keeps saying so.
