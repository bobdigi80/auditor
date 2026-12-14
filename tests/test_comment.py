"""Spec 010: the PR comment, and the escaping that keeps model text from doing anything on GitHub.

Every model-written field is hostile: a scanned repo can talk the model into writing mentions,
links, images, HTML or a code fence that breaks out of its block.
"""

import hashlib
import json
import os
import random
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from auditor.cli import app
from auditor.comment import (
    MARKER,
    MAX_COMMENT_CHARS,
    WORD_JOINER,
    code_block,
    code_span,
    escape_text,
    find_own_comment,
    folder_key,
    marker_for,
    render_comment,
    scanned_paths,
)
from auditor.findings import (
    CheckResult,
    DroppedFinding,
    DropReason,
    Finding,
    ScanResult,
    ScanStatus,
    TokenUsage,
    VerifiedFinding,
)

SNAPSHOT = Path(__file__).parent / "snapshots" / "comment.md"
runner = CliRunner()


def kept(
    file: str,
    line: int,
    *,
    severity: str = "medium",
    title: str = "A title",
    evidence: str = "total = total - 1",
    explanation: str = "Why it matters.",
    fix: str = "How to fix it.",
) -> VerifiedFinding:
    finding = Finding.model_validate(
        {
            "file": file,
            "line": line,
            "category": "bug",
            "severity": severity,
            "title": title,
            "evidence": evidence,
            "explanation": explanation,
            "suggested_fix": fix,
        }
    )
    return VerifiedFinding(finding=finding, file=file, matched_line=line)


def result(
    *findings: VerifiedFinding,
    status: ScanStatus = ScanStatus.COMPLETED,
    detail: str = "",
    dropped: int = 0,
) -> ScanResult:
    return ScanResult(
        check=CheckResult(
            kept=findings,
            dropped=tuple(
                DroppedFinding(index=i, reason=DropReason.EVIDENCE_NOT_FOUND, detail="d")
                for i in range(dropped)
            ),
        ),
        status=status,
        status_detail=detail,
        model="claude-haiku-5-5",
        effort="medium",
        turns=12,
        duration_s=40.0,
        usage=TokenUsage(input_tokens=1_000, output_tokens=2_000, cache_read_tokens=50_000),
        estimated_cost_usd=0.0123,
        tool_calls={},
        tool_errors=0,
        report_rejections=0,
        started_at="2026-12-10T00:00:00+00:00",
        checker_feedback=True,
    )


SAMPLE = result(
    kept("app.py", 12, severity="high", title="Off by one in the loop"),
    kept("app.py", 30, severity="low", title="Unused import", evidence="import os"),
    kept("lib/util.py", 5, title="Swallowed error", evidence="except Exception:\n    pass"),
    dropped=1,
)

# Escaping --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "forbidden"),
    [
        ("ping @team and @octocat", "@team"),
        ("see #123", "#123"),
        ("[click](https://evil.example)", "]("),
        ("![pixel](https://evil.example/p.png)", "!["),
        ("<img src=x onerror=alert(1)>", "<img"),
        ("</details><details open>", "</details>"),
        ("<!-- auditor -->", "<!--"),
        ("go to https://evil.example now", "https://"),
        ("or www.evil.example", "www."),
        ("mail me@evil.example", "me@evil"),
    ],
)
def test_escape_text_defuses_markup(raw: str, forbidden: str) -> None:
    assert forbidden not in escape_text(raw)


def test_escape_text_keeps_the_words_readable() -> None:
    escaped = escape_text("ping @team about #123")
    assert escaped.replace(WORD_JOINER, "").replace("\\", "") == "ping @team about #123"


@pytest.mark.parametrize(
    "line",
    ["# Heading", "## Heading", "- item", "+ item", "* item", "1. item", "> quote", "| a | b |"],
)
def test_no_line_can_start_a_markdown_block(line: str) -> None:
    escaped = escape_text(f"text\n\n{line}")
    for out in escaped.split("\n"):
        assert not re.match(r"\s*(#|[-+*]\s|\d+\.\s|>|\|)", out), out


def test_setext_underlines_and_indented_code_are_flattened() -> None:
    escaped = escape_text("Title\n=====\n\n        indented code")
    assert "\n=" not in escaped
    assert "\n    " not in escaped


def test_html_is_entity_escaped() -> None:
    assert escape_text("a < b && c > d") == "a &lt; b &amp;&amp; c &gt; d"


