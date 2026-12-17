"""Spec 010: text checks that keep the GitHub workflows and the composite action safe.

No YAML parser (none is a dependency), so these read the files as text, which is also how a
reviewer reads them.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
WORKFLOWS = sorted((REPO / ".github" / "workflows").glob("*.yml"))
ACTION = REPO / "action.yml"
AUDIT_PR = REPO / ".github" / "workflows" / "audit-pr.yml"
ALL = [*WORKFLOWS, ACTION]

USES = re.compile(r"^\s*-?\s*uses:\s*(\S+)", re.MULTILINE)
PINNED = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _run_blocks(text: str) -> list[str]:
    """The body of every `run:` key, inline or block (`run: |`)."""
    lines = text.splitlines()
    blocks: list[str] = []
    for i, line in enumerate(lines):
        match = re.match(r"^(\s*)(?:-\s+)?run:\s*(.*)$", line)
        if not match:
            continue
        indent, rest = len(match.group(1)), match.group(2)
        if rest and rest not in ("|", ">", "|-", ">-"):
            blocks.append(rest)
            continue
        body: list[str] = []
        for following in lines[i + 1 :]:
            if following.strip() and len(following) - len(following.lstrip()) <= indent:
                break
            body.append(following)
        blocks.append("\n".join(body))
    return blocks


def _steps(text: str) -> list[str]:
    """Each step of the file's (first) `steps:` list, as text."""
    return re.split(r"\n(?=\s*- (?:name|uses):)", text.split("steps:", 1)[1])[1:]


def test_the_files_exist() -> None:
    assert AUDIT_PR in WORKFLOWS
    assert ACTION.is_file()


@pytest.mark.parametrize("path", ALL, ids=lambda p: p.name)
def test_every_action_is_pinned_to_a_commit(path: Path) -> None:
    for used in USES.findall(_text(path)):
        assert used.startswith("./") or PINNED.match(used), f"{path.name}: {used} isn't pinned"


@pytest.mark.parametrize("path", ALL, ids=lambda p: p.name)
def test_nothing_runs_with_secrets_on_untrusted_code(path: Path) -> None:
    assert "pull_request_target" not in _text(path)
    assert "workflow_run" not in _text(path)


@pytest.mark.parametrize("path", ALL, ids=lambda p: p.name)
def test_no_expression_is_spliced_into_a_shell_script(path: Path) -> None:
    """Values reach scripts through `env:` only, so a PR title or branch name can't inject."""
    for block in _run_blocks(_text(path)):
        assert "${{" not in block, f"{path.name}: {block.strip()[:80]}"


def test_the_audit_runs_only_when_the_label_is_added() -> None:
    text = _text(AUDIT_PR)
    assert re.search(r"pull_request:\s*\n\s*types:\s*\[labeled\]", text)
    assert "github.event.label.name == 'audit'" in text
    assert "push:" not in text and "schedule:" not in text


def test_forks_never_reach_the_audit_job() -> None:
    assert "github.event.pull_request.head.repo.full_name == github.repository" in _text(AUDIT_PR)


def test_permissions_are_minimal() -> None:
    text = _text(AUDIT_PR)
    block = re.search(r"^permissions:\n((?:  .+\n)+)", text, re.MULTILINE)
    assert block is not None
    granted = sorted(line.strip() for line in block.group(1).splitlines())
    # security-events: write lets the job upload to code scanning (spec 027).
    assert granted == ["contents: read", "pull-requests: write", "security-events: write"]
    assert "write-all" not in text


def test_the_tool_and_the_target_are_checked_out_apart() -> None:
    text = _text(AUDIT_PR)
    checkouts = [s for s in _steps(text) if "actions/checkout@" in s]
    assert len(checkouts) == 2
    tool, target = checkouts
    assert "path: tool" in tool and "github.event.repository.default_branch" in tool
    assert "path: target" in target and "github.event.pull_request.head.sha" in target
    for step in checkouts:
        assert "persist-credentials: false" in step
    assert re.search(r"uses: \./tool\s*$", text, re.MULTILINE)


