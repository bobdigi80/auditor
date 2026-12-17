# 027: Upload findings to GitHub code scanning
Status: Built (2026-12-17); deviations 1–2 accepted (see the report). Approved (2026-12-17). Q1–Q4: recommendations accepted (opt-in `code-scanning` input; the default merge ref; `security-severity` and the `security` tag for security only; the live demo after merge, about $0.005–0.01).

## Goal
When the Action audits a pull request, it can also upload the verified findings to GitHub code scanning. Each finding then shows as an alert on the lines it cites, in the pull request's checks and "Files changed" view, beside CodeQL's alerts, and an alert closes itself once a later scan stops finding it. `report.sarif` joins the Action's artefact.

## Scope
1. **`auditor sarif`:** a new command that writes a scan's SARIF from its `result.json`, with paths made relative to the repository root (`--path-prefix`, as `auditor comment` takes). It calls no model and no network.
2. **`help` per rule:** `help.text` and `help.markdown`. GitHub's docs say `help.text` is required and show `help.markdown` in the alert. Spec 026 (Q1) put this off until now.
3. **`security-severity`** on results in the `security` category, and a `security` tag on that rule, so GitHub ranks them as security alerts (Q3).
4. **The Action:**
   - a `code-scanning` input, `"false"` by default;
   - when it's `"true"`, two steps: `auditor sarif`, then `github/codeql-action/upload-sarif` with the folder key as the category;
   - `report.sarif` added to the artefact either way.
5. **This repo's `audit-pr` workflow:** `security-events: write` and `code-scanning: "true"`.
6. Docs: README (the Action section, the `auditor sarif` command), architecture, an ADR, PLAN, the report and the journal.

## Out of scope
- Scanning the default branch on push or on a schedule. Each run costs money. Without it, alerts live on pull requests, and the repo's Security tab (which tracks the default branch) stays mostly empty. See the risks.
- Changing repository settings. A read-only check (`GET /code-scanning/analyses`) on this public repo answered "no analysis found", not "not enabled", so code scanning looks available already. If the first upload says otherwise, I stop and ask.
- `partialFingerprints`: `upload-sarif` computes them from the checked-out files.
- Pascal-case rule names, OWASP/CWE tags, and any change to the findings schema, the checker, the prompts or the tools. No recording goes stale.

## Design

### `auditor sarif`
```
auditor sarif RESULT_JSON [--path-prefix DIR] [--root SCANNED_DIR] --out FILE
```
- It reads and validates `result.json` with the same errors as `auditor comment`: "Can't read ..." or "... isn't a scan result", exit 2.
- `--path-prefix` is the scanned folder relative to the repo root, normalised by `comment._folder` (`./a/b/`, `a\b` → `a/b`). It's refused if it's absolute, or if it holds a `..` part or a drive. Each result's `uri` becomes `quote(prefix/file)`. The empty prefix (the whole repo) leaves paths as they are.
- `--root` is the scanned folder on disk. With it, results get their `contextRegion` (spec 026) through the checked read. Without it, they don't.
- `render_sarif` gains `path_prefix: str = ""`, so `scan`'s `report.sarif` is unchanged (prefix `""`, paths relative to the scanned folder, which is what the VS Code viewer needs).
- The written file is the same JSON `sarif_json` makes. Nothing in it is absolute (the existing test, re-run with a prefix).

### Rule `help`
Each rule gains `"help": {"text": ..., "markdown": ...}`, built from our own `RULES` text: the full description, then a line pointing to the README section. The `markdown` version links the section with the `helpUri`, and the `text` version gives the URL in plain text. Rule texts are ours, so nothing model-written goes into Markdown here.

### `security-severity` (Q3)
- Results whose category is `security` get `properties["security-severity"]`: `"8.0"` for high, `"5.5"` for medium, `"2.0"` for low. These sit in GitHub's high, medium and low bands; nothing maps to critical (9.0+).
- The `security` rule gets `properties.tags: ["security"]`.
- Other categories carry neither, so GitHub shows them by `level` (error, warning, note) as today.

### The Action
New input:
```yaml
code-scanning:
  description: >-
    "true" to also upload the verified findings to GitHub code scanning. The calling job needs
    `security-events: write`. Off by default.
  default: "false"
```
New steps, after "Write the comment", when `inputs.code-scanning == 'true'`:
1. **Write the SARIF for code scanning:** `auditor sarif "$RESULT" --path-prefix "$PATH_PREFIX" --root "$SCAN_PATH" --out "$OUT/code-scanning.sarif"`.
2. **`github/codeql-action/upload-sarif@536ab0cf61cdc964bbc218ac93b5274e7c297b2c`** (v4.39.7, MIT), with:
   - `sarif_file: $OUT/code-scanning.sarif`;
   - `category: auditor/<folder key>`, so two folders don't overwrite each other (spec 020);
   - `checkout_path: ${{ github.workspace }}/${{ inputs.target-dir }}`, so the action reads the pull request's checked-out files to compute fingerprints;
   - no `ref` or `sha` (Q2), so on `pull_request` it uses the merge ref and commit, the standard path for pull-request alerts.

   It runs with the job's own `GITHUB_TOKEN` (the action's default), not the `github-token` input.

The artefact's path list gains `report.sarif`. The upload steps run before "Fail if the scan errored", like the comment. A capped scan uploads the findings it kept, and its comment says it was capped.