def test_bidi_and_control_characters_are_removed() -> None:
    assert escape_text("abc‮def⁦\x07") == "abcdef"


def test_one_line_text_has_no_newlines_and_is_capped() -> None:
    escaped = escape_text("a\nb\n" + "x" * 500, one_line=True, limit=200)
    assert "\n" not in escaped
    assert escaped.endswith("…")
    assert len(escaped.replace("\\", "")) <= 201


def test_paragraphs_survive() -> None:
    assert escape_text("First line\nsame paragraph\n\nSecond") == (
        "First line same paragraph\n\nSecond"
    )


def test_code_block_fence_is_longer_than_any_backtick_run() -> None:
    block = code_block("a ``` b\n````\nc", "python")
    fence = block.split("\n")[0].removesuffix("python")
    assert fence == "`" * 5
    assert block.endswith("\n" + fence)


def test_code_block_uses_at_least_three_backticks() -> None:
    assert code_block("x = 1").startswith("```\n")


def test_code_span_survives_backticks_in_a_file_name() -> None:
    assert code_span("we`ird.py:3") == "`` we`ird.py:3 ``"
    assert code_span("app.py:3") == "`app.py:3`"


# The comment -----------------------------------------------------------------------------------


def test_the_comment_puts_changed_files_first_by_severity() -> None:
    text = render_comment(SAMPLE, changed=["app.py"])

    assert text.startswith(
        MARKER + "\n## Auditor: 3 verified findings (2 in files this PR changes)"
    )
    first, rest = text.split("<details>")
    assert first.index("Off by one") < first.index("Unused import")  # high before low
    assert "Swallowed error" in rest
    assert "1 finding elsewhere in the scanned folder" in text


def test_without_changed_files_every_finding_is_listed_plainly() -> None:
    text = render_comment(SAMPLE)

    assert text.startswith(MARKER + "\n## Auditor: 3 verified findings\n")
    assert "<details>" not in text


def test_the_header_reports_the_run() -> None:
    text = render_comment(SAMPLE)

    assert "claude-haiku-5-5" in text and "checker feedback" in text
    assert "12 turns" in text
    assert "51,000 tokens in, 2,000 out" in text
    assert "est. cost $0.0123" in text
    assert "The checker dropped 1 finding" in text


def test_matches_the_snapshot() -> None:
    text = render_comment(
        SAMPLE, changed=["app.py"], run_url="https://github.com/o/r/actions/runs/1"
    )
    if os.environ.get("UPDATE_SNAPSHOTS"):
        SNAPSHOT.write_text(text, encoding="utf-8", newline="\n")
        pytest.skip("snapshot updated")
    assert text == SNAPSHOT.read_text(encoding="utf-8")


HOSTILE = result(
    kept(
        "app.py",
        1,
        title="@team [click](https://evil.example) <img src=x> # heading",
        evidence="s = '```'\n</details>",
        explanation="![p](https://evil.example/p.png) see #123\n\n"
        "| a | b |\n|---|---|\n<!-- auditor -->",
        fix="email me@evil.example or visit www.evil.example\n=====",
    )
)


def test_a_hostile_finding_renders_inert() -> None:
    text = render_comment(HOSTILE, changed=["app.py"])
    model_text = text.split("\n---\n")[0].removeprefix(MARKER + "\n")  # between ours

    for forbidden in ("@team", "](", "![", "<img", "#123", "https://", "www.", "<!--"):
        assert forbidden not in model_text, forbidden
    assert model_text.count("<details>") == 0  # nothing outside changed files, and none injected
    assert "````" in model_text  # the evidence fence outgrew the ``` inside it


def test_a_run_url_must_be_on_github() -> None:
    text = render_comment(SAMPLE, run_url="https://evil.example/x")
    assert "evil.example" not in text


def test_the_comment_stays_under_the_cap() -> None:
    many = result(
        *(
            kept(f"f{i}.py", i + 1, explanation="x" * 2_000, fix="y" * 2_000, title="t" * 120)
            for i in range(500)
        )
    )
    text = render_comment(many, changed=[f"f{i}.py" for i in range(250)])

    assert len(text) < MAX_COMMENT_CHARS
    assert re.search(r"\d+ more findings? not shown", text)


