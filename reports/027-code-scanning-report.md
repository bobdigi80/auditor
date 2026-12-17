# Report 027: Upload findings to GitHub code scanning
Spec: `specs/027-code-scanning.md` · Branch: `spec/027-code-scanning` · Built 2026-12-17

## Summary
The Action can now upload its verified findings to GitHub code scanning, as alerts on the lines they cite. It's opt-in (`code-scanning: "true"`), and this repo's `audit-pr` workflow turns it on.
- A new model-free command, `auditor sarif`, writes the upload copy with paths from the repository root.
- Every rule now has `help`, and security findings carry a `security-severity`.
- `report.sarif` joins the artefact.

902 passed, 10 skipped. Every deliberate break failed tests, and Sarif.Multitool reports 0 errors and 0 warnings. One new pinned action (MIT), no Python dependency, no recording stale, nothing live.

**The live demo you approved (Q4) can't run as planned.** This repo has no `ANTHROPIC_API_KEY` secret and no `audit` label, so the workflow can't scan. That's why the README has always said it was never run live. See decision 2.

## Added
- `sarif.repo_prefix(path_prefix)`: normalises the scanned folder and refuses an absolute path, a drive or a `..` part.
- `render_sarif` and `sarif_json` take a keyword-only `path_prefix`.
- `sarif._rule`: rules with `help.text` and `help.markdown`; the `security` rule tagged `security`.
- `SECURITY_SEVERITY`: 8.0, 5.5 or 2.0 on `security` results.
- `auditor sarif RESULT_JSON --out FILE [--path-prefix P] [--root DIR]`.
- `action.yml`:
  - the `code-scanning` input (`"false"`);
  - the steps "Write the SARIF for code scanning" and "Upload to code scanning", both gated on it; the upload is `github/codeql-action/upload-sarif@536ab0c…` (v4.39.7), with category `auditor/<key>` and `checkout_path` at the target;
  - `report.sarif` in the artefact.
- `audit-pr.yml`: `security-events: write` and `code-scanning: "true"`.
- Tests (32 new cases):
  - `test_sarif.py`: help; `security-severity` by severity and only on security; the tag only on that rule; prefixed, normalised and percent-encoded paths; an empty prefix changes nothing; 8 refused prefixes; no absolute path with a prefix and a root;
  - `tests/test_cli_sarif.py` (new): end to end, the default output, a refused prefix, a missing file, a non-result, a bad root, each writing no file;
  - `test_workflows.py`: off by default; the write step's inputs; the upload gated, pinned, keyed and with no `ref`, `sha` or `token`; the step order; this repo turns it on.
- ADR-026.