`audit-pr.yml` gains `security-events: write` in `permissions` and `code-scanning: "true"` in the `with:` block. Fork pull requests are still never audited (the job's `if`), so the permission never reaches fork code.

### Tests
- `tests/test_sarif.py`:
  - prefixed URIs;
  - an empty prefix changes nothing;
  - the prefix is normalised, and an absolute, `..` or drive prefix is refused;
  - every rule has `help.text` and `help.markdown`, both naming its `helpUri`;
  - `security-severity` only on security results, with the three values;
  - the `security` tag only on that rule;
  - no absolute path with a prefix.
- `tests/test_cli_sarif.py` (new): the command end to end on a written run. It covers the prefix and `--root` context, a bad file, a non-result, and a refused prefix (exit 2, no file written).
- `tests/test_workflows.py`:
  - the new input defaults to `"false"`;
  - the upload step is pinned by full SHA, gated on the input, and gets the folder-key category and `checkout_path`;
  - the artefact lists `report.sarif`;
  - `audit-pr.yml` has `security-events: write` and passes `code-scanning: "true"`;
  - the job's fork check is unchanged.
- Snapshot: `tests/snapshots/report.sarif` gains `help` on six rules, the `security` tag, and `security-severity` on the security result(s). I'll predict this before regenerating.

## New dependencies needing approval
| Package | Version | Licence | Why |
|---|---|---|---|
| `github/codeql-action/upload-sarif` (a GitHub Action, not a Python package) | v4.39.7, pinned to `536ab0cf61cdc964bbc218ac93b5274e7c297b2c` | MIT | uploads the SARIF to code scanning; runs only in the Action, only when `code-scanning` is `"true"` |

## Live API use and cost
- **The build:** none. Tests use files, fakes and workflow text.
- **The demo, after merge, with your go-ahead (Q4):** the workflow takes the Action from the default branch, so it can only be tried live after merging. Add the `audit` label to a test pull request that changes `examples/pr-demo`. That's one Haiku scan billed to the repo's `ANTHROPIC_API_KEY` secret: about $0.005–0.01, under the Action's $0.50 cap. It also posts the comment and uploads the alerts to this public repo.

## Acceptance criteria
- [ ] `auditor sarif` writes SARIF whose URIs are relative to the repo root (prefix plus file), percent-encoded, with context when given `--root`. It refuses an absolute, `..` or drive prefix, and a bad or non-result file, with exit 2 and no file.
- [ ] `scan`'s `report.sarif` is unchanged apart from `help`, the `security` tag and `security-severity`.
- [ ] Every rule has `help.text` and `help.markdown`, made from our text, each naming the rule's `helpUri`.
- [ ] Only `security` results carry `security-severity` (`8.0`, `5.5` and `2.0` by severity), and only the `security` rule carries the `security` tag.
- [ ] Neither the file nor the command's output holds an absolute path.
- [ ] The Action has a `code-scanning` input, `"false"` by default. With it `"true"`, it writes the SARIF and uploads it with `upload-sarif` pinned by SHA, category `auditor/<key>`, and `checkout_path` at the target. The artefact includes `report.sarif`.
- [ ] `audit-pr.yml` grants `security-events: write` and turns code scanning on; fork pull requests are still skipped.
- [ ] Sarif.Multitool: 0 errors and 0 warnings on the new snapshot and on a prefixed file (by hand, in the report).
- [ ] ruff, ruff format, pyright strict and the full pytest run pass; no recording goes stale.
- [ ] After merge, with your go-ahead: a labelled demo pull request shows Auditor's alerts in its checks (in the report or the handoff).

## Test plan
Unit and CLI tests as listed under "Tests", plus the workflow text tests. Then deliberate breaks, one at a time with the break script:
- drop the prefix;
- let `..` through;
- give `security-severity` to every category;
- remove the `if:` gate on the upload step;
- unpin the action;
- drop `security-events: write`.

Each one must fail at least one test. Sarif.Multitool by hand. The live demo after merge, only with your go-ahead.

## Risks and open questions
- **Q1: opt-in or on by default?** (a) `code-scanning: "false"` by default, turned on in this repo's workflow; (b) on by default. **Recommend (a).** An upload needs `security-events: write`, which other users may not grant, and a failed upload would fail their audit. Opt-in keeps the Action working for anyone who copies it.
- **Q2: which ref to upload against?** (a) the default (`refs/pull/N/merge` and its merge commit), the path GitHub's own pull-request alerts use; (b) `refs/pull/N/head` and the head SHA we actually scanned. **Recommend (a).** It's the standard route into the pull request's checks. Line numbers come from the head, which matches the merge commit unless the base changed the same lines. If the demo shows misplaced alerts, (b) is a one-line change.
- **Q3: `security-severity` and the `security` tag?** (a) yes, for the `security` category only; (b) no, so everything shows by `level`. **Recommend (a).** It's small, it's what GitHub's docs recommend for security rules, and it sorts SQL injection above a missing assertion. The values are my mapping, not a CVSS score, and the ADR will say so.
- **Q4: the live demo after merge.** About $0.005–0.01 on the repo's API key, plus a comment and alerts on a test pull request in this public repo. **Recommend yes,** once you've merged. The upload can't be tried any other way short of a hand API call (which needs the `security_events` scope added to my `gh` login).
- **Risk: the Security tab stays mostly empty.** GitHub shows alerts in the pull request whose lines they cite, and the Security tab's main list follows the default branch, which this spec never scans. Filling it would mean a scan on push to `main` or on a schedule, which costs money per run. It's in the backlog if wanted.
- **Risk: a public alert list.** Alerts on a public repo are public, as the comment already is. The SARIF holds model text (cleaned), file paths and a few lines of code around each finding, all from this repo.
- **Risk: upload failures.** If code scanning refuses the upload (not enabled, a permission missing), the upload step fails the job after the comment has posted. That's what we want: it's visible, and nothing is lost.