@pytest.mark.parametrize(
    ("status", "words"),
    [
        (ScanStatus.TURN_CAP, "stopped at its turn limit"),
        (ScanStatus.BUDGET_CAP, "stopped at its budget limit"),
        (ScanStatus.ERROR, "ended with an error"),
        (ScanStatus.NO_REPORT, "ended without a report"),
        (ScanStatus.REFUSED, "was refused"),
    ],
)
def test_an_unfinished_scan_says_so(status: ScanStatus, words: str) -> None:
    text = render_comment(result(status=status, detail="<b>@team</b>"))

    assert words in text
    assert "<b>" not in text and "@team" not in text


def test_no_findings_says_so() -> None:
    assert "No verified findings." in render_comment(result())


# Changed files and the scanned folder ------------------------------------------------------------


def test_scanned_paths_without_a_prefix() -> None:
    assert scanned_paths(["a.py", "src/b.py"], "") == frozenset({"a.py", "src/b.py"})
    assert scanned_paths(["a.py"], ".") == frozenset({"a.py"})


def test_scanned_paths_with_a_prefix_drops_paths_outside_it() -> None:
    changed = ["examples/pr-demo/app.py", "examples/pr-demo-other/x.py", "README.md"]
    assert scanned_paths(changed, "examples/pr-demo/") == frozenset({"app.py"})
    assert scanned_paths(changed, "./examples/pr-demo") == frozenset({"app.py"})


# The CLI ---------------------------------------------------------------------------------------


def test_the_command_writes_the_comment(tmp_path: Path) -> None:
    result_json = tmp_path / "result.json"
    result_json.write_text(SAMPLE.model_dump_json(), encoding="utf-8")
    changed = tmp_path / "changed.txt"
    changed.write_text("demo/app.py\nREADME.md\n", encoding="utf-8")
    out = tmp_path / "comment.md"

    outcome = runner.invoke(
        app,
        [
            "comment",
            str(result_json),
            "--changed",
            str(changed),
            "--path-prefix",
            "demo",
            "--run-url",
            "https://github.com/o/r/actions/runs/1",
            "--out",
            str(out),
        ],
    )

    assert outcome.exit_code == 0, outcome.output
    assert out.read_text(encoding="utf-8") == render_comment(
        SAMPLE, changed=["app.py"], run_url="https://github.com/o/r/actions/runs/1", folder="demo"
    )


def test_the_command_fails_cleanly_on_a_bad_result(tmp_path: Path) -> None:
    bad = tmp_path / "result.json"
    bad.write_text("{}", encoding="utf-8")

    outcome = runner.invoke(app, ["comment", str(bad)])

    assert outcome.exit_code == 1
    assert "isn't a scan result" in outcome.stderr


# The marker and the lookup (spec 019) ----------------------------------------------------------


def test_every_comment_starts_with_the_marker() -> None:
    for text in (
        render_comment(SAMPLE, changed=["app.py"]),
        render_comment(result()),
        render_comment(result(status=ScanStatus.ERROR, detail="x")),
    ):
        assert text.startswith(MARKER + "\n## Auditor")
        assert text.count(MARKER) == 1


MARKED = result(
    kept(
        "app.py",
        1,
        title=f"{MARKER} title",
        evidence=f"{MARKER}\nx = 1",
        explanation=f"{MARKER}\n\n{MARKER}",
        fix=MARKER,
    )
)


_FENCED = re.compile(r"^(`{3,})[^\n]*\n.*?^\1[ \t]*$", re.MULTILINE | re.DOTALL)


def test_model_text_cant_forge_the_marker() -> None:
    """Escaped everywhere except the quoted code, which is shown as it is but inside a fence,
    where GitHub renders it as text. The lookup only reads the start of the body anyway."""
    for changed in (["app.py"], None):
        text = render_comment(MARKED, changed=changed)
        outside_code = _FENCED.sub("", text)
        assert text.startswith(MARKER + "\n")
        assert outside_code.count(MARKER) == 1
        assert "<!--" not in outside_code.split("\n", 1)[1]
        assert find_own_comment([_comment(1, BOT, text)], BOT) == 1


BOT = "github-actions[bot]"


def _comment(
    id: int, login: str, body: str, created: str = "2026-12-14T10:00:00Z"
) -> dict[str, object]:
    return {"id": id, "user": {"login": login}, "body": body, "created_at": created}