def test_the_api_key_is_only_in_the_scan_steps_environment() -> None:
    steps = _steps(_text(ACTION))
    with_key = [s for s in steps if "ANTHROPIC_API_KEY" in s]
    assert len(with_key) == 1
    (scan,) = with_key
    assert "name: Scan" in scan
    assert "auditor scan" in scan and "--allow-api-key" in scan
    assert re.search(r"env:\n\s+ANTHROPIC_API_KEY: \$\{\{ inputs\.anthropic-api-key \}\}", scan)


def test_the_github_token_is_only_where_gh_needs_it() -> None:
    for step in _steps(_text(ACTION)):
        if "inputs.github-token" in step:
            assert "gh pr " in step, step.splitlines()[0]


def _post_step() -> str:
    (step,) = [s for s in _steps(_text(ACTION)) if "name: Post or update the comment" in s]
    return step


def test_only_auditors_own_comment_is_updated() -> None:
    """Spec 019: --edit-last edited the bot's last comment, whichever workflow wrote it."""
    text = _text(ACTION)
    step = _post_step()
    assert "--edit-last" not in text
    assert "auditor find-comment" in step and '--author "$AUTHOR"' in step
    assert "--method PATCH" in step and '--input "$OUT/comment.json"' in step
    assert 'gh pr comment "$PR"' in step and '--body-file "$OUT/comment.md"' in step
    assert "AUTHOR: ${{ inputs.comment-author }}" in step
    assert '--json-out "$OUT/comment.json"' in text


KEYED_OUT = "${{ runner.temp }}/auditor/${{ steps.key.outputs.key }}"


def test_each_scan_has_its_own_scratch_folder() -> None:
    """Spec 020: two scans in one job shared $OUT, so the second could post the first's result."""
    steps = _steps(_text(ACTION))
    names = [s.strip().splitlines()[0] for s in steps if s.strip()]
    (key,) = [s for s in steps if "name: Name this scan" in s]
    assert "id: key" in key
    assert "PATH_PREFIX: ${{ inputs.path }}" in key
    assert 'auditor folder-key "$PATH_PREFIX"' in key and '"$GITHUB_OUTPUT"' in key
    assert names.index("- name: Name this scan") < names.index("- name: Scan")
    outs = re.findall(r"^\s+OUT: (.+?)\s*$", _text(ACTION), re.MULTILINE)
    assert len(outs) >= 4
    assert set(outs) == {KEYED_OUT}


def test_each_scan_uploads_its_own_artefact() -> None:
    """Spec 020: upload-artifact refuses a second artefact with the same name in one run."""
    (upload,) = [s for s in _steps(_text(ACTION)) if "actions/upload-artifact@" in s]
    name = re.search(r"^\s+name: (.+?)\s*$", upload, re.MULTILINE)
    assert name is not None
    assert name.group(1) == (
        "${{ steps.key.outputs.key == 'repo' && 'auditor-report' || "
        "format('auditor-report-{0}', steps.key.outputs.key) }}"
    )
    paths = re.findall(r"^\s+(\$\{\{ runner\.temp \}\}.+?)\s*$", upload, re.MULTILINE)
    assert paths and all(p.startswith(KEYED_OUT + "/") for p in paths)


def test_the_artefact_carries_all_four_reports() -> None:
    """Spec 023: report.html joins report.md and result.json; spec 027: report.sarif too."""
    (upload,) = [s for s in _steps(_text(ACTION)) if "actions/upload-artifact@" in s]
    paths = re.findall(r"^\s+(\$\{\{ runner\.temp \}\}.+?)\s*$", upload, re.MULTILINE)
    assert sorted(p.rsplit("/", 1)[1] for p in paths) == [
        "report.html",
        "report.md",
        "report.sarif",
        "result.json",
    ]
    assert all(p.startswith(KEYED_OUT + "/*/") for p in paths)


