"""report.sarif: the kept findings in SARIF 2.1.0 (spec 024).

Each test reads the log back as JSON, as a SARIF consumer would. Control characters are built
with chr() so this file holds none itself."""

import json
import os
from pathlib import Path
from typing import Any

import pytest

from auditor import __version__
from auditor.findings import CONTEXT_LINES, Category, ScanResult, ScanStatus, quote_lines
from auditor.sarif import repo_prefix, sarif_json
from auditor.tools import RepoRoot

from .agent.fakes import loans_finding
from .test_html_report import DROPPED, FINDINGS, LOANS_ROOT, scan_result

SNAPSHOT = Path(__file__).parent / "snapshots" / "report.sarif"

ESC, BEL, CSI, RLO, WJ = chr(0x1B), chr(0x07), chr(0x9B), chr(0x202E), chr(0x2060)
HOSTILE = [ESC, BEL, CSI, RLO, WJ]


def log_of(result: ScanResult, root: RepoRoot | None = None) -> Any:
    return json.loads(sarif_json(result, root))


def sarif(findings: list[dict[str, object]], root: RepoRoot = LOANS_ROOT) -> Any:
    """The log of a scan of `root`, written with the root, as `scan` writes it."""
    return log_of(scan_result(root, findings), root)


def results(log: Any) -> list[Any]:
    [run] = log["runs"]
    return run["results"]


def physical(result: Any) -> Any:
    [location] = result["locations"]
    return location["physicalLocation"]


# The log and the tool ---------------------------------------------------------------------------


def test_the_log_is_sarif_2_1_0_with_one_run() -> None:
    log = sarif(FINDINGS)
    assert log["version"] == "2.1.0"
    assert log["$schema"].endswith("sarif-schema-2.1.0.json")
    assert len(log["runs"]) == 1


def test_the_driver_names_auditor_and_has_one_rule_per_category() -> None:
    driver = sarif(FINDINGS)["runs"][0]["tool"]["driver"]
    assert driver["name"] == "Auditor"
    assert driver["version"] == __version__
    assert driver["informationUri"] == "https://github.com/bobdigi80/auditor"
    assert [rule["id"] for rule in driver["rules"]] == [c.value for c in Category]
    assert [rule["shortDescription"]["text"] for rule in driver["rules"]] == [
        "Bug",
        "Security weakness",
        "Error handling",
        "Resource leak",
        "Dead code",
        "Test gap",
    ]
    assert not any("name" in rule for rule in driver["rules"])  # SARIF1001: name == id
    for rule in driver["rules"]:
        assert rule["shortDescription"]["text"]
        assert rule["fullDescription"]["text"]


def github_anchor(heading: str) -> str:
    """GitHub's anchor for a Markdown heading: lower case, punctuation other than `-` and `_`
    removed (backticks included), spaces to `-`."""
    kept = "".join(c for c in heading.strip().lower() if c.isalnum() or c in " -_")
    return kept.replace(" ", "-")


def test_github_anchor_matches_githubs_rule() -> None:
    assert github_anchor("`error_handling`") == "error_handling"
    assert github_anchor("Findings in VS Code") == "findings-in-vs-code"
    assert github_anchor("`auditor runs`") == "auditor-runs"


def test_every_rule_links_to_its_readme_heading() -> None:
    """Spec 026: `helpUri` is the README section for the category. If a heading is renamed,
    this fails here rather than as a dead link on GitHub."""
    readme = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")
    anchors = {github_anchor(line[4:]) for line in readme.splitlines() if line.startswith("### ")}
    rules = sarif(FINDINGS)["runs"][0]["tool"]["driver"]["rules"]
    for rule in rules:
        assert rule["helpUri"] == f"https://github.com/bobdigi80/auditor#{rule['id']}"
        assert rule["id"] in anchors, rule["id"]


# Results ----------------------------------------------------------------------------------------


def test_one_result_per_kept_finding_in_severity_file_line_order() -> None:
    log = sarif([*FINDINGS, *DROPPED])
    places = [
        (physical(r)["artifactLocation"]["uri"], physical(r)["region"]["startLine"])
        for r in results(log)
    ]
    # B03 catalogue.py:27 high, B04 members.py:41 high, B01 lending.py:81 medium; none dropped.
    assert places == [
        ("loans/catalogue.py", 27),
        ("loans/members.py", 41),
        ("loans/lending.py", 81),
    ]