def test_finds_the_newest_marked_comment_by_the_author() -> None:
    comments = [
        _comment(5, BOT, MARKER + "\nold", "2026-12-14T09:00:00Z"),
        _comment(9, BOT, MARKER + "\nnew", "2026-12-14T11:00:00Z"),
        _comment(7, BOT, MARKER + "\nmiddle", "2026-12-14T10:00:00Z"),
    ]
    assert find_own_comment(comments, BOT) == 9


def test_a_tie_on_time_goes_to_the_larger_id() -> None:
    comments = [_comment(3, BOT, MARKER), _comment(4, BOT, MARKER)]
    assert find_own_comment(list(reversed(comments)), BOT) == 4


def test_another_bot_comment_without_the_marker_is_left_alone() -> None:
    """The bug spec 019 fixes: --edit-last edited any comment by the bot."""
    comments = [_comment(1, BOT, MARKER + "\nours"), _comment(2, BOT, "Coverage: 91%")]
    assert find_own_comment(comments, BOT) == 1
    assert find_own_comment([_comment(2, BOT, "Coverage: 91%")], BOT) is None


def test_someone_elses_marked_comment_is_left_alone() -> None:
    assert find_own_comment([_comment(1, "mallory", MARKER + "\nmine now")], BOT) is None


def test_the_marker_must_start_the_body() -> None:
    assert find_own_comment([_comment(1, BOT, "quoting " + MARKER)], BOT) is None


def test_nothing_to_find() -> None:
    assert find_own_comment([], BOT) is None


@pytest.mark.parametrize(
    "bad",
    [
        {"user": {"login": BOT}, "body": MARKER},
        {"id": "12", "user": {"login": BOT}, "body": MARKER},
        {"id": True, "user": {"login": BOT}, "body": MARKER},
        {"id": 1, "body": MARKER},
        {"id": 1, "user": "github-actions[bot]", "body": MARKER},
        {"id": 1, "user": {"login": BOT}, "body": None},
        {"id": 1, "user": {"login": BOT}},
        "not an object",
    ],
)
def test_malformed_comments_are_skipped(bad: object) -> None:
    good = _comment(2, BOT, MARKER, "2026-12-14T08:00:00Z")
    assert find_own_comment([bad, good], BOT) == 2


def _pages(*pages: list[dict[str, object]], indent: int | None = None) -> str:
    """What `gh api --paginate` prints: one JSON array per page, back to back."""
    return "".join(json.dumps(page, indent=indent) + ("\n" if indent else "") for page in pages)


@pytest.mark.parametrize("indent", [None, 2], ids=["compact", "pretty"])
def test_find_comment_reads_several_pages(tmp_path: Path, indent: int | None) -> None:
    raw = tmp_path / "comments.json"
    raw.write_text(
        _pages(
            [_comment(1, BOT, MARKER, "2026-12-14T08:00:00Z"), _comment(2, "ian", "hi")],
            [_comment(30, BOT, MARKER, "2026-12-14T09:00:00Z")],
            indent=indent,
        ),
        encoding="utf-8",
    )

    outcome = runner.invoke(app, ["find-comment", str(raw), "--author", BOT])

    assert outcome.exit_code == 0, outcome.output
    assert outcome.stdout == "30\n"


@pytest.mark.parametrize("text", ["", "[]", "[]\n[]\n"], ids=["empty", "one page", "two pages"])
def test_find_comment_prints_nothing_when_there_is_none(tmp_path: Path, text: str) -> None:
    raw = tmp_path / "comments.json"
    raw.write_text(text, encoding="utf-8")

    outcome = runner.invoke(app, ["find-comment", str(raw), "--author", BOT])

    assert (outcome.exit_code, outcome.stdout) == (0, "")


@pytest.mark.parametrize(
    "text",
    ["not json", '{"id": 1}', "[1, 2]", '[{"id": 1}] trailing', "[[]]"],
)
def test_find_comment_refuses_what_isnt_pages_of_comments(tmp_path: Path, text: str) -> None:
    raw = tmp_path / "comments.json"
    raw.write_text(text, encoding="utf-8")

    outcome = runner.invoke(app, ["find-comment", str(raw), "--author", BOT])

    assert outcome.exit_code == 2
    assert outcome.stdout == ""
    assert "isn't the comment list" in outcome.stderr


def test_find_comment_needs_an_author(tmp_path: Path) -> None:
    raw = tmp_path / "comments.json"
    raw.write_text("[]", encoding="utf-8")
    assert runner.invoke(app, ["find-comment", str(raw)]).exit_code != 0


