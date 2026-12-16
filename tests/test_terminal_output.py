"""What `scan` prints and where it writes, for daily use (spec 021)."""

import io
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import typer
from typer.testing import CliRunner

import auditor.cli
from auditor.agent.options import ScanSettings
from auditor.checker import check
from auditor.cli import app
from auditor.findings import ScanResult
from auditor.reporting import (
    ensure_output_folder,
    finding_lines,
    safe_text,
    start_line,
    tolerate_unencodable,
)
from auditor.tools import RepoRoot

from .agent.fakes import LOANS, Call, FakeQuery, loans_finding, result_message

runner = CliRunner()

# B01 lending.py:81 medium, B03 catalogue.py:27 high, B04 members.py:41 high, B02 models.py:18
FINDINGS = [loans_finding(0), loans_finding(3), loans_finding(1), loans_finding(2)]


@pytest.fixture(autouse=True)
def no_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A copy of the loans sample, so a scan's default output never lands in the real one."""
    copy = tmp_path / "loans"
    shutil.copytree(LOANS.repo, copy)
    return copy


def fake_with(*findings: dict[str, object]) -> FakeQuery:
    return FakeQuery([Call("report_findings", {"findings": list(findings)})], result_message())


def scan_result(*findings: dict[str, object]) -> ScanResult:
    """A completed ScanResult whose check is the real checker's verdict on `findings`."""
    return ScanResult.model_validate(
        {
            "status": "completed",
            "model": "claude-haiku-5-5",
            "effort": "medium",
            "turns": 3,
            "duration_s": 4.0,
            "usage": {},
            "estimated_cost_usd": 0.01,
            "tool_calls": {},
            "tool_errors": 0,
            "report_rejections": 0,
            "check": check(RepoRoot(LOANS.repo), list(findings)).model_dump(),
            "started_at": "2026-12-15T09:00:00Z",
        }
    )


# safe_text -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Plain title", "Plain title"),
        ("Red \x1b[31malert\x1b[0m", "Red ?[31malert?[0m"),
        ("Bell\x07 and null\x00", "Bell? and null?"),
        ("C1 \x9b2J control", "C1 ?2J control"),
        ("Delete\x7f", "Delete?"),
        ("Two\nlines\r\nhere", "Two lines here"),
        ("Tab\there", "Tab here"),
        ("Bidi \u202eoverride\u2066", "Bidi ?override?"),
        ("Unicode is fine: café, 日本, \u2060", "Unicode is fine: café, 日本, \u2060"),
    ],
)
def test_safe_text_makes_model_text_one_harmless_line(text: str, expected: str) -> None:
    assert safe_text(text) == expected


# finding_lines ---------------------------------------------------------------------------------


def test_findings_are_listed_by_severity_then_file_then_line() -> None:
    lines = finding_lines(scan_result(*FINDINGS), width=200)

    assert [line.split()[:3] for line in lines] == [
        ["HIGH", "loans/catalogue.py:27", "security"],
        ["HIGH", "loans/members.py:41", "security"],
        ["MEDIUM", "loans/lending.py:81", "bug"],
        ["MEDIUM", "loans/models.py:18", "bug"],
    ]
    assert lines[0].endswith("Problem B03")


def test_the_columns_line_up() -> None:
    lines = finding_lines(scan_result(*FINDINGS), width=200)
    starts = {line.index("Problem") for line in lines}
    assert len(starts) == 1


def test_a_long_title_is_cut_to_the_width() -> None:
    lines = finding_lines(scan_result(loans_finding(0, title="x" * 120)), width=60)
    [line] = lines
    assert len(line) == 60
    assert line.endswith("...")


def test_a_hostile_title_prints_as_one_harmless_line() -> None:
    # The schema already refuses a title with a line break; it doesn't refuse control codes.
    [line] = finding_lines(scan_result(loans_finding(0, title="a\x1b]0;pwned\x07b")), 200)
    assert "\x1b" not in line
    assert "\x07" not in line
    assert line.endswith("a?]0;pwned?b")