def test_the_action_scan_leaves_links_out_of_the_page() -> None:
    """Spec 023, Q2: links into the runner's checkout are no use to anyone downloading it."""
    (block,) = [b for b in _run_blocks(_text(ACTION)) if "auditor scan" in b]
    assert re.search(r"auditor scan .*--no-links", " ".join(block.replace("\\\n", " ").split()))


def test_find_comment_is_told_the_folder() -> None:
    step = _post_step()
    assert "PATH_PREFIX: ${{ inputs.path }}" in step
    assert '--path-prefix "$PATH_PREFIX"' in step


def test_the_comment_author_defaults_to_the_actions_bot() -> None:
    text = _text(ACTION)
    assert re.search(r"  comment-author:\n(?:    .+\n)*?    default: github-actions\[bot\]\n", text)


def test_the_marker_lives_in_python_only() -> None:
    from auditor.comment import MARKER

    assert MARKER not in _text(ACTION)
    assert "<!--" not in _text(ACTION)


# Code scanning (spec 027) -----------------------------------------------------------------------

UPLOAD_SARIF = "github/codeql-action/upload-sarif@536ab0cf61cdc964bbc218ac93b5274e7c297b2c"
GATE = "if: inputs.code-scanning == 'true'"


def _named(name: str) -> str:
    (step,) = [s for s in _steps(_text(ACTION)) if f"name: {name}" in s]
    return step


def test_code_scanning_is_off_by_default() -> None:
    text = _text(ACTION)
    assert re.search(r'  code-scanning:\n(?:    .+\n)*?    default: "false"\n', text)


def test_the_sarif_for_code_scanning_is_written_from_the_repo_root() -> None:
    step = _named("Write the SARIF for code scanning")
    assert GATE in step
    assert "PATH_PREFIX: ${{ inputs.path }}" in step
    assert "RESULT: ${{ steps.scan.outputs.result }}" in step
    assert "SCAN_PATH: ${{ github.workspace }}/${{ inputs.target-dir }}/${{ inputs.path }}" in step
    flat = " ".join(step.replace("\\\n", " ").split())
    assert 'auditor sarif "$RESULT" --path-prefix "$PATH_PREFIX" --root "$SCAN_PATH"' in flat
    assert '--out "$OUT/code-scanning.sarif"' in flat


def test_the_upload_is_gated_pinned_and_keyed_by_folder() -> None:
    steps = [s for s in _steps(_text(ACTION)) if "codeql-action/upload-sarif@" in s]
    assert len(steps) == 1
    (upload,) = steps
    assert f"uses: {UPLOAD_SARIF}" in upload
    assert GATE in upload
    assert f"sarif_file: {KEYED_OUT}/code-scanning.sarif" in upload
    assert "category: auditor/${{ steps.key.outputs.key }}" in upload
    assert "checkout_path: ${{ github.workspace }}/${{ inputs.target-dir }}" in upload
    # Q2: the default merge ref and commit; and the job's own token, not the github-token input.
    for key in ("ref:", "sha:", "token:"):
        assert key not in upload, key


def test_the_upload_comes_after_the_comment_and_before_the_failure_check() -> None:
    steps = _steps(_text(ACTION))
    names = [s.strip().splitlines()[0] for s in steps if s.strip()]
    order = [
        "- name: Write the comment",
        "- name: Write the SARIF for code scanning",
        "- name: Upload to code scanning",
        "- name: Fail if the scan errored",
    ]
    assert [names.index(name) for name in order] == sorted(names.index(name) for name in order)


def test_this_repo_turns_code_scanning_on() -> None:
    text = _text(AUDIT_PR)
    assert re.search(r'^\s+code-scanning: "true"\s*$', text, re.MULTILINE)


def test_the_job_has_a_time_limit() -> None:
    assert re.search(r"timeout-minutes:\s*\d+", _text(AUDIT_PR))
