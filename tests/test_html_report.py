"""`report.html`: one self-contained page per scan, with untrusted text kept as text (spec 022)."""

import os
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

from auditor.checker import check
from auditor.findings import ScanResult
from auditor.html_report import CONTENT_SECURITY_POLICY, render_html
from auditor.reporting import summary_lines
from auditor.tools import RepoRoot

from .agent.fakes import LOANS, loans_finding

SNAPSHOT = Path(__file__).parent / "snapshots" / "report.html"


def scan_result(root: RepoRoot, findings: list[dict[str, object]]) -> ScanResult:
    """A completed ScanResult whose check is the real checker's verdict on `findings`."""
    return ScanResult.model_validate(
        {
            "status": "completed",
            "model": "claude-haiku-5-5",
            "effort": "medium",
            "turns": 10,
            "duration_s": 18.0,
            "usage": {"input_tokens": 1_000, "output_tokens": 3_897, "cache_read_tokens": 27_609},
            "estimated_cost_usd": 0.005,
            "tool_calls": {"list_files": 1, "read_file": 6, "report_findings": 1},
            "tool_errors": 0,
            "report_rejections": 0,
            "check": check(root, findings).model_dump(),
            "started_at": "2026-12-15T21:28:00Z",
            "checker_feedback": True,
        }
    )


def page(result: ScanResult, root: RepoRoot | None) -> str:
    return render_html(result, root, summary_lines(result))


LOANS_ROOT = RepoRoot(LOANS.repo)
# B01 lending.py:81 medium bug, B04 members.py:41 high security, B03 catalogue.py:27-28 high.
FINDINGS = [loans_finding(0), loans_finding(3), loans_finding(2)]
DROPPED: list[dict[str, object]] = [
    loans_finding(1, evidence="this text is not in the file"),
    {"file": "x.py"},
]