def test_each_result_carries_its_rule_level_and_message() -> None:
    finding = loans_finding(
        3, title="Unsalted MD5", explanation="Fast to crack.", suggested_fix="Use scrypt."
    )
    log = sarif([finding])
    [result] = results(log)
    rules = log["runs"][0]["tool"]["driver"]["rules"]

    assert result["ruleId"] == "security"
    assert rules[result["ruleIndex"]]["id"] == "security"
    assert result["level"] == "error"
    assert result["message"] == {"text": "Unsalted MD5\n\nFast to crack.\n\nFix: Use scrypt."}
    assert result["properties"] == {
        "severity": "high",
        "category": "security",
        "security-severity": "8.0",  # spec 027
    }


@pytest.mark.parametrize(
    ("severity", "level"), [("high", "error"), ("medium", "warning"), ("low", "note")]
)
def test_severity_maps_to_a_sarif_level(severity: str, level: str) -> None:
    [result] = results(sarif([loans_finding(0, severity=severity)]))
    assert result["level"] == level


def test_the_region_spans_the_quote_with_the_snippet() -> None:
    lines = (LOANS_ROOT.path / "loans" / "catalogue.py").read_text(encoding="utf-8").splitlines()
    two_lines = "\n".join(lines[26:28])
    [result] = results(sarif([loans_finding(2, line=27, evidence=two_lines)]))

    assert physical(result)["artifactLocation"] == {
        "uri": "loans/catalogue.py",
        "uriBaseId": "SRCROOT",
    }
    assert physical(result)["region"] == {
        "startLine": 27,
        "endLine": 28,
        "snippet": {"text": two_lines},
    }


def test_blank_lines_around_a_quote_are_not_counted() -> None:
    assert quote_lines("\n\n  a\n  b\n\n") == ["  a", "  b"]
    assert quote_lines("one") == ["one"]


def test_a_path_with_a_space_and_non_ascii_is_percent_encoded(tmp_path: Path) -> None:
    folder = tmp_path / "dir with space" / "naïve"
    folder.mkdir(parents=True)
    (folder / "app.py").write_text("password = 'hunter2' + suffix\n", encoding="utf-8")
    root = RepoRoot(tmp_path)
    finding = loans_finding(
        0, file="dir with space/naïve/app.py", line=1, evidence="password = 'hunter2' + suffix"
    )
    [result] = results(sarif([finding], root))
    assert physical(result)["artifactLocation"]["uri"] == "dir%20with%20space/na%C3%AFve/app.py"


# What must never be in the file -----------------------------------------------------------------


def test_no_absolute_path_and_no_original_uri_base_ids() -> None:
    text = sarif_json(scan_result(LOANS_ROOT, [*FINDINGS, *DROPPED]), LOANS_ROOT)
    absolute = LOANS_ROOT.path
    for spelling in {absolute.as_posix(), str(absolute), json.dumps(str(absolute))[1:-1]}:
        assert spelling not in text
    assert "originalUriBaseIds" not in text


def test_hostile_text_is_gone_raw_and_escaped(tmp_path: Path) -> None:
    code = f"x = 1  # {ESC}[31mred{BEL} {RLO}evil{CSI}0m"
    (tmp_path / "app.py").write_text(code + "\n", encoding="utf-8")
    root = RepoRoot(tmp_path)
    finding = loans_finding(
        0,
        file="app.py",
        line=1,
        evidence=code,
        title=f"Bad {ESC}]0;pwned{BEL} title {RLO}here{WJ}",
        explanation=f"Line one {ESC}[2J\nLine two {CSI}31m",
        suggested_fix=f"Do {ESC}[1mthis",
    )
    result = scan_result(root, [finding])
    assert len(result.check.kept) == 1  # kept, so its text really reaches the file
    text = sarif_json(result)

    for char in HOSTILE:
        assert char not in text
        assert json.dumps(char)[1:-1] not in text  # the escaped form, e.g. backslash-u001b
    [found] = results(json.loads(text))
    assert found["message"]["text"] == (
        "Bad ]0;pwned title here\n\nLine one [2J\nLine two 31m\n\nFix: Do [1mthis"
    )
    assert physical(found)["region"]["snippet"]["text"] == "x = 1  # [31mred evil0m"


# The code around each result (spec 026) ---------------------------------------------------------


def file_lines(root: RepoRoot, file: str) -> list[str]:
    return (root.path / file).read_text(encoding="utf-8").splitlines()


