"""Spec 017: a file that starts with a UTF-8 byte order mark reads like one that doesn't.

The BOM bytes are written here, never committed (Q1): an editor or a git setting could add
or strip one from a committed fixture, and the test would pass for the wrong reason.
"""

import ast
from pathlib import Path

import pytest

from auditor.checker import verify
from auditor.findings import Finding
from auditor.tools import GrepMatch, RepoRoot, ToolError, grep, read_file
from auditor.tools.files import decode_text

from ..conftest import finding_data

BOM = b"\xef\xbb\xbf"
LINES = ["using System;", "", "public static class Discounts", "{", "}"]
SRC = Path(__file__).parents[2] / "src" / "auditor"


@pytest.fixture
def bom_repo(repo: RepoRoot) -> RepoRoot:
    """The conftest repo plus Discounts.cs, starting with a BOM, and the same file without."""
    text = "\r\n".join(LINES).encode("utf-8") + b"\r\n"
    (repo.path / "Discounts.cs").write_bytes(BOM + text)
    (repo.path / "Plain.cs").write_bytes(text)
    return repo


def test_read_file_drops_a_leading_bom(bom_repo: RepoRoot) -> None:
    with_bom = read_file(bom_repo, "Discounts.cs")
    without = read_file(bom_repo, "Plain.cs")

    assert with_bom.lines[0] == "using System;"
    assert with_bom.lines == without.lines
    assert with_bom.total_lines == without.total_lines == len(LINES)


def test_grep_finds_line_one_of_a_bom_file(bom_repo: RepoRoot) -> None:
    result = grep(bom_repo, "using System")

    assert GrepMatch("Discounts.cs", 1, "using System;") in result.matches
    assert all("\ufeff" not in m.text for m in result.matches)


def test_the_checker_keeps_a_quote_of_line_one(bom_repo: RepoRoot) -> None:
    """A guard, not a fix: this passed before 017, because a quote's first line need only be
    the end of a code line (ADR-008), and `using System;` ends `\\ufeffusing System;`."""
    finding = Finding.model_validate(
        finding_data(file="Discounts.cs", line=1, evidence="using System;")
    )

    result = verify(bom_repo, [finding])

    assert result.dropped == ()
    (kept,) = result.kept
    assert kept.matched_line == 1


def test_a_bom_after_the_start_is_kept(repo: RepoRoot) -> None:
    (repo.path / "middle.txt").write_bytes(b"first line\n" + BOM + b"second line\n")

    assert read_file(repo, "middle.txt").lines == ("first line", "\ufeffsecond line")


def test_only_one_leading_bom_is_dropped() -> None:
    assert decode_text(BOM + BOM + b"x") == "\ufeffx"


def test_a_utf16_file_is_still_binary(repo: RepoRoot) -> None:
    (repo.path / "wide.txt").write_bytes("zebra\nquagga\n".encode("utf-16"))

    with pytest.raises(ToolError, match="binary"):
        read_file(repo, "wide.txt")
    assert grep(repo, "quagga").matches == ()


def test_invalid_utf8_is_still_replaced() -> None:
    assert decode_text(BOM + b"caf\xe9") == "caf\ufffd"


@pytest.mark.parametrize("module", ["tools/files.py", "checker.py", "agent/tools.py"])
def test_file_text_is_decoded_in_one_place(module: str) -> None:
    """The 013 lesson: behaviour in two places drifts. Only decode_text decodes file data."""
    tree = ast.parse((SRC / module).read_text(encoding="utf-8"))
    allowed: set[ast.AST] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "decode_text":
            allowed.update(ast.walk(node))
    direct = [
        f"line {node.lineno}"
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "decode"
        and node not in allowed
    ]
    assert direct == [], f"{module} decodes file data without decode_text: {direct}"