def test_with_no_width_nothing_is_cut() -> None:
    """Output sent to a file or a pipe has no width to fit (spec 022, from the 021 demo)."""
    [line] = finding_lines(scan_result(loans_finding(0, title="x" * 120)), width=None)
    assert line.endswith("x" * 120)


class FakeStdout:
    def __init__(self, tty: bool) -> None:
        self.tty = tty

    def isatty(self) -> bool:
        return self.tty


@pytest.mark.parametrize(("tty", "expected"), [(True, 97), (False, None)])
def test_the_width_comes_from_a_terminal_only(
    monkeypatch: pytest.MonkeyPatch, tty: bool, expected: int | None
) -> None:
    monkeypatch.setattr(sys, "stdout", FakeStdout(tty))
    monkeypatch.setattr(shutil, "get_terminal_size", lambda: os.terminal_size((97, 30)))
    assert auditor.cli.terminal_width() == expected


def test_piped_output_lists_whole_titles(monkeypatch: pytest.MonkeyPatch, repo: Path) -> None:
    monkeypatch.setattr(
        auditor.cli, "scan_query", fake_with(loans_finding(0, title="A long title " * 9))
    )
    result = runner.invoke(app, ["scan", str(repo)])
    assert ("A long title " * 9).strip() in result.stdout


def test_no_findings_no_lines() -> None:
    assert finding_lines(scan_result(), width=80) == []


# start_line ------------------------------------------------------------------------------------


def test_the_start_line_names_the_model_effort_and_caps() -> None:
    settings = ScanSettings(model="claude-sonnet-5-5", effort="high", max_turns=7)
    assert start_line("loans", settings) == (
        "Scanning loans with claude-sonnet-5-5 (effort high; caps: 7 turns, $0.50 est.)..."
    )


# ensure_output_folder --------------------------------------------------------------------------


def test_the_output_folder_ignores_itself(tmp_path: Path) -> None:
    runs = ensure_output_folder(tmp_path)

    assert runs == tmp_path / ".auditor" / "runs"
    assert (tmp_path / ".auditor" / ".gitignore").read_text(encoding="utf-8") == "*\n"


def test_an_existing_gitignore_is_left_alone(tmp_path: Path) -> None:
    (tmp_path / ".auditor").mkdir()
    (tmp_path / ".auditor" / ".gitignore").write_text("mine\n", encoding="utf-8")

    ensure_output_folder(tmp_path)

    assert (tmp_path / ".auditor" / ".gitignore").read_text(encoding="utf-8") == "mine\n"


def test_an_output_folder_that_is_a_file_is_refused(tmp_path: Path) -> None:
    (tmp_path / ".auditor").write_text("not a folder", encoding="utf-8")
    with pytest.raises(OSError, match="isn't a folder"):
        ensure_output_folder(tmp_path)


def _link_dir(link: Path, target: Path) -> None:
    """A directory link: a junction on Windows (no privilege needed), a symlink elsewhere."""
    if sys.platform == "win32":
        subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True
        )
    else:
        link.symlink_to(target, target_is_directory=True)


@pytest.mark.parametrize("linked", [".auditor", ".auditor/runs"])
def test_a_linked_output_folder_is_refused(tmp_path: Path, linked: str) -> None:
    """A scanned repo could commit a link here to send our writes somewhere else."""
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    repo = tmp_path / "repo"
    (repo / ".auditor").mkdir(parents=True)
    if linked == ".auditor":
        (repo / ".auditor").rmdir()
    _link_dir(repo / linked, elsewhere)

    with pytest.raises(OSError, match="isn't a folder"):
        ensure_output_folder(repo)
    assert list(elsewhere.iterdir()) == []


def test_a_runs_file_is_refused(tmp_path: Path) -> None:
    (tmp_path / ".auditor").mkdir()
    (tmp_path / ".auditor" / "runs").write_text("not a folder", encoding="utf-8")
    with pytest.raises(OSError, match="isn't a folder"):
        ensure_output_folder(tmp_path)