def test_each_result_has_the_code_around_it() -> None:
    extra: list[int] = []
    for found in results(sarif(FINDINGS)):
        location = physical(found)
        region, context = location["region"], location["contextRegion"]
        lines = file_lines(LOANS_ROOT, location["artifactLocation"]["uri"])
        assert context["startLine"] == max(1, region["startLine"] - CONTEXT_LINES)
        assert context["endLine"] == min(len(lines), region["endLine"] + CONTEXT_LINES)
        expected = lines[context["startLine"] - 1 : context["endLine"]]
        assert context["snippet"]["text"] == "\n".join(expected)
        extra.append(len(expected) - (region["endLine"] - region["startLine"] + 1))
    # members.py:41 is that file's last line, so not every result has context after it, but
    # one mid-file result must have the full context on both sides.
    assert 2 * CONTEXT_LINES in extra


def test_the_context_is_clamped_to_the_file(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("first = 1\nsecond = 2\nthird = 3\n", encoding="utf-8")
    root = RepoRoot(tmp_path)
    top = loans_finding(0, file="app.py", line=1, evidence="first = 1")
    bottom = loans_finding(0, file="app.py", line=3, evidence="third = 3")
    contexts = [physical(found)["contextRegion"] for found in results(sarif([top, bottom], root))]
    whole = {"startLine": 1, "endLine": 3, "snippet": {"text": "first = 1\nsecond = 2\nthird = 3"}}
    assert contexts == [whole, whole]


def test_no_context_without_a_root() -> None:
    log = log_of(scan_result(LOANS_ROOT, FINDINGS))
    assert all("contextRegion" not in physical(found) for found in results(log))
    with_root = sarif(FINDINGS)
    for found in results(with_root):
        del physical(found)["contextRegion"]
    assert log == with_root  # nothing else depends on the root


def test_no_context_when_the_file_cannot_be_read_now(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("password = 'hunter2' + suffix\n", encoding="utf-8")
    root = RepoRoot(tmp_path)
    finding = loans_finding(0, file="app.py", line=1, evidence="password = 'hunter2' + suffix")
    result = scan_result(root, [finding])
    assert len(result.check.kept) == 1
    (tmp_path / "app.py").unlink()
    [found] = results(log_of(result, root))
    assert "contextRegion" not in physical(found)
    assert physical(found)["region"]["snippet"]["text"] == "password = 'hunter2' + suffix"


def test_hostile_file_text_around_the_quote_is_gone(tmp_path: Path) -> None:
    hostile = f"# {ESC}[31mred{BEL} {RLO}evil{CSI}0m{WJ}"
    (tmp_path / "app.py").write_text(f"total = compute(1)\n{hostile}\n", encoding="utf-8")
    root = RepoRoot(tmp_path)
    finding = loans_finding(0, file="app.py", line=1, evidence="total = compute(1)")
    result = scan_result(root, [finding])
    assert len(result.check.kept) == 1
    text = sarif_json(result, root)
    [found] = results(json.loads(text))
    context = physical(found)["contextRegion"]
    assert context["endLine"] == 2  # the hostile line is inside the context
    for char in HOSTILE:
        assert char not in text
        assert json.dumps(char)[1:-1] not in text
    assert context["snippet"]["text"] == "total = compute(1)\n# [31mred evil0m"


def test_both_reports_use_one_context_size() -> None:
    from auditor import findings, html_report
    from auditor import sarif as sarif_module

    assert html_report.CONTEXT_LINES is findings.CONTEXT_LINES
    assert sarif_module.CONTEXT_LINES is findings.CONTEXT_LINES
    assert "CONTEXT_LINES =" not in Path(html_report.__file__).read_text(encoding="utf-8")


# The invocation ---------------------------------------------------------------------------------


def test_the_invocation_carries_the_runs_facts() -> None:
    log = log_of(scan_result(LOANS_ROOT, [*FINDINGS, *DROPPED]))
    [invocation] = log["runs"][0]["invocations"]

    assert invocation["executionSuccessful"] is True
    assert invocation["properties"] == {
        "status": "completed",
        "model": "claude-haiku-5-5",
        "effort": "medium",
        "turns": 10,
        "durationSeconds": 18.0,
        "inputTokens": 1_000,
        "outputTokens": 3_897,
        "cacheReadTokens": 27_609,
        "cacheWriteTokens": 0,
        "estimatedCostUsd": 0.005,
        "checkerFeedback": True,
        "kept": 3,
        "dropped": 2,
    }


@pytest.mark.parametrize("status", [s for s in ScanStatus if s is not ScanStatus.COMPLETED])
def test_an_unfinished_scan_is_not_successful(status: ScanStatus) -> None:
    result = scan_result(LOANS_ROOT, FINDINGS).model_copy(update={"status": status})
    [invocation] = log_of(result)["runs"][0]["invocations"]
    assert invocation["executionSuccessful"] is False
    assert invocation["properties"]["status"] == status.value


# The file ---------------------------------------------------------------------------------------


def test_the_file_is_json_ending_in_one_newline() -> None:
    text = sarif_json(scan_result(LOANS_ROOT, FINDINGS))
    assert text.endswith("}\n")
    assert not text.endswith("\n\n")


def test_matches_the_snapshot() -> None:
    text = sarif_json(scan_result(LOANS_ROOT, [*FINDINGS, *DROPPED]), LOANS_ROOT)
    if os.environ.get("UPDATE_SNAPSHOTS"):
        SNAPSHOT.write_text(text, encoding="utf-8", newline="\n")
        pytest.skip("snapshot updated")
    assert text == SNAPSHOT.read_text(encoding="utf-8")


# Rule help (spec 027) ---------------------------------------------------------------------------


def rules_of(log: Any) -> list[Any]:
    return log["runs"][0]["tool"]["driver"]["rules"]


def test_every_rule_has_help_text_and_markdown_naming_its_link() -> None:
    """GitHub's docs: help.text is required, and help.markdown is shown when present."""
    for rule in rules_of(sarif(FINDINGS)):
        help_ = rule["help"]
        assert help_["text"].startswith(rule["fullDescription"]["text"])
        assert rule["helpUri"] in help_["text"]
        assert f"]({rule['helpUri']})" in help_["markdown"]
        assert rule["fullDescription"]["text"] in help_["markdown"]


# security-severity (spec 027, Q3) ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("severity", "score"), [("high", "8.0"), ("medium", "5.5"), ("low", "2.0")]
)
def test_security_results_carry_a_security_severity(severity: str, score: str) -> None:
    finding = loans_finding(3, severity=severity)  # B04: members.py, security
    assert finding["category"] == "security"
    [result] = results(sarif([finding]))
    assert result["properties"]["security-severity"] == score


def test_other_results_carry_no_security_severity() -> None:
    log = sarif(FINDINGS)
    categories = {found["ruleId"] for found in results(log)}
    assert "security" in categories and len(categories) > 1  # both kinds really reach the file
    for found in results(log):
        assert ("security-severity" in found["properties"]) == (found["ruleId"] == "security")


def test_only_the_security_rule_is_tagged_security() -> None:
    for rule in rules_of(sarif(FINDINGS)):
        tags = rule.get("properties", {}).get("tags")
        assert tags == (["security"] if rule["id"] == "security" else None), rule["id"]


# Paths from the repository root (spec 027) ------------------------------------------------------


def uris(log: Any) -> list[str]:
    return [physical(found)["artifactLocation"]["uri"] for found in results(log)]


def test_a_path_prefix_makes_paths_relative_to_the_repo_root() -> None:
    result = scan_result(LOANS_ROOT, FINDINGS)
    plain = uris(log_of(result))
    prefixed = uris(json.loads(sarif_json(result, path_prefix="samples/loans/repo")))
    assert prefixed == [f"samples/loans/repo/{uri}" for uri in plain]


def test_the_prefix_is_normalised_and_percent_encoded() -> None:
    result = scan_result(LOANS_ROOT, FINDINGS)
    plain = uris(log_of(result))
    for spelling in ("./my app/", "my app\\", " my app "):
        log = json.loads(sarif_json(result, path_prefix=spelling))
        assert uris(log) == [f"my%20app/{uri}" for uri in plain], spelling


@pytest.mark.parametrize("prefix", ["", ".", "./", " "])
def test_an_empty_prefix_changes_nothing(prefix: str) -> None:
    result = scan_result(LOANS_ROOT, FINDINGS)
    assert sarif_json(result, path_prefix=prefix) == sarif_json(result)


@pytest.mark.parametrize(
    "prefix", ["/etc", "\\share", "../up", "a/../../b", "a/..", "C:/x", "C:x", "c:\\x"]
)
def test_an_absolute_or_climbing_prefix_is_refused(prefix: str) -> None:
    with pytest.raises(ValueError, match="relative folder"):
        repo_prefix(prefix)
    with pytest.raises(ValueError, match="relative folder"):
        sarif_json(scan_result(LOANS_ROOT, FINDINGS), path_prefix=prefix)


def test_no_absolute_path_with_a_prefix_and_a_root() -> None:
    text = sarif_json(
        scan_result(LOANS_ROOT, [*FINDINGS, *DROPPED]), LOANS_ROOT, path_prefix="samples/x"
    )
    absolute = LOANS_ROOT.path
    for spelling in {absolute.as_posix(), str(absolute), json.dumps(str(absolute))[1:-1]}:
        assert spelling not in text
    assert "contextRegion" in text  # the root was really used
