import pytest

from auditor.checker import MIN_EVIDENCE_CHARS, check, parse_findings, verify
from auditor.findings import DropReason, Finding
from auditor.tools import RepoRoot

from .conftest import finding_data

SPECIAL_LINES = {
    20: "    password = load_secret('db')  # TODO rotate",
    30: "def handler(request):",
    31: "    try:",
    32: "        process(request)",
    33: "    except:",
    34: "        pass",
    45: "    retry_count = retry_count + 1",
    50: "    retry_count = retry_count + 1",
}


@pytest.fixture
def sample(repo: RepoRoot) -> RepoRoot:
    """The fake repo from conftest, plus src/app.py: 60 distinct lines with a few known ones."""
    lines = [SPECIAL_LINES.get(n, f"value_{n:02} = compute({n})") for n in range(1, 61)]
    (repo.path / "src" / "app.py").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return repo


def _finding(**overrides: object) -> Finding:
    return Finding.model_validate(finding_data(**overrides))


@pytest.mark.parametrize(
    ("overrides", "matched_line"),
    [
        pytest.param({"evidence": SPECIAL_LINES[20]}, 20, id="exact whole line"),
        pytest.param({"evidence": "load_secret('db')"}, 20, id="fragment of a line"),
        pytest.param({"evidence": "password  =   load_secret('db')"}, 20, id="different spacing"),
        pytest.param({"evidence": "\n\n  password = load_secret('db')\n\n"}, 20, id="blank lines"),
        pytest.param({"line": 33, "evidence": "except:\n    pass"}, 33, id="multi-line"),
        pytest.param(
            {"line": 31, "evidence": "try:\n process(request)"}, 31, id="multi-line indent"
        ),
        pytest.param({"line": 23}, 20, id="3 lines above"),
        pytest.param({"line": 17}, 20, id="3 lines below"),
    ],
)
def test_keeps_quotes_found_near_the_cited_line(
    sample: RepoRoot, overrides: dict[str, object], matched_line: int
) -> None:
    result = verify(sample, [_finding(**overrides)])
    assert result.dropped == ()
    (kept,) = result.kept
    assert kept.matched_line == matched_line
    assert kept.file == "src/app.py"


def test_normalises_the_file_path(sample: RepoRoot) -> None:
    (kept,) = verify(sample, [_finding(file=".\\src\\app.py")]).kept
    assert kept.file == "src/app.py"
    assert kept.finding.file == ".\\src\\app.py"


@pytest.mark.parametrize(
    ("overrides", "reason", "detail"),
    [
        ({"file": "src/missing.py"}, DropReason.FILE_REJECTED, "does not exist"),
        ({"file": "../outside.txt"}, DropReason.FILE_REJECTED, "outside the repository"),
        ({"file": ".git/config"}, DropReason.FILE_REJECTED, "ignored directory"),
        ({"file": "image.png"}, DropReason.FILE_REJECTED, "binary"),
        ({"line": 61}, DropReason.LINE_OUT_OF_RANGE, "60 lines"),
        ({"line": 24}, DropReason.EVIDENCE_NOT_FOUND, "appears at line 20"),
        ({"line": 16}, DropReason.EVIDENCE_NOT_FOUND, "within 3 lines of line 16"),
        (
            {"evidence": "password = load_secret('cache')"},
            DropReason.EVIDENCE_NOT_FOUND,
            "isn't within",
        ),
        ({"evidence": "PASSWORD = load_secret('db')"}, DropReason.EVIDENCE_NOT_FOUND, "isn't"),
        ({"line": 34, "evidence": "pass"}, DropReason.EVIDENCE_TOO_SHORT, "too short"),
        ({"evidence": "  }  \n\n"}, DropReason.EVIDENCE_TOO_SHORT, "too short"),
        pytest.param(
            {"line": 31, "evidence": "try:\nprocess(\nexcept:"},
            DropReason.EVIDENCE_NOT_FOUND,
            "isn't within",
            id="multi-line with a fragment in the middle",
        ),
        pytest.param(
            {"line": 30, "evidence": "def handler\ntry:"},
            DropReason.EVIDENCE_NOT_FOUND,
            "isn't within",
            id="multi-line whose first line isn't the end of a code line",
        ),
        (
            {"line": 30, "evidence": "def handler(request):\nprocess(request)"},
            DropReason.EVIDENCE_NOT_FOUND,
            "isn't within",
        ),
    ],
)
def test_drops_with_a_reason(
    sample: RepoRoot, overrides: dict[str, object], reason: DropReason, detail: str
) -> None:
    result = verify(sample, [_finding(**overrides)])
    assert result.kept == ()
    (dropped,) = result.dropped
    assert dropped.reason is reason
    assert detail in dropped.detail
    assert dropped.finding is not None
    assert str(sample.path) not in dropped.detail
    assert sample.path.as_posix() not in dropped.detail