class Structure(HTMLParser):
    """Every element and attribute in a page, as a browser's parser would see them."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append((tag, dict(attrs)))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, data: str) -> None:
        self.text.append(data)

    def all(self, tag: str) -> list[dict[str, str | None]]:
        return [attrs for name, attrs in self.tags if name == tag]


def parse(html: str) -> Structure:
    structure = Structure()
    structure.feed(html)
    structure.close()
    return structure


def cards(html: str) -> list[dict[str, str | None]]:
    return [a for a in parse(html).all("article") if "card" in (a.get("class") or "")]


# The findings ----------------------------------------------------------------------------------


def test_cards_come_in_severity_then_file_then_line_order() -> None:
    html = page(scan_result(LOANS_ROOT, FINDINGS), LOANS_ROOT)

    assert [(c["data-severity"], c["data-file"]) for c in cards(html)] == [
        ("high", "loans/catalogue.py"),
        ("high", "loans/members.py"),
        ("medium", "loans/lending.py"),
    ]


def test_each_card_carries_its_findings_details() -> None:
    result = scan_result(
        LOANS_ROOT,
        [loans_finding(0, title="Overdue by one", explanation="Why.", suggested_fix="How.")],
    )
    html = page(result, LOANS_ROOT)

    [card] = cards(html)
    assert (card["data-severity"], card["data-category"]) == ("medium", "bug")
    text = "".join(parse(html).text)
    assert "Overdue by one" in text
    assert "Why." in text
    assert "How." in text
    assert "loans/lending.py:81" in text


def test_the_code_shows_three_lines_either_side_with_the_quote_marked() -> None:
    lines = (LOANS.repo / "loans" / "catalogue.py").read_text(encoding="utf-8").splitlines()
    two_lines = "\n".join(lines[26:28])  # B03's SQL, lines 27-28 of a 40-line file
    finding = loans_finding(2, line=27, evidence=two_lines)
    html = page(scan_result(LOANS_ROOT, [finding]), LOANS_ROOT)

    numbers = re.findall(r'<span class="ln">(\d+)</span>', html)
    assert numbers == [str(n) for n in range(24, 32)]
    marked = re.findall(r'<mark><span class="ln">(\d+)</span>', html)
    assert marked == ["27", "28"]


def test_the_window_is_clipped_at_the_start_of_a_file(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("password = 'hunter2' + suffix\nx = 1\n", encoding="utf-8")
    root = RepoRoot(tmp_path)
    finding = loans_finding(0, file="a.py", line=1, evidence="password = 'hunter2' + suffix")
    html = page(scan_result(root, [finding]), root)

    assert re.findall(r'<span class="ln">(\d+)</span>', html) == ["1", "2"]


def test_an_unreadable_file_shows_the_quote_and_says_so(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("password = 'hunter2' + suffix\n", encoding="utf-8")
    root = RepoRoot(tmp_path)
    finding = loans_finding(0, file="a.py", line=1, evidence="password = 'hunter2' + suffix")
    result = scan_result(root, [finding])
    (tmp_path / "a.py").unlink()

    html = page(result, root)

    text = "".join(parse(html).text)
    assert "password = 'hunter2' + suffix" in text
    assert "couldn't be read" in text


def test_without_a_root_the_quote_is_shown_and_there_are_no_links() -> None:
    html = page(scan_result(LOANS_ROOT, FINDINGS), None)

    assert len(cards(html)) == 3
    assert not any((a.get("href") or "").startswith("vscode:") for a in parse(html).all("a"))


def test_the_link_opens_vs_code_at_the_line(tmp_path: Path) -> None:
    folder = tmp_path / "dir with space" / "naïve"
    folder.mkdir(parents=True)
    (folder / "app.py").write_text("password = 'hunter2' + suffix\n", encoding="utf-8")
    root = RepoRoot(tmp_path)
    finding = loans_finding(
        0, file="dir with space/naïve/app.py", line=1, evidence="password = 'hunter2' + suffix"
    )
    html = page(scan_result(root, [finding]), root)

    [href] = [a["href"] for a in parse(html).all("a") if (a.get("href") or "").startswith("vs")]
    absolute = (root.path / "dir with space" / "naïve" / "app.py").as_posix().lstrip("/")
    assert href == "vscode://file/" + absolute.replace(" ", "%20").replace("ï", "%C3%AF") + ":1"


def test_without_links_the_code_stays_and_the_path_goes() -> None:
    """Spec 023: a page to share holds no absolute path, but still shows the code."""
    result = scan_result(LOANS_ROOT, FINDINGS)
    html = render_html(result, LOANS_ROOT, summary_lines(result), links=False)

    assert len(cards(html)) == 3
    assert not any((a.get("href") or "").startswith("vscode:") for a in parse(html).all("a"))
    absolute = LOANS_ROOT.path
    for spelling in {absolute.as_posix(), str(absolute), absolute.as_posix().lstrip("/")}:
        assert spelling not in html
    assert len(re.findall(r'<pre class="code">', html)) == 3
    assert re.findall(r'<mark><span class="ln">(\d+)</span>', html)  # the quotes are marked
    assert "<code>loans/catalogue.py:27</code>" in html


def test_links_are_on_by_default() -> None:
    html = page(scan_result(LOANS_ROOT, FINDINGS), LOANS_ROOT)
    links = [a["href"] for a in parse(html).all("a") if (a.get("href") or "").startswith("vs")]
    assert len(links) == 3


def test_no_findings_kept_says_so() -> None:
    html = page(scan_result(LOANS_ROOT, []), LOANS_ROOT)
    assert cards(html) == []
    assert "No findings kept." in "".join(parse(html).text)


# Dropped findings ------------------------------------------------------------------------------


def test_dropped_findings_are_listed_with_the_reason() -> None:
    html = page(scan_result(LOANS_ROOT, [*FINDINGS, *DROPPED]), LOANS_ROOT)
    structure = parse(html)
    text = "".join(structure.text)

    assert "Dropped by the checker (2)" in text
    assert "evidence_not_found" in text
    assert "invalid finding" in text
    assert "invalid" in text
    [details] = [d for d in structure.all("details") if d.get("id") == "dropped"]
    assert "open" in details


# Filters ---------------------------------------------------------------------------------------


def test_each_filter_names_a_value_that_occurs() -> None:
    html = page(scan_result(LOANS_ROOT, FINDINGS), LOANS_ROOT)
    structure = parse(html)
    boxes = [i for i in structure.all("input") if i.get("data-filter")]

    severities = {i["value"] for i in boxes if i["data-filter"] == "severity"}
    categories = {i["value"] for i in boxes if i["data-filter"] == "category"}
    assert severities == {c["data-severity"] for c in cards(html)} == {"high", "medium"}
    assert categories == {c["data-category"] for c in cards(html)} == {"security", "bug"}
    assert all("checked" in i for i in boxes)


def test_without_javascript_every_finding_shows_and_the_filters_hide() -> None:
    html = page(scan_result(LOANS_ROOT, FINDINGS), LOANS_ROOT)
    structure = parse(html)

    assert not any("hidden" in c for c in cards(html))
    [filters] = [s for s in structure.all("section") if s.get("id") == "filters"]
    assert "hidden" in filters


# Untrusted text stays text ---------------------------------------------------------------------

HOSTILE_LINE = """x = "<script>alert(1)</script></pre></code>&amp; ' javascript:alert(2)" """


@pytest.fixture
def hostile(tmp_path: Path) -> tuple[ScanResult, RepoRoot]:
    (tmp_path / "evil.py").write_text(f"ok = 1\n{HOSTILE_LINE}\nok = 2\n", encoding="utf-8")
    root = RepoRoot(tmp_path)
    kept = loans_finding(
        0,
        file="evil.py",
        line=2,
        title="<script>alert('title')</script>\"' onmouseover=alert(3) x=\"",
        evidence=HOSTILE_LINE.strip(),
        explanation="<img src=x onerror=alert(4)> </article><a href='javascript:alert(5)'>x</a>",
        suggested_fix='<a href="https://evil.example/">click</a> & <style>*{}</style>',
    )
    dropped = loans_finding(
        1, title="</td><script>alert(6)</script>", evidence="<iframe src=//evil.example>"
    )
    return scan_result(root, [kept, dropped]), root


def test_hostile_text_adds_no_elements_attributes_or_links(
    hostile: tuple[ScanResult, RepoRoot],
) -> None:
    result, root = hostile
    assert len(result.check.kept) == 1
    structure = parse(page(result, root))

    assert len(structure.all("script")) == 1
    assert len(structure.all("style")) == 1
    for banned in ("img", "iframe", "object", "embed", "link", "base", "form"):
        assert structure.all(banned) == [], banned
    for tag, attrs in structure.tags:
        for name in attrs:
            assert not name.startswith("on"), (tag, name)
            assert name not in ("src", "srcset", "style", "formaction"), (tag, name)
    for attrs in structure.all("a"):
        href = attrs.get("href") or ""
        assert href.startswith(("#", "vscode://file/")), href
    assert len(cards(page(result, root))) == 1


def test_hostile_text_survives_as_text(hostile: tuple[ScanResult, RepoRoot]) -> None:
    result, root = hostile
    text = "".join(parse(page(result, root)).text)

    assert "<script>alert('title')</script>" in text
    assert "<img src=x onerror=alert(4)>" in text
    assert HOSTILE_LINE.strip() in text
    assert "</td><script>alert(6)</script>" in text


def test_the_page_fetches_nothing() -> None:
    html = page(scan_result(LOANS_ROOT, FINDINGS), LOANS_ROOT)
    structure = parse(html)

    [csp] = [m for m in structure.all("meta") if m.get("http-equiv") == "Content-Security-Policy"]
    assert csp["content"] == CONTENT_SECURITY_POLICY
    assert CONTENT_SECURITY_POLICY.startswith("default-src 'none';")
    assert "unsafe-inline" not in CONTENT_SECURITY_POLICY
    assert not any("src" in attrs for _, attrs in structure.tags)
    assert "@import" not in html
    assert "url(" not in html
    assert "innerHTML" not in html


def test_the_policy_hashes_match_the_inline_script_and_style() -> None:
    """A browser runs the page's own script and style only if their hashes are in the policy."""
    import base64
    import hashlib

    html = page(scan_result(LOANS_ROOT, FINDINGS), LOANS_ROOT)
    for tag in ("script", "style"):
        [body] = re.findall(rf"<{tag}>(.*?)</{tag}>", html, flags=re.DOTALL)
        digest = base64.b64encode(hashlib.sha256(body.encode("utf-8")).digest()).decode()
        assert f"'sha256-{digest}'" in CONTENT_SECURITY_POLICY, tag