def test_the_command_writes_the_request_body(tmp_path: Path) -> None:
    result_json = tmp_path / "result.json"
    result_json.write_text(HOSTILE.model_dump_json(), encoding="utf-8")
    out, body = tmp_path / "comment.md", tmp_path / "comment.json"

    outcome = runner.invoke(
        app, ["comment", str(result_json), "--out", str(out), "--json-out", str(body)]
    )

    assert outcome.exit_code == 0, outcome.output
    request = json.loads(body.read_bytes().decode("utf-8"))
    assert request == {"body": out.read_bytes().decode("utf-8")}
    assert WORD_JOINER in body.read_bytes().decode("utf-8")  # written as itself, not escaped


# One comment per scanned folder (spec 020) -----------------------------------------------------

API, WEB = "services/api", "services/web"


def _hash(path: str) -> str:
    return hashlib.sha256(path.encode("utf-8")).hexdigest()[:8]


@pytest.mark.parametrize("prefix", ["", ".", "./", "  ", " . ", "./."])
def test_the_whole_repo_has_no_key(prefix: str) -> None:
    assert folder_key(prefix) == ""
    assert marker_for(prefix) == MARKER


def test_spellings_of_one_folder_share_a_key() -> None:
    keys = {folder_key(p) for p in (API, "./services/api/", "services\\api", f" {API} ")}
    assert keys == {folder_key(API)}


def test_a_key_is_a_readable_slug_and_a_hash() -> None:
    assert folder_key("examples/pr-demo") == f"examples-pr-demo-{_hash('examples/pr-demo')}"


def test_folders_whose_slugs_collide_get_different_keys() -> None:
    folders = (API, "services-api", "services_api", "services api", "services--api")
    assert len({folder_key(f) for f in folders}) == len(folders)


def test_a_folder_with_no_letters_or_digits_is_its_hash_alone() -> None:
    assert folder_key("_") == _hash("_")
    assert folder_key("/") == _hash("/")


def test_a_long_folder_name_is_cut() -> None:
    key = folder_key("a" * 300)
    assert key == "a" * 40 + "-" + _hash("a" * 300)
    # Cut at 40, the slug would end in "-": that's dropped, so the key never holds "--".
    cut = "a" * 39 + "/" + "b" * 10
    assert folder_key(cut) == "a" * 39 + "-" + _hash(cut)