def test_minimum_evidence_length_counts_non_space_characters(sample: RepoRoot) -> None:
    (sample.path / "short.py").write_text("try:\n    go()\nexcept:\n    pass\n")
    exactly = _finding(file="short.py", line=3, evidence="except")
    assert len("except") == MIN_EVIDENCE_CHARS
    assert len(verify(sample, [exactly]).kept) == 1


def test_drops_duplicates_but_not_other_categories_on_the_same_line(sample: RepoRoot) -> None:
    first = _finding()
    same = _finding(line=21, title="Said again")
    other_category = _finding(category="bug")
    result = verify(sample, [first, same, other_category])
    assert [k.finding for k in result.kept] == [first, other_category]
    (dropped,) = result.dropped
    assert (dropped.index, dropped.reason) == (1, DropReason.DUPLICATE)


@pytest.mark.parametrize(("cited", "expected"), [(47, 45), (48, 50)])
def test_the_nearest_repeated_quote_wins(sample: RepoRoot, cited: int, expected: int) -> None:
    finding = _finding(line=cited, evidence="retry_count = retry_count + 1")
    (kept,) = verify(sample, [finding]).kept
    assert kept.matched_line == expected


def test_crlf_files_verify(sample: RepoRoot) -> None:
    (sample.path / "crlf.cs").write_bytes(b"class A {\r\n    void Run() { Go(); }\r\n}\r\n")
    finding = _finding(file="crlf.cs", line=2, evidence="void Run() { Go(); }")
    assert verify(sample, [finding]).kept[0].matched_line == 2


def test_invalid_utf8_does_not_shift_lines(sample: RepoRoot) -> None:
    (sample.path / "mixed.txt").write_bytes(b"first line here\n\xff\xfe broken\nthird line here\n")
    finding = _finding(file="mixed.txt", line=3, evidence="third line here")
    assert verify(sample, [finding]).kept[0].matched_line == 3


def test_parse_drops_invalid_items_and_keeps_the_rest() -> None:
    raw: list[object] = [finding_data(), "text", None, 42, finding_data(line="12")]
    valid, dropped = parse_findings(raw)
    assert [index for index, _ in valid] == [0]
    assert [d.index for d in dropped] == [1, 2, 3, 4]
    assert all(d.reason is DropReason.INVALID and d.finding is None for d in dropped)
    assert "line" in dropped[-1].detail


def test_check_keeps_input_order_across_parse_and_verify(sample: RepoRoot) -> None:
    raw: list[object] = [
        finding_data(),
        "garbage",
        finding_data(category="Bug"),
        finding_data(evidence="nowhere_in_this_file()"),
        finding_data(line=33, category="error_handling", evidence="except:"),
    ]
    result = check(sample, raw)
    assert [k.matched_line for k in result.kept] == [20, 33]
    assert [(d.index, d.reason) for d in result.dropped] == [
        (1, DropReason.INVALID),
        (2, DropReason.INVALID),
        (3, DropReason.EVIDENCE_NOT_FOUND),
    ]