# Snapshot --------------------------------------------------------------------------------------


BANNER = (
    "<p><strong>Test snapshot.</strong> The links hold a &lt;root&gt; placeholder and won't "
    "open. A real report is in a scanned repo's <code>.auditor/runs/</code>.</p>"
)
TITLE_MARK = "TEST SNAPSHOT: "


def as_snapshot(html: str) -> str:
    """The pinned copy of a page (spec 026): `<root>` for the local path, and a banner and a
    marked title so nobody mistakes it for a real report. Each place it rewrites must occur
    exactly once, so a change to the page's skeleton fails here rather than losing the banner."""
    for marker in ("<body>\n", "<title>"):
        assert html.count(marker) == 1, marker
    html = html.replace(LOANS_ROOT.path.as_posix().lstrip("/"), "<root>")
    html = html.replace("<body>\n", f"<body>\n{BANNER}\n")
    return html.replace("<title>", f"<title>{TITLE_MARK}")


def test_the_snapshot_rewrite_needs_its_markers() -> None:
    with pytest.raises(AssertionError, match="<body>"):
        as_snapshot("<title>x</title><body>no newline</body>")
    with pytest.raises(AssertionError, match="<title>"):
        as_snapshot("<title>a</title><title>b</title><body>\n</body>")


def test_a_real_page_has_no_banner() -> None:
    html = page(scan_result(LOANS_ROOT, FINDINGS), LOANS_ROOT)
    assert "Test snapshot" not in html
    assert TITLE_MARK not in html


def test_the_snapshot_says_it_is_a_test_page() -> None:
    text = SNAPSHOT.read_text(encoding="utf-8")
    assert f"<body>\n{BANNER}\n" in text
    assert f"<title>{TITLE_MARK}Auditor: repo</title>" in text


def test_matches_the_snapshot() -> None:
    result = scan_result(LOANS_ROOT, [*FINDINGS, *DROPPED])
    html = as_snapshot(page(result, LOANS_ROOT))
    if os.environ.get("UPDATE_SNAPSHOTS"):
        SNAPSHOT.write_text(html, encoding="utf-8", newline="\n")
        pytest.skip("snapshot updated")
    assert html == SNAPSHOT.read_text(encoding="utf-8")
