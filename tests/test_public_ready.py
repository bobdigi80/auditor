"""The repo stays public-ready: a licence, and no personal data or run output in any tracked
file (spec 011). gitleaks guards secrets on every commit; this guards what it doesn't look for.
"""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
MAX_BYTES = 1024 * 1024

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
ALLOWED_EMAIL = re.compile(
    r"(?i)(@example\.com|\.example|^5314851\+bobdigi80@users\.noreply\.github\.com)$"
)

HOME_PATH = re.compile(r"(?i)(?:[A-Z]:[\\/]+Users[\\/]+|/Users/|/home/)([^\\/\s\"'`,;)|]+)")
PLACEHOLDER_USERS = {"x", "someone", "...", "<name>"}
"""Names the tests and docs use on purpose, to show what the path guard refuses."""


def emails(text: str) -> list[str]:
    """Email addresses that aren't example data or the project's GitHub noreply address."""
    return [m for m in EMAIL.findall(text) if not ALLOWED_EMAIL.search(m)]


def home_paths(text: str) -> list[str]:
    """Home-directory paths naming a real-looking user."""
    return [
        m.group(0)
        for m in HOME_PATH.finditer(text)
        if m.group(1).lower().strip("\\") not in PLACEHOLDER_USERS
    ]


def forbidden(path: str) -> bool:
    """Run output and local secrets never belong in the repo."""
    name = path.rsplit("/", 1)[-1]
    return (
        path.startswith("runs/")
        or name == ".env"
        or (name.startswith(".env.") and name != ".env.example")
    )


# The matchers ------------------------------------------------------------------------------------

USER = "js" + "mith"
MAIL = "someone.real" + "@" + "gmail.com"
"""Planted values, built at run time so this file passes its own scan."""


@pytest.mark.parametrize(
    ("text", "found"),
    [
        (f"write to {MAIL}", [MAIL]),
        ("ada@example.com and ADA@example.com", []),
        ("accounts@harbour.example", []),
        ("5314851+bobdigi80@users.noreply.github.com", []),
        ("@pytest.mark.parametrize", []),
    ],
)
def test_emails(text: str, found: list[str]) -> None:
    assert emails(text) == found


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("C:\\Users\\" + USER + "\\notes.txt", ["C:\\Users\\" + USER]),
        ("C:/Users/" + USER + "/x", ["C:/Users/" + USER]),
        ("/home/" + USER + "/.ssh/id_rsa", ["/home/" + USER]),
        ("/Users/" + USER + "/code", ["/Users/" + USER]),
        (r"C:\Users\x and C:\\Users\\someone\\notes.txt", []),
        (r"C:\Users\<name>", []),
        (r"C:\src\auditor and C:/x", []),
    ],
)
def test_home_paths(text: str, found: list[str]) -> None:
    assert home_paths(text) == found


@pytest.mark.parametrize(
    ("path", "bad"),
    [
        ("runs/20261209-1200-eval/eval.json", True),
        (".env", True),
        ("sub/.env.local", True),
        (".env.example", False),
        ("tests/recordings/loans/x.json", False),
    ],
)
def test_forbidden(path: str, bad: bool) -> None:
    assert forbidden(path) is bad


# The repo -----------------------------------------------------------------------------------------


def tracked_files() -> list[str]:
    git = shutil.which("git")
    if git is None:
        pytest.skip("git isn't available")
    listed = subprocess.run(
        [git, "ls-files", "-z"], cwd=REPO, capture_output=True, check=True
    ).stdout.decode("utf-8")
    return [p for p in listed.split("\0") if p and (REPO / p).is_file()]


def tracked_text() -> dict[str, str]:
    texts: dict[str, str] = {}
    for path in tracked_files():
        data = (REPO / path).read_bytes()
        if b"\0" in data[:8192]:
            continue
        texts[path] = data.decode("utf-8", errors="replace")
    return texts


def test_the_licence_is_mit() -> None:
    licence = (REPO / "LICENSE").read_text(encoding="utf-8")
    assert licence.startswith("MIT License")
    assert "Copyright (c) 2026 Ian Potts" in licence
    assert 'license = "MIT"' in (REPO / "pyproject.toml").read_text(encoding="utf-8")


def test_no_tracked_file_holds_an_email_address() -> None:
    found = {path: hits for path, text in tracked_text().items() if (hits := emails(text))}
    assert found == {}


def test_no_tracked_file_holds_a_home_directory_path() -> None:
    found = {path: hits for path, text in tracked_text().items() if (hits := home_paths(text))}
    assert found == {}


def test_no_run_output_or_env_file_is_tracked() -> None:
    assert [p for p in tracked_files() if forbidden(p)] == []


def test_no_tracked_file_is_over_1_mib() -> None:
    sizes = {p: (REPO / p).stat().st_size for p in tracked_files()}
    assert {p: s for p, s in sizes.items() if s > MAX_BYTES} == {}