def test_a_dangling_gitignore_link_is_refused_not_followed(tmp_path: Path) -> None:
    target = tmp_path / "elsewhere" / "planted.txt"
    target.parent.mkdir()
    (tmp_path / "repo" / ".auditor").mkdir(parents=True)
    try:
        (tmp_path / "repo" / ".auditor" / ".gitignore").symlink_to(target)
    except OSError as err:
        pytest.skip(f"can't create symlinks here: {err}")

    with pytest.raises(OSError, match="isn't a file"):
        ensure_output_folder(tmp_path / "repo")
    assert not target.exists()


# tolerate_unencodable --------------------------------------------------------------------------


def test_a_cp1252_stream_replaces_what_it_cant_encode() -> None:
    raw = io.BytesIO()
    stream = io.TextIOWrapper(raw, encoding="cp1252", newline="\n")
    tolerate_unencodable(stream)

    stream.write("word\u2060joiner\n")
    stream.flush()

    assert raw.getvalue() == b"word?joiner\n"


def test_a_stream_that_cant_be_reconfigured_is_left_alone() -> None:
    stream = io.StringIO()
    tolerate_unencodable(stream)
    stream.write("fine\u2060")
    assert stream.getvalue() == "fine\u2060"


# The CLI ---------------------------------------------------------------------------------------


def test_from_another_folder_a_scan_writes_beside_the_scanned_code(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, repo: Path
) -> None:
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    monkeypatch.setattr(auditor.cli, "scan_query", fake_with(*FINDINGS))

    result = runner.invoke(app, ["scan", str(repo)])

    assert result.exit_code == 0, result.output
    [folder] = (repo / ".auditor" / "runs").iterdir()
    assert folder.name.endswith("-loans")
    assert (folder / "report.md").exists()
    assert (repo / ".auditor" / ".gitignore").read_text(encoding="utf-8") == "*\n"
    assert list(elsewhere.iterdir()) == []


def test_with_no_path_the_current_folder_is_scanned(
    monkeypatch: pytest.MonkeyPatch, repo: Path
) -> None:
    monkeypatch.chdir(repo)
    fake = fake_with(*FINDINGS)
    monkeypatch.setattr(auditor.cli, "scan_query", fake)

    result = runner.invoke(app, ["scan"])

    assert result.exit_code == 0, result.output
    assert Path(fake.options[0].cwd or "").resolve() == repo.resolve()
    assert (repo / ".auditor" / "runs").is_dir()


def test_out_writes_there_and_leaves_the_repo_alone(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, repo: Path
) -> None:
    monkeypatch.setattr(auditor.cli, "scan_query", fake_with(*FINDINGS))

    result = runner.invoke(app, ["scan", str(repo), "--out", str(tmp_path / "out")])

    assert result.exit_code == 0, result.output
    assert len(list((tmp_path / "out").iterdir())) == 1
    assert not (repo / ".auditor").exists()


@pytest.mark.skipif(shutil.which("git") is None, reason="git isn't installed")
def test_a_scan_leaves_git_status_unchanged(monkeypatch: pytest.MonkeyPatch, repo: Path) -> None:
    def status() -> str:
        return subprocess.run(
            ["git", "status", "--porcelain", "-uall"],
            cwd=repo,
            capture_output=True,
            text=True,
            check=True,
        ).stdout

    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    before = status()
    monkeypatch.setattr(auditor.cli, "scan_query", fake_with(*FINDINGS))

    result = runner.invoke(app, ["scan", str(repo)])

    assert result.exit_code == 0, result.output
    assert (repo / ".auditor" / "runs").is_dir()
    assert status() == before


def test_the_terminal_lists_the_findings_then_the_report(
    monkeypatch: pytest.MonkeyPatch, repo: Path
) -> None:
    dropped = loans_finding(1, evidence="not in the file at all")
    monkeypatch.setattr(auditor.cli, "scan_query", fake_with(*FINDINGS, dropped))
    monkeypatch.setenv("COLUMNS", "120")

    result = runner.invoke(app, ["scan", str(repo)])

    assert result.exit_code == 0, result.output
    lines = result.stdout.splitlines()
    assert lines[0] == "completed in 6 turns, 0m 04s"
    assert lines[2] == "findings: 4 kept, 1 dropped"
    listed = [line for line in lines if line.startswith(("HIGH", "MEDIUM", "LOW"))]
    assert [line.split()[1] for line in listed] == [
        "loans/catalogue.py:27",
        "loans/members.py:41",
        "loans/lending.py:81",
        "loans/models.py:18",
    ]
    assert lines[-2] == "1 dropped by the checker (see the report)"
    assert lines[-1].startswith("report: ")
    assert lines[-1].endswith("/report.html")
    assert ".auditor/runs/" in lines[-1]


