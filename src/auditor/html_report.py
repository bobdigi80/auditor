"""report.html: one self-contained page per scan (spec 022, ADR-024).

Everything that comes from the model or the scanned repo is untrusted (ADR-019), so it reaches
the page only through `_e`, which escapes it for both text and attributes. The only URLs are
`#` anchors and VS Code links built from the root and the checker's verified path. The page's
one script and one style are fixed module constants, allowed by hash in a Content-Security-
Policy that allows nothing else, so even a missed escape couldn't run or load anything.
"""

import base64
import hashlib
import html
from collections import Counter
from collections.abc import Sequence
from urllib.parse import quote

from auditor.findings import DroppedFinding, ScanResult, VerifiedFinding, by_severity
from auditor.tools import RepoRoot, ToolError
from auditor.tools.files import load_text_lines, split_lines

CONTEXT_LINES = 3
"""Lines of code shown before the matched line and after the quote's last line."""

STYLE = """
:root { color-scheme: light dark; --fg: #1d1d1f; --muted: #5f6368; --bg: #ffffff;
  --panel: #f6f7f9; --line: #d9dce1; --mark: #fff3bf; --high: #b3261e; --medium: #a15c00;
  --low: #3b6ea8; --link: #0b57d0; }
@media (prefers-color-scheme: dark) { :root { --fg: #e8eaed; --muted: #9aa0a6;
  --bg: #16181c; --panel: #1f2228; --line: #343841; --mark: #4a3f12; --high: #f28b82;
  --medium: #fdd663; --low: #8ab4f8; --link: #8ab4f8; } }
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body { margin: 0 auto; max-width: 64rem; padding: 1.5rem; background: var(--bg);
  color: var(--fg); font: 15px/1.5 system-ui, sans-serif; }
h1 { font-size: 1.5rem; margin: 0 0 .5rem; }
h2 { font-size: 1.15rem; margin: 2rem 0 .75rem; }
h3 { font-size: 1rem; margin: 0 0 .4rem; }
a { color: var(--link); }
.facts { margin: 0; padding: 0; list-style: none; color: var(--muted); font-size: .9rem; }
.filters { display: flex; flex-wrap: wrap; gap: 1rem; align-items: flex-start;
  margin-top: 1.25rem; padding: .75rem 1rem; background: var(--panel); border-radius: 8px; }
.filters fieldset { border: 0; margin: 0; padding: 0; }
.filters legend { font-weight: 600; font-size: .85rem; padding: 0; }
.filters label { margin-right: .75rem; white-space: nowrap; }
.filters p { margin: 0; align-self: center; color: var(--muted); }
.card { border: 1px solid var(--line); border-left: 4px solid var(--low); border-radius: 8px;
  padding: 1rem; margin: 0 0 1rem; }
.card.sev-high { border-left-color: var(--high); }
.card.sev-medium { border-left-color: var(--medium); }
.meta { margin: 0 0 .6rem; font-size: .9rem; }
.badge { display: inline-block; padding: 0 .45rem; border-radius: 4px; font-size: .8rem;
  font-weight: 600; background: var(--panel); border: 1px solid var(--line); }
.badge.high { color: var(--high); }
.badge.medium { color: var(--medium); }
.badge.low { color: var(--low); }
pre.code { margin: 0 0 .75rem; padding: .5rem 0; overflow-x: auto; background: var(--panel);
  border-radius: 6px; font: 13px/1.45 ui-monospace, Consolas, monospace; }
pre.code code { display: block; min-width: max-content; }
pre.code .row, pre.code mark { display: block; }
pre.code mark { background: var(--mark); color: inherit; }
.ln { display: inline-block; width: 3.5rem; padding-right: .75rem; text-align: right;
  color: var(--muted); user-select: none; }
.note { color: var(--muted); font-size: .85rem; margin: 0 0 .5rem; }
.fix strong { font-weight: 600; }
details { margin: 1.5rem 0; }
summary { font-weight: 600; cursor: pointer; }
table { width: 100%; border-collapse: collapse; margin-top: .75rem; font-size: .9rem; }
th, td { text-align: left; vertical-align: top; padding: .35rem .5rem;
  border-bottom: 1px solid var(--line); }
td code, .meta code { font-family: ui-monospace, Consolas, monospace; }
"""