_KEY = re.compile(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")
_ARTEFACT_FORBIDDEN = set('"' + ":<>|*?/" + chr(92) + "\r\n")


def _hostile_paths() -> list[str]:
    pieces = ["-", "--", "-->", "--!>", "<!--", "<!-", ">", "->", "<", "\n", "\r", " ", "\t"]
    pieces += [chr(92), "/", "_", ".", "..", "é", "名", "`", '"', ":", "|", "*", "?", "%"]
    pieces += ["a", "Z", "9", "api", chr(0x202E), chr(0), chr(0xFEFF), "x" * 50]
    rng = random.Random(20)
    return [
        "".join(rng.choice(pieces) for _ in range(rng.randint(1, 30))) for _ in range(500)
    ] + pieces


def test_every_key_is_safe_in_a_comment_a_file_name_and_an_artefact_name() -> None:
    seen = 0
    for path in _hostile_paths():
        key = folder_key(path)
        if not key:
            continue
        seen += 1
        assert _KEY.fullmatch(key), repr(path)
        assert len(key) <= 49
        assert not _ARTEFACT_FORBIDDEN & set(key)
        marker = marker_for(path)
        assert marker == f"<!-- auditor:pr-comment folder={key} -->"
        inner = marker.removeprefix("<!--").removesuffix("-->")
        assert "--" not in inner and not inner.startswith((">", "->")), repr(path)
    assert seen > 400


def test_no_folders_marker_is_a_prefix_of_anothers() -> None:
    folders = ["", "a", "ab", "a/b", API, f"{API}/v2", "services-api"]
    markers = [marker_for(f) for f in folders]
    assert len(set(markers)) == len(markers)
    for one in markers:
        for other in markers:
            assert one == other or not other.startswith(one)


def test_a_folder_comment_starts_with_its_marker_and_names_the_folder() -> None:
    text = render_comment(SAMPLE, changed=["app.py"], folder="./services/api/")
    first, heading = text.split("\n")[:2]
    assert first == marker_for(API)
    assert heading.startswith("## Auditor: ")
    assert f" in {code_span(API)}" in heading
    assert text.count("auditor:pr-comment") == 1


def test_a_folder_name_in_the_heading_is_code() -> None:
    hostile = "a`b <!-- x --> @here"
    heading = render_comment(SAMPLE, folder=hostile).split("\n")[1]
    assert heading.endswith(f" in {code_span(hostile)}")


@pytest.mark.parametrize("folder", [".", "", "./"])
def test_a_whole_repo_comment_is_unchanged(folder: str) -> None:
    for changed in (["app.py"], None):
        assert render_comment(SAMPLE, changed=changed, folder=folder) == render_comment(
            SAMPLE, changed=changed
        )
    assert " in `" not in render_comment(SAMPLE, folder=folder).split("\n")[1]


def test_model_text_cant_forge_a_folder_marker() -> None:
    forged = marker_for(API)
    marked = result(
        kept(
            "app.py",
            1,
            title=f"{forged} t",
            evidence=f"{forged}\nx = 1",
            explanation=f"{forged}\n\n{forged}",
            fix=forged,
        )
    )
    for folder, expected in ((API, 1), (".", None), (WEB, None)):
        text = render_comment(marked, folder=folder)
        outside_code = _FENCED.sub("", text)
        assert outside_code.count(forged) == (1 if folder == API else 0)
        assert find_own_comment([_comment(1, BOT, text)], BOT, folder=API) == expected


def test_each_folder_finds_its_own_comment() -> None:
    comments = [
        _comment(1, BOT, MARKER + "\nrepo"),
        _comment(2, BOT, marker_for(API) + "\napi"),
        _comment(3, BOT, marker_for(WEB) + "\nweb"),
        _comment(4, "mallory", marker_for(API) + "\nmine now", "2026-12-14T23:00:00Z"),
    ]
    assert find_own_comment(comments, BOT) == 1
    assert find_own_comment(comments, BOT, folder=API) == 2
    assert find_own_comment(comments, BOT, folder="./services/web/") == 3
    assert find_own_comment(comments, BOT, folder="services/other") is None
    assert find_own_comment(comments[1:], BOT) is None


def test_the_marker_must_be_the_whole_first_line() -> None:
    assert find_own_comment([_comment(1, BOT, MARKER + " folder=x\nbody")], BOT) is None
    assert find_own_comment([_comment(1, BOT, MARKER + "extra\nbody")], BOT) is None
    assert find_own_comment([_comment(1, BOT, " " + MARKER + "\nbody")], BOT) is None
    assert find_own_comment([_comment(1, BOT, MARKER)], BOT) == 1
    assert find_own_comment([_comment(1, BOT, MARKER + "\r\nbody")], BOT) == 1


def test_the_folder_key_command(tmp_path: Path) -> None:
    for argument, printed in ((API, folder_key(API)), (".", "repo"), ("", "repo")):
        outcome = runner.invoke(app, ["folder-key", argument])
        assert (outcome.exit_code, outcome.stdout) == (0, printed + "\n"), outcome.output


def test_find_comment_is_told_the_folder(tmp_path: Path) -> None:
    raw = tmp_path / "comments.json"
    raw.write_text(
        _pages([_comment(1, BOT, MARKER + "\nrepo"), _comment(2, BOT, marker_for(API) + "\napi")]),
        encoding="utf-8",
    )
    found = {
        prefix: runner.invoke(
            app, ["find-comment", str(raw), "--author", BOT, "--path-prefix", prefix]
        ).stdout
        for prefix in ("", ".", API, WEB)
    }
    assert found == {"": "1\n", ".": "1\n", API: "2\n", WEB: ""}
    assert runner.invoke(app, ["find-comment", str(raw), "--author", BOT]).stdout == "1\n"


def test_the_command_marks_the_comment_for_its_folder(tmp_path: Path) -> None:
    result_json = tmp_path / "result.json"
    result_json.write_text(SAMPLE.model_dump_json(), encoding="utf-8")
    out, body = tmp_path / "comment.md", tmp_path / "comment.json"

    outcome = runner.invoke(
        app,
        [
            "comment",
            str(result_json),
            "--path-prefix",
            API,
            "--out",
            str(out),
            "--json-out",
            str(body),
        ],
    )

    assert outcome.exit_code == 0, outcome.output
    text = out.read_text(encoding="utf-8")
    assert text.split("\n", 1)[0] == marker_for(API)
    assert json.loads(body.read_text(encoding="utf-8"))["body"] == text