def test_nothing_dropped_no_dropped_line(monkeypatch: pytest.MonkeyPatch, repo: Path) -> None:
    monkeypatch.setattr(auditor.cli, "scan_query", fake_with(*FINDINGS))
    result = runner.invoke(app, ["scan", str(repo)])
    assert "dropped by the checker" not in result.stdout


def test_json_output_is_only_the_result(monkeypatch: pytest.MonkeyPatch, repo: Path) -> None:
    monkeypatch.setattr(auditor.cli, "scan_query", fake_with(*FINDINGS))
    result = runner.invoke(app, ["scan", str(repo), "--json"])

    assert result.exit_code == 0, result.output
    assert len(ScanResult.model_validate_json(result.stdout).check.kept) == 4


def test_the_start_line_shows_the_caps(monkeypatch: pytest.MonkeyPatch, repo: Path) -> None:
    monkeypatch.setattr(auditor.cli, "scan_query", fake_with(*FINDINGS))
    result = runner.invoke(app, ["scan", str(repo), "--max-turns", "9"])

    assert result.stderr.splitlines()[0] == (
        "Scanning loans with claude-haiku-5-5 (effort medium; caps: 9 turns, $0.50 est.)..."
    )


def test_open_launches_the_report_once(monkeypatch: pytest.MonkeyPatch, repo: Path) -> None:
    launched: list[str] = []

    def fake_launch(url: str, wait: bool = False, locate: bool = False) -> int:
        assert Path(url).exists()
        launched.append(url)
        return 0

    monkeypatch.setattr(typer, "launch", fake_launch)
    monkeypatch.setattr(auditor.cli, "scan_query", fake_with(*FINDINGS))

    result = runner.invoke(app, ["scan", str(repo), "--open"])

    assert result.exit_code == 0, result.output
    [url] = launched
    assert Path(url).name == "report.html"
    assert Path(url).parent.parent == repo.resolve() / ".auditor" / "runs"


def test_without_open_nothing_is_launched(monkeypatch: pytest.MonkeyPatch, repo: Path) -> None:
    def fail_launch(*args: object, **kwargs: object) -> int:
        raise AssertionError("launched without --open")

    monkeypatch.setattr(typer, "launch", fail_launch)
    monkeypatch.setattr(auditor.cli, "scan_query", fake_with(*FINDINGS))

    assert runner.invoke(app, ["scan", str(repo)]).exit_code == 0


def test_a_cp1252_console_doesnt_crash_on_model_text(
    monkeypatch: pytest.MonkeyPatch, repo: Path
) -> None:
    monkeypatch.setattr(
        auditor.cli, "scan_query", fake_with(loans_finding(0, title="Word\u2060joiner"))
    )
    cp1252 = CliRunner(charset="cp1252")

    result = cp1252.invoke(app, ["scan", str(repo)])

    assert result.exception is None or isinstance(result.exception, SystemExit), result.exception
    assert result.exit_code == 0, result.output
    assert "Word?joiner" in result.stdout


def test_verify_prints_titles_safely(tmp_path: Path) -> None:
    findings = tmp_path / "findings.json"
    findings.write_text(json.dumps([loans_finding(0, title="Evil\x1b[2Jtitle")]), encoding="utf-8")

    result = runner.invoke(app, ["verify", str(LOANS.repo), str(findings)])

    assert result.exit_code == 0, result.output
    assert "\x1b" not in result.stdout
    assert "Evil?[2Jtitle" in result.stdout


def test_eval_still_defaults_to_runs() -> None:
    assert os.fspath(auditor.cli.EVAL_OUT_DEFAULT) == "runs"