SCRIPT = """
(function () {
  var filters = document.getElementById("filters");
  if (!filters) { return; }
  var boxes = Array.prototype.slice.call(filters.querySelectorAll("input[data-filter]"));
  var cards = Array.prototype.slice.call(document.querySelectorAll("#findings .card"));
  var shown = document.getElementById("shown");
  function update() {
    var on = { severity: {}, category: {} };
    boxes.forEach(function (box) {
      if (box.checked) { on[box.getAttribute("data-filter")][box.value] = true; }
    });
    var count = 0;
    cards.forEach(function (card) {
      var visible = on.severity[card.getAttribute("data-severity")] === true &&
        on.category[card.getAttribute("data-category")] === true;
      card.hidden = !visible;
      if (visible) { count += 1; }
    });
    shown.textContent = count + " of " + cards.length + " shown";
  }
  boxes.forEach(function (box) { box.addEventListener("change", update); });
  filters.hidden = false;
  update();
})();
"""


def _sha256(text: str) -> str:
    return base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode("ascii")


CONTENT_SECURITY_POLICY = (
    "default-src 'none'; "
    f"style-src 'sha256-{_sha256(STYLE)}'; "
    f"script-src 'sha256-{_sha256(SCRIPT)}'; "
    "base-uri 'none'; form-action 'none'"
)
"""Only the page's own style and script, by hash. Nothing is fetched, and nothing injected
would run."""


def _e(text: object) -> str:
    """Escape for HTML text and quoted attribute values alike."""
    return html.escape(str(text), quote=True)


def render_html(
    result: ScanResult, root: RepoRoot | None, summary: Sequence[str], *, links: bool = True
) -> str:
    """The whole page. `summary` is `reporting.summary_lines(result)`, so the page and the
    terminal state the same facts. Without a `root`, cards show the quote alone and no links.
    With `links=False` (spec 023, `--no-links`) cards keep the code but hold no VS Code link,
    so the page holds no absolute path and can be shared."""
    name = root.path.name if root else ""
    kept = by_severity(result.check.kept)
    parts = [
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        f'<meta http-equiv="Content-Security-Policy" content="{_e(CONTENT_SECURITY_POLICY)}">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{_e(f'Auditor: {name}' if name else 'Auditor report')}</title>",
        f"<style>{STYLE}</style>",
        "</head>",
        "<body>",
        "<header>",
        f"<h1>{_e(f'Audit report: {name}' if name else 'Audit report')}</h1>",
        '<ul class="facts">',
        *(f"<li>{_e(line)}</li>" for line in summary),
        "</ul>",
        "</header>",
        "<main>",
        *_filters(kept),
        '<section id="findings">',
        f"<h2>Findings ({len(kept)} kept)</h2>",
        *([_card(item, root, links) for item in kept] or ["<p>No findings kept.</p>"]),
        "</section>",
        *_dropped(result.check.dropped),
        *_run_details(result),
        "</main>",
        f"<script>{SCRIPT}</script>",
        "</body>",
        "</html>",
        "",
    ]
    return "\n".join(parts)


def _filters(kept: Sequence[VerifiedFinding]) -> list[str]:
    """Hidden until the script shows them, so without JavaScript every card simply shows."""
    if not kept:
        return []
    severities = Counter(k.finding.severity.value for k in kept)
    categories = Counter(k.finding.category.value for k in kept)

    def boxes(kind: str, counts: Counter[str], order: Sequence[str]) -> list[str]:
        return [
            f'<label><input type="checkbox" data-filter="{kind}" value="{_e(value)}" checked> '
            f"{_e(value.replace('_', ' ').capitalize())} ({counts[value]})</label>"
            for value in order
        ]

    return [
        '<section id="filters" class="filters" hidden>',
        "<fieldset><legend>Severity</legend>",
        *boxes("severity", severities, [s for s in ("high", "medium", "low") if s in severities]),
        "</fieldset>",
        "<fieldset><legend>Category</legend>",
        *boxes("category", categories, sorted(categories)),
        "</fieldset>",
        '<p id="shown"></p>',
        "</section>",
    ]


