# 010: PR-comment GitHub Action — report
Spec: `specs/010-pr-comment-action.md` (approved 2026-12-10; Q1–Q4 recommendations accepted). Branch: `spec/010-pr-comment-action`.

## Summary
- **`auditor comment`** turns a scan's `result.json` into one PR comment. It's pure, with no model and no network.
  - The PR's changed files come first, by severity, and findings elsewhere go in a collapsed section.
  - The header reports the model, status, turns, tokens, estimated cost and checker drops.
  - Only findings the checker kept appear.
- **Every piece of model text is escaped as hostile.** Checked once with GitHub's own renderer, the hostile fixture produced no images, mentions, issue links, tables, comments or injected `<details>`. The only two links were our own.
- **`action.yml`**, a composite action other repos can use at a pinned commit, and **`.github/workflows/audit-pr.yml`**, which runs it when the `audit` label is added. It uses two checkouts (the scanner from `main`, the PR head as the target), skips fork PRs, and updates one comment in place.
- **`examples/pr-demo/`**: a small basket module with 5 tests, the demo's target.
- **The live demo hasn't run yet,** and can't until this PR is merged (deviation 1). Nothing live has run, and nothing has been billed.
- **Demo, 2026-12-14 (decision 2, by hand):** [the comment on demo PR #16](https://github.com/bobdigi80/auditor/pull/16#issuecomment-7691777956). A local Haiku scan of `examples/pr-demo` on my Claude login (7 turns, 12 s, estimated $0.0025, nothing billed) found the planted `items // 2` at `basket.py:41` (high) and, unprompted, that `test_basket.py:16` had been changed to lock in the wrong 900 (medium). Both findings were kept and none dropped. `auditor comment` built the comment and `gh pr comment` posted it. GitHub's renderer shows one link, the footer's, and no mentions or images. **The `audit-pr` workflow and `action.yml` have still never run live**, because there's no API key.
- **Checks:** 639 tests pass. 9 skip: the 5 symlink tests, the loans race proof, 2 swap tests Windows can't stage, and the named-pipe test. ruff and pyright strict are clean.

## Added
- `src/auditor/comment.py`:
  - `render_comment(result, *, changed=None, run_url=None)`;
  - `escape_text(text, *, limit=None, one_line=False)`, `code_span` and `code_block`;
  - `scanned_paths(changed, prefix)`;
  - constants `MAX_COMMENT_CHARS = 60_000`, `TITLE_CHARS = 120` and `TEXT_CHARS = 1_000`.
- `auditor comment RESULT_JSON [--changed FILE] [--path-prefix P] [--run-url URL] [--out FILE]`.
- `action.yml` (composite). Its steps:
  1. set up uv;
  2. install Auditor;
  3. scan, with the key only in this step's `env`;
  4. list the changed files;
  5. write the comment, and add it to the job summary;
  6. post or update it;
  7. upload `report.md` and `result.json` (14 days);
  8. fail if the scan errored.
- `.github/workflows/audit-pr.yml`: on `pull_request: [labeled]`; `permissions: contents: read, pull-requests: write`; `timeout-minutes: 15`; and a fork-notice job.
- `examples/pr-demo/` (`basket.py`, `test_basket.py`, `pyproject.toml`).
- Tests:
  - `tests/test_comment.py` (44), with a snapshot at `tests/snapshots/comment.md`;
  - `tests/test_workflows.py` (18);
  - `tests/test_pr_demo.py` (2).
- ADR-019; README "Use it on pull requests".

## Changed
- `cli.py` gains the `comment` command.
- Architecture: a "PR comments" section, the component list, and configuration (the API-key exception).
- PLAN: the 010 row, the models-and-cost exception, and the backlog escaping item marked done.

## Deviations from spec
1. **The live demo runs after merge, not inside this build.** The workflow deliberately takes the action from the default branch, so a PR can't change the scanner that holds the key. Until this PR is on `main`, there's no action there to run. After the merge, with the secret and label in place and your approval for each run, I'll open the demo PR and add the comment and its link to this report in a follow-up commit.
2. **One more workflow rule: no `${{ }}` inside `run:` scripts.** Values reach scripts only through `env:`, so a PR title or branch name can never be spliced into a shell command (GitHub's own script-injection guidance). A test enforces it over every workflow and the action, and a deliberate break proved it.
3. **Control and bidi characters are removed from model text** (the "Trojan source" trick). The spec didn't list it.
4. **`TITLE_CHARS` is 120, not 200.** The schema already caps titles at 120 (`Finding.title`), so the test couldn't build a longer one. The comment keeps its own cap anyway, in case the schema ever loosens.
5. **A run that writes no `result.json`** (a bad path, say) fails the job without posting. A run that ends in a cap or an error does post, stating its status, as the spec says.
6. **The fork-notice job.** The spec said forks are skipped "with a notice"; a separate one-step job gives the notice, because an `if:` that's false shows nothing.
7. **`tests/test_pr_demo.py`** runs the demo's own tests in a subprocess, because pytest's `testpaths` leaves `examples/` out.

## Acceptance criteria
| Criterion | Proved by |
|---|---|
| The comment renders a header, changed-file findings by severity, the collapsed rest and a footer, with no network or model | `test_the_comment_puts_changed_files_first_by_severity`, `test_the_header_reports_the_run`, `test_matches_the_snapshot`, `test_without_changed_files_every_finding_is_listed_plainly`, `test_no_findings_says_so` |
| A hostile fixture renders inert | `test_a_hostile_finding_renders_inert`; `test_escape_text_defuses_markup` (10 cases); `test_no_line_can_start_a_markdown_block` (8); `test_setext_underlines_and_indented_code_are_flattened`; `test_html_is_entity_escaped`; `test_bidi_and_control_characters_are_removed`; `test_code_block_fence_is_longer_than_any_backtick_run`; `test_code_span_survives_backticks_in_a_file_name`; `test_a_run_url_must_be_on_github` |
| Checked once with GitHub's renderer | "GitHub's renderer" below |
| Length caps hold | `test_the_comment_stays_under_the_cap` (500 findings), `test_one_line_text_has_no_newlines_and_is_capped` |
| Changed-file mapping | `test_scanned_paths_without_a_prefix`, `test_scanned_paths_with_a_prefix_drops_paths_outside_it`, `test_the_command_writes_the_comment` |
| A capped or failed scan states its status | `test_an_unfinished_scan_says_so` (5 statuses, with a hostile `status_detail`) |
| Workflow safety | `tests/test_workflows.py`: pinning, no `pull_request_target`/`workflow_run`, no expressions in scripts, the label trigger, the fork guard, permissions, the two checkouts, the key only in the scan step, the token only in `gh` steps, update in place, the time limit |
| The demo PR shows the comment | **Met by hand, 2026-12-14** ([PR #16](https://github.com/bobdigi80/auditor/pull/16#issuecomment-7691777956)): `auditor comment` + `gh pr comment`; the workflow itself is untested live (decision 2) |
| ADR-019 and docs | This branch |
| pytest, ruff and pyright pass; CI green | 639 passed, 9 skipped; clean; CI on the PR |

**Deliberate breaks** (each applied, run, and restored by writing the saved original back):
1. Drop the WORD JOINER: 9 failures.
2. A fixed three-backtick fence: 2.
3. `pull_request_target` in the workflow: 1.
4. `${{ github.event.pull_request.title }}` spliced into a script: 1.

My first version of the break script had a bug. For break 1 (whose replacement was empty), it "undid" the break by replacing the empty string, which inserted text between every character of `comment.py`. Its own check refused to call the file restored. `comment.py` had no uncommitted changes, so I restored it from its last commit with `git restore`, fixed the script to write the saved bytes back, and reran all four breaks. Nothing was lost, but it's the gotcha "undo a break the way you made it" again: an empty `old` makes `str.replace` a weapon.

## GitHub's renderer
I rendered the hostile fixture's comment (`render_comment(HOSTILE, changed=["app.py"], run_url=...)`) through `gh api markdown -f mode=gfm -f context=bobdigi80/auditor`. With a repo as context, GitHub links mentions and issue references if it can. The resulting HTML:

| Looked for | Found |
|---|---|
| `<a …>` | 2, both ours: `https://github.com/bobdigi80/auditor` and the run link |
| `<img` | 0 |
| `user-mention` / `team-mention` | 0 / 0 |
| `issue-link` | 0 |
| `<details` | 0 (the fixture has no findings outside the changed files) |
| `<table` / `<!--` | 0 / 0 |
| `<h1>`–`<h6>` | 2, both ours: "Auditor: 1 verified finding…" and "In files this PR changes" |

The model's title came out as plain text: `<strong>@team [click](https://evil.example) &lt;img src=x&gt; # heading</strong>` (word joiners removed for this report). So did its explanation: `![p](https://evil.example/p.png) see #123`.

## Review findings (REVIEW_CHECKLIST.md)
- **P3:** only `check.kept` findings are rendered.
- **P5:** the agent's tools are unchanged and offline. Posting is a workflow step (`gh`), not a tool. Auditor's Python makes no network call.
- **S3:** no shell string is built from model or PR input. Workflow values go through `env:` (deviation 2). `auditor comment` takes paths as arguments and writes a file.
- **S7:**
  - the API key is in one step's environment and passed in as an input from `secrets`;
  - both checkouts use `persist-credentials: false`;
  - the artefact holds `report.md` and `result.json` only, not `messages.jsonl`;
  - `test_public_ready.py` passed with the new files staged.
- **O1, P4:** the comment header carries tokens, turns, estimated cost and status. `max-budget` and the turn cap apply as for any scan, plus a 15-minute job timeout.
- **D7:** `actions/upload-artifact` v7.0.2 is MIT, released 2026-10-07, and pinned to `cf430e0…`.
- **P6:** `examples/pr-demo` was written for this project.

## Risks
- **The workflow can't be tested end to end before merge** (deviation 1). The scripts pass `bash -n`, the text tests cover the safety rules, and `gh pr comment --edit-last --create-if-none` exists in `gh` 2.103, but the first real run is the demo. If it fails, the fix is a small follow-up PR, and a failed run before the scan step costs nothing.
- **Same-repo PRs can edit the workflow** (spec risk; ADR-019; README).
- **`--edit-last` edits the last comment by `github-actions[bot]` on that PR.** If another workflow in the repo also comments as the bot, Auditor could overwrite its comment. This repo has none. For other repos the README could say so; I'd rather add a marker-based lookup if it ever matters.
- **Cost:** each labelled run is real money. The demo is estimated under $0.10 in total (at most 3 Haiku runs on a 3-file folder), capped at $0.50 a run.

## Decisions needing approval
**Answered 2026-12-10 (in part):**
1. Deviations 1–7 are accepted.

**Answered 2026-12-14:**
2. **No API key.** The demo runs without the Action: a local scan of the demo PR's code on my Claude login, then `auditor comment` and `gh pr comment` by hand. It's a real comment, but the workflow itself stays untested live.
3. **Yes:** marker-based comment lookup is in PLAN "Later / maybe".

1. **Accept deviations 1–7?** **Recommend yes.**
2. **Before the demo, after you merge this:**
   - (a) **add the `ANTHROPIC_API_KEY` repository secret** (Settings → Secrets and variables → Actions). I won't touch secrets;
   - (b) **the `audit` label:** create it yourself, or say yes and I'll run `gh label create audit --description "Run Auditor on this pull request (billed)"`;
   - (c) **approve the demo:** a PR adding a bug to `examples/pr-demo/basket.py` (the three-for-two offer giving every second item free: `items // 2`), labelled once. One Haiku run, estimated about $0.01–0.02 and capped at $0.50. I'll ask again before any re-run.
3. **The other repos' marker question** (see Risks): leave it for now. **Recommend yes.**

## How to see it working
```
uv run pytest tests/test_comment.py tests/test_workflows.py tests/test_pr_demo.py
uv run auditor comment <a runs/…/result.json> --out comment.md   # any earlier scan's result
```
The demo's comment: https://github.com/bobdigi80/auditor/pull/16#issuecomment-7691777956 (made by hand, decision 2).

## Python notes
- **`str.replace("", x)` inserts `x` between every character.** That's what bit the break script. C#'s `string.Replace("", x)` throws `ArgumentException` instead. Python treats the empty string as matching at every position, which is consistent, but surprising.
- **`unicodedata.category(char)`** gives the Unicode general category (`"Cc"` control, `"Cf"` format), like `char.GetUnicodeCategory()` / `UnicodeCategory.Control` and `.Format` in .NET. `escape_text` uses it to drop invisible control characters, then adds its own WORD JOINER afterwards.
- **`PurePosixPath.is_relative_to` and `relative_to`** compare paths by component, so `examples/pr-demo-other` isn't inside `examples/pr-demo`. A string `startswith` would get that wrong. .NET has `Path.GetRelativePath` but no component-wise "is under" test; you'd compare segments yourself.
- **Text tests for YAML.** With no YAML parser installed, `tests/test_workflows.py` reads the files as text with small regexes and an indent-based `run:` extractor. It's crude but deliberate: no new dependency, and it checks what a reviewer reads.
- **Typer options with `Path | None = None`** give optional file arguments with no extra code, like an optional `FileInfo?` parameter bound by System.CommandLine.
- **`model_validate_json` and `ValidationError`.** `auditor comment` loads `result.json` through the same pydantic model `scan` writes, so a hand-edited or wrong file fails with a clear message rather than a `KeyError` deep in rendering. It's the Python equivalent of `JsonSerializer.Deserialize<ScanResult>` with validation attributes.
