import pytest

from auditor.tools import RepoRoot, ToolError, read_file
from auditor.tools.files import MAX_FILE_BYTES, MAX_LINE_CHARS, MAX_LINES

from ..conftest import LONG_FILE_LINES


def test_reads_a_whole_small_file(repo: RepoRoot) -> None:
    excerpt = read_file(repo, "src/app/util.py")
    assert excerpt.path == "src/app/util.py"
    assert excerpt.lines == ("def add(a, b):", "    return a + b  # TODO check types")
    assert (excerpt.start, excerpt.end, excerpt.total_lines) == (1, 2, 2)
    assert not excerpt.truncated


def test_range_is_one_based_and_inclusive(repo: RepoRoot) -> None:
    excerpt = read_file(repo, "long.py", start=10, end=12)
    assert excerpt.lines == ("line 10", "line 11", "line 12")
    assert (excerpt.start, excerpt.end, excerpt.total_lines) == (10, 12, LONG_FILE_LINES)
    assert not excerpt.truncated


def test_caps_at_the_line_limit(repo: RepoRoot) -> None:
    excerpt = read_file(repo, "long.py")
    assert len(excerpt.lines) == MAX_LINES
    assert excerpt.end == MAX_LINES
    assert excerpt.truncated


def test_end_past_the_file_is_clamped(repo: RepoRoot) -> None:
    excerpt = read_file(repo, "src/app/util.py", start=2, end=99)
    assert (excerpt.start, excerpt.end) == (2, 2)
    assert not excerpt.truncated


def test_crlf_line_endings_are_stripped(repo: RepoRoot) -> None:
    (repo.path / "win.cs").write_bytes(b"a\r\nb\r\n")
    assert read_file(repo, "win.cs").lines == ("a", "b")


def test_long_lines_are_cut(repo: RepoRoot) -> None:
    (repo.path / "wide.js").write_text("x" * (MAX_LINE_CHARS + 50) + "\n")
    (line,) = read_file(repo, "wide.js").lines
    assert line == "x" * MAX_LINE_CHARS + "…"


def test_invalid_utf8_is_replaced_not_fatal(repo: RepoRoot) -> None:
    excerpt = read_file(repo, "bad_utf8.txt")
    assert excerpt.lines[0] == "ok"
    assert "�" in excerpt.lines[1]


def test_empty_file_gives_no_lines(repo: RepoRoot) -> None:
    excerpt = read_file(repo, "empty.txt")
    assert (excerpt.lines, excerpt.total_lines, excerpt.end) == ((), 0, 0)


@pytest.mark.parametrize(
    ("path", "message"),
    [
        ("missing.py", "does not exist"),
        ("src", "is a directory"),
        ("image.png", "binary"),
        ("../outside.txt", "outside the repository"),
    ],
)
def test_refuses(repo: RepoRoot, path: str, message: str) -> None:
    with pytest.raises(ToolError, match=message):
        read_file(repo, path)


def test_refuses_files_over_the_size_limit(repo: RepoRoot) -> None:
    (repo.path / "huge.txt").write_bytes(b"a\n" * (MAX_FILE_BYTES // 2 + 1))
    with pytest.raises(ToolError, match="too large"):
        read_file(repo, "huge.txt")


@pytest.mark.parametrize(
    ("start", "end", "message"),
    [(0, None, "start must be 1 or more"), (3, None, "past the end"), (2, 1, "before start")],
)
def test_rejects_bad_ranges(repo: RepoRoot, start: int, end: int | None, message: str) -> None:
    with pytest.raises(ToolError, match=message):
        read_file(repo, "src/app/util.py", start=start, end=end)