def _card(item: VerifiedFinding, root: RepoRoot | None, links: bool) -> str:
    finding = item.finding
    severity = finding.severity.value
    place = f"{item.file}:{item.matched_line}"
    where = (
        f'<a href="{_e(vscode_link(root, item.file, item.matched_line))}">{_e(place)}</a>'
        if root and links
        else f"<code>{_e(place)}</code>"
    )
    return "\n".join(
        [
            f'<article class="card sev-{_e(severity)}" data-severity="{_e(severity)}" '
            f'data-category="{_e(finding.category.value)}" data-file="{_e(item.file)}">',
            f"<h3>{_e(finding.title)}</h3>",
            f'<p class="meta"><span class="badge {_e(severity)}">{_e(severity.upper())}</span> '
            f'<span class="badge">{_e(finding.category.value)}</span> {where}</p>',
            *_code(item, root),
            f"<p>{_e(finding.explanation)}</p>",
            f'<p class="fix"><strong>Fix:</strong> {_e(finding.suggested_fix)}</p>',
            "</article>",
        ]
    )


def _code(item: VerifiedFinding, root: RepoRoot | None) -> list[str]:
    """The code around the quote, read through the same checked read as the checker, with the
    quoted lines marked. If the file can't be read now, the quote alone."""
    quote_lines = _quote_lines(item.finding.evidence)
    first, last = item.matched_line, item.matched_line + len(quote_lines) - 1
    note: list[str] = []
    try:
        if root is None:
            raise ToolError("no repository")
        lines = load_text_lines(root, item.file).lines
        start = max(1, first - CONTEXT_LINES)
        end = min(len(lines), last + CONTEXT_LINES)
        numbered = [(n, lines[n - 1]) for n in range(start, end + 1)]
    except (ToolError, OSError):
        numbered = list(enumerate(quote_lines, first))
        note = [
            '<p class="note">The file couldn\'t be read when this page was made, so this is '
            "the quote as the model gave it.</p>"
        ]
    rows: list[str] = []
    for number, text in numbered:
        row = f'<span class="ln">{number}</span>{_e(text)}'
        marked = first <= number <= last
        rows.append(f"<mark>{row}</mark>" if marked else f'<span class="row">{row}</span>')
    return [*note, f'<pre class="code"><code>{"".join(rows)}</code></pre>']


def _quote_lines(evidence: str) -> list[str]:
    lines = split_lines(evidence)
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return lines or [evidence]


def vscode_link(root: RepoRoot, file: str, line: int) -> str:
    """`vscode://file/<absolute path>:<line>`, from the root and the checker's verified path.
    Model text never reaches it."""
    path = (root.path / file).as_posix().lstrip("/")
    return f"vscode://file/{quote(path, safe='/:')}:{line}"


def _dropped(dropped: Sequence[DroppedFinding]) -> list[str]:
    parts = [
        '<details id="dropped" open>',
        f"<summary>Dropped by the checker ({len(dropped)})</summary>",
    ]
    if not dropped:
        return [*parts, "<p>None: every finding's quote was found in the code.</p>", "</details>"]
    parts += [
        "<p>The checker drops a finding whose quote isn't in the code where it says, and never "
        "repairs one.</p>",
        "<table>",
        "<thead><tr><th>#</th><th>Finding</th><th>Cited</th><th>Reason</th><th>Detail</th>"
        "</tr></thead>",
        "<tbody>",
    ]
    for item in dropped:
        finding = item.finding
        title = finding.title if finding else "invalid finding"
        cited = f"<code>{_e(f'{finding.file}:{finding.line}')}</code>" if finding else "-"
        parts.append(
            f"<tr><td>{item.index}</td><td>{_e(title)}</td><td>{cited}</td>"
            f"<td>{_e(item.reason.value)}</td><td>{_e(item.detail)}</td></tr>"
        )
    return [*parts, "</tbody>", "</table>", "</details>"]


def _run_details(result: ScanResult) -> list[str]:
    calls = ", ".join(f"{name} {count}" for name, count in result.tool_calls.items()) or "none"
    return [
        '<details id="run">',
        "<summary>Run details</summary>",
        '<ul class="facts">',
        f"<li>Tool calls: {_e(calls)}</li>",
        f"<li>Tool errors: {result.tool_errors}; report_findings rejected by the schema: "
        f"{result.report_rejections}</li>",
        f"<li>Started: {_e(result.started_at)}</li>",
        "</ul>",
        "</details>",
    ]