## Changed
- `cli.comment` and `cli.sarif_command` share `_read_result`. `comment`'s messages and exit code are unchanged.
- Two existing tests changed on purpose: the permissions test now expects `security-events: write`, and the artefact test now expects four files. The security result's exact-properties assertion gained `security-severity`.
- Snapshot `report.sarif`, as predicted: `help` on six rules, the `security` tag, and `security-severity: "8.0"` on the two (high) security results. The `bug` result is unchanged.
- Docs: README (code scanning in the Action section, the workflow example, the artefact list, `auditor sarif` in the command reference), architecture, PLAN (027's row, the backlog item done, a new item for scanning `main`), and the spec status.

## Deviations from spec
1. **Failures exit 1, not 2.** The spec said `auditor sarif` would fail "with the same errors as `auditor comment`, exit 2", but `comment` exits 1 (`_fail`), so `sarif` does too. A `--root` that isn't a folder is also refused (exit 1, no file); the spec didn't mention it.
2. **The live demo is blocked:** no API key secret and no `audit` label in the repo (decision 2).

## Acceptance criteria
| Criterion | Proved by |
|---|---|
| `auditor sarif` writes repo-root, percent-encoded URIs, with context given `--root`; it refuses a bad prefix, file or non-result, writing no file | `test_cli_sarif.py` (all), `test_a_path_prefix_...`, `test_the_prefix_is_normalised_...`, `test_an_absolute_or_climbing_prefix_is_refused` |
| `scan`'s `report.sarif` changes only by `help`, the tag and `security-severity` | the snapshot diff (above); `test_an_empty_prefix_changes_nothing` |
| Every rule has `help.text` and `help.markdown` naming its `helpUri` | `test_every_rule_has_help_text_and_markdown_naming_its_link` |
| `security-severity` only on `security` results (8.0, 5.5, 2.0); the tag only on that rule | `test_security_results_carry_a_security_severity`, `test_other_results_carry_no_security_severity`, `test_only_the_security_rule_is_tagged_security` |
| No absolute path in the file or the output | `test_no_absolute_path_with_a_prefix_and_a_root`, `test_writes_repo_root_paths_with_the_code_around_them` |
| The Action's input, gated and pinned upload, category, `checkout_path`, artefact | `test_code_scanning_is_off_by_default`, `test_the_sarif_for_code_scanning_is_written_from_the_repo_root`, `test_the_upload_is_gated_pinned_and_keyed_by_folder`, `test_the_upload_comes_after_...`, `test_the_artefact_carries_all_four_reports`, `test_every_action_is_pinned_to_a_commit` |
| `audit-pr.yml` grants `security-events: write` and turns it on; forks still skipped | `test_permissions_are_minimal`, `test_this_repo_turns_code_scanning_on`, `test_forks_never_reach_the_audit_job` |
| Sarif.Multitool: 0 errors, 0 warnings | By hand (below) |
| ruff, format, pyright strict, full pytest; no recording stale | 902 passed, 10 skipped; clean |
| The live demo after merge | **Met by hand on GitHub's side** (2026-12-17, below); the workflow itself still needs an API key |

## Review findings (REVIEW_CHECKLIST.md)
- **Deliberate breaks** (`breaks027.py`, original bytes restored each time):

  | Break | Tests failed |
  |---|---|
  | drop the prefix | 3 |
  | let `..` through | 4 |
  | let an absolute prefix through | 2 |
  | `security-severity` on every category | 2 |
  | the `security` tag on every rule | 2 |
  | help text without the link | 2 |
  | no gate on the upload step | 1 |
  | the upload action unpinned | 2 |
  | code scanning on by default | 1 |
  | the SARIF written without the prefix | 1 |
  | `security-events: write` dropped | 1 |

- **Sarif.Multitool 5.10.0:** 0 errors and 0 warnings on the new snapshot, and on a prefixed file written by `auditor sarif` from the demo copy's live-run `result.json`, with `--path-prefix samples/loans/repo --root <the copy>`. Its URIs read `samples/loans/repo/loans/catalogue.py`. The notes are the same advisory ones as in 026: SARIF2002, 2003, 2009, and 2012's friendly name.
- **P1 and S6 (paths):** the prefix comes from the workflow (`inputs.path`, written by the repo's maintainer), but it's refused anyway if it could point outside the repo. Context is still read only through the checked read.
- **S3 (no strings spliced into shell):** the new step's values arrive through `env:`, and `test_no_expression_is_spliced_into_a_shell_script` covers it.
- **S7 and secrets:** the upload uses the job's `GITHUB_TOKEN` (the action's default), not the `github-token` input. The API key stays in the scan step only (`test_the_api_key_is_only_in_the_scan_steps_environment`).
- **Permissions:** `security-events: write` is the one new grant. Fork pull requests never reach the job, so it never reaches fork code.
- **D7:** `github/codeql-action` is MIT (checked with `gh api repos/github/codeql-action/license`), pinned to v4.39.7's commit.
- **P2:** no live calls in the tests or the build.
- **D1 and D6:** `repo_prefix` returns a string and raises on bad input; the CLI turns that into a clean failure. No globals.

## Risks and concerns
- **Untried against GitHub.** Everything GitHub-side is from its docs: path resolution from the repo root, the merge ref, `help.text` being required, and the fingerprints `upload-sarif` computes. The first real upload is the test. If the alerts land on the wrong lines, Q2(b) (head ref and SHA) is a two-line change.
- **The Security tab stays mostly empty** (spec risk). A new backlog item covers scanning `main`.
- **An upload failure fails the job** after the comment has posted. That's visible, and nothing is lost.

## Decisions needing approval
**Answered 2026-12-17 (PR #31, merged as `658a5bc`):**
1. Deviations 1–2 are accepted.
2. The demo: (b), the hand demo of the GitHub side.
3. Then a pause.

**The hand demo (2026-12-17):**
- Draft PR #32 (`demo/027-code-scanning`) repeats PR #16's planted bug in `examples/pr-demo`: the three-for-two offer divides by 2.
- One live Haiku scan of that folder on Ian's Claude Code login: 7 turns, 15 s, **$0.0030 estimated** (no charge on a subscription), 2 kept, 0 dropped:
  - `basket.py:41`, high, bug: "divides by two instead of three";
  - `test_basket.py:16`, medium, test gap: the test asserts the buggy amount.
- `auditor sarif --path-prefix examples/pr-demo --root <the folder>`: URIs `examples/pr-demo/basket.py` and `examples/pr-demo/test_basket.py`, regions exactly on the PR's two changed lines, and no local path in the file.
- Uploaded with `gh api POST .../code-scanning/sarifs` (gzipped, base64) to `refs/pull/32/merge` at its merge commit. The `security_events` scope wasn't needed after all: for a public repo, the classic token's `repo` scope was enough.
- Processing: `complete`, no errors; analysis "Auditor", 2 results, 6 rules, no warning.
- **Alerts:**
  - #1 `bug` (error) at `examples/pr-demo/basket.py:41`;
  - #2 `test_gap` (warning) at `examples/pr-demo/test_basket.py:16`;
  - both open, and each rule's description and help came through.
- **On the PR:** an "Auditor" check run with 2 annotations, concluding "failure" because an alert is at error level. That's code scanning's own rule, so an `error` finding will fail a PR's checks.
- Not exercised:
  - `security-severity`, since there was no security finding;
  - the workflow's steps: `upload-sarif`'s own fingerprints, category and `checkout_path`.

1. **Accept deviations 1–2?** **Recommend yes.** 1 matches `comment`. 2 is a fact about the repo, not a choice.
2. **How to try the upload live**, since the repo has no API key:
   - (a) **Set up the Action's key as the README describes.** That means a Claude Console account, a minimum of $5 in prepaid credits, the `ANTHROPIC_API_KEY` secret and the `audit` label. Then label a test pull request (about $0.01 a run). This is the only option that tests the real workflow. Secrets are yours to handle, and the credits are a new spend.
   - (b) **A hand demo of the GitHub side, as in 019:**
     - open a test pull request that changes `examples/pr-demo`;
     - scan `examples/pr-demo` locally on your Claude Code login (one Haiku run, about $0.005 estimated, no charge on a subscription);
     - write the SARIF with `auditor sarif --path-prefix examples/pr-demo`;
     - upload it to the pull request with `gh api .../code-scanning/sarifs`.

     That needs the `security_events` scope on my `gh` login (`! gh auth refresh -s security_events`), and it posts alerts on this public repo. It tests paths, help, severity and where the alerts show, but not the workflow's own steps.
   - (c) **No demo for now.** The upload's first real run happens whenever a key exists.

   **Recommend (b).** It answers the real unknowns (does GitHub place the alerts on the right lines, and show the help and severity?) for no new spend. The workflow's steps are pinned by text tests, and they use the same command.
3. **Next.** A pause, or the demo above.

## How to see it working
Free, from the clone:
```
uv run pytest tests/test_sarif.py tests/test_cli_sarif.py tests/test_workflows.py -v
uv run auditor sarif <a run>/result.json --path-prefix some/folder --root <the scanned folder> --out code-scanning.sarif
```
Every `uri` in the file then starts `some/folder/`, and the file holds no absolute path.

## Python notes
- **Keyword-only parameters** (`def sarif_json(result, root=None, *, path_prefix="")`): everything after the bare `*` must be passed by name, so `sarif_json(result, root, "x")` is a `TypeError` and calls stay readable. C# has no direct equivalent; the closest habit is naming optional arguments (`pathPrefix: "x"`).
- **`pathlib.PurePosixPath` for paths that aren't on this machine:** a "pure" path does no file-system access, and the POSIX flavour always uses `/`, even on Windows. That's right for repo paths going into a URL. `.parts` makes the `..` check exact, where a substring test would also reject a file named `a..b`. It's like `System.IO.Path`'s string helpers, with a typed result.
- **`NoReturn` makes a failing helper type-check:** `_fail` is annotated `-> NoReturn`, so pyright knows `_read_result` returns a `ScanResult` on every path that returns at all, even though the `except` branches have no `return`. It's like C#'s `[DoesNotReturn]` attribute.
- **`!r` in an f-string** (`{path_prefix!r}`) formats with `repr()`, so a prefix holding a control character or odd spacing shows escaped and quoted in the error message. There's no exact C# equivalent; it's like formatting a string as a C# literal.
