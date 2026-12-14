"""Turn a scan into one pull-request comment (spec 010, ADR-019).

Pure: a `ScanResult` in, Markdown out. No network and no model; the workflow posts the text.

Everything the model wrote is hostile. A scanned repo can talk the model into writing mentions,
links, images, HTML, headings or a code fence that breaks out of its block, and on a public PR
any of those would act on GitHub. `escape_text` makes model text inert, `code_block` keeps a
quote inside its fence, and only findings the checker kept are shown (ADR-005).
"""

import hashlib
import json
import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from pathlib import PurePosixPath
from typing import cast

from auditor.findings import ScanResult, ScanStatus, Severity, VerifiedFinding
from auditor.reporting import feedback_label

MARKER = "<!-- auditor:pr-comment -->"
"""The first line of every comment, so the Action finds its own (spec 019). Model text
can't contain it: `escape_text` entity-escapes `<`, and quotes sit inside fences."""
MAX_COMMENT_CHARS = 60_000
"""GitHub's limit is 65,536; the rest is headroom."""
TITLE_CHARS = 120
"""The schema's own limit (Finding.title); kept here too in case that ever loosens."""
TEXT_CHARS = 1_000
WORD_JOINER = "⁠"
"""Invisible, and breaks GitHub's @mention, #reference and autolink matching."""
ELLIPSIS = "…"

_MARKDOWN = set("\\`*_{}[]()#+-.!|~")
_BIDI = set("؜‎‏‪‫‬‭‮⁦⁧⁨⁩")
_FOOTER_RESERVE = 1_000
_RUN_URL = re.compile(r"https://github\.com/[\w.-]+/[\w.-]+/actions/runs/\d+(/attempts/\d+)?")

_LANGUAGES = {
    ".py": "python",
    ".cs": "csharp",
    ".js": "javascript",
    ".ts": "typescript",
    ".java": "java",
    ".go": "go",
    ".rb": "ruby",
    ".rs": "rust",
    ".sql": "sql",
    ".sh": "bash",
    ".yml": "yaml",
    ".yaml": "yaml",
    ".json": "json",
}

_UNFINISHED = {
    ScanStatus.TURN_CAP: "stopped at its turn limit",
    ScanStatus.BUDGET_CAP: "stopped at its budget limit",
    ScanStatus.ERROR: "ended with an error",
    ScanStatus.NO_REPORT: "ended without a report",
    ScanStatus.REFUSED: "was refused",
}

# Escaping ----------------------------------------------------------------------------------------


def escape_text(text: str, *, limit: int | None = None, one_line: bool = False) -> str:
    """Model text, made inert on GitHub but still readable.

    Paragraphs (blank-line separated) are kept, and each is flattened to one line, so no line
    can become a heading, list, quote, table, setext underline or indented code block.
    """
    text = "".join(c for c in text if _allowed(c))
    if limit is not None and len(text) > limit:
        text = text[: limit - 1].rstrip() + ELLIPSIS
    paragraphs = [" ".join(p.split()) for p in re.split(r"\n\s*\n", text)]
    if one_line:
        paragraphs = [" ".join(p for p in paragraphs if p)]
    return "\n\n".join(_escape_line(p) for p in paragraphs if p)


def _allowed(char: str) -> bool:
    if char in "\n\t ":
        return True
    return char not in _BIDI and unicodedata.category(char) not in {"Cc", "Cf"}


def _escape_line(line: str) -> str:
    out: list[str] = []
    for char in line:
        if char == "&":
            out.append("&amp;")
        elif char == "<":
            out.append("&lt;")
        elif char == ">":
            out.append("&gt;")
        elif char in _MARKDOWN:
            out.append("\\" + char)
        else:
            out.append(char)
        if char in "@#":
            out.append(WORD_JOINER)
    escaped = "".join(out)
    escaped = escaped.replace("://", ":" + WORD_JOINER + "//")
    return re.sub(r"(?i)\bw(ww\\\.)", "w" + WORD_JOINER + r"\1", escaped)


def code_span(text: str) -> str:
    """Inline code that can't be closed early by a backtick inside it."""
    text = " ".join(text.split())
    fence = "`" * (_longest_backtick_run(text) + 1)
    padded = f" {text} " if "`" in text else text
    return f"{fence}{padded}{fence}"


def code_block(text: str, language: str = "") -> str:
    """A fenced block whose fence is longer than any run of backticks inside it."""
    fence = "`" * max(3, _longest_backtick_run(text) + 1)
    return f"{fence}{language}\n{text}\n{fence}"


def _longest_backtick_run(text: str) -> int:
    return max((len(run) for run in re.findall(r"`+", text)), default=0)


# The comment -----------------------------------------------------------------------------------


def _folder(prefix: str) -> PurePosixPath:
    """The scanned folder, normalised: `./a/b/`, `a\\b` and ` a/b ` are all `a/b`; `""` is `.`."""
    return PurePosixPath(prefix.replace("\\", "/").strip())


_SLUG_CHARS = 40


def folder_key(path_prefix: str) -> str:
    """A short name for a scanned folder (spec 020): `""` for the whole repo.

    A readable slug of the path, then the first 8 hex digits of its SHA-256, which keeps apart
    folders whose slugs collide (`a/b`, `a-b`, `a_b`). Only `[A-Za-z0-9-]`, never `--` and never
    a `-` at either end, so it's safe in an HTML comment, a file name and an artefact name."""
    folder = _folder(path_prefix)
    if str(folder) == ".":
        return ""
    path = folder.as_posix()
    slug = re.sub(r"[^A-Za-z0-9]+", "-", path, flags=re.ASCII).strip("-")[:_SLUG_CHARS]
    digest = hashlib.sha256(path.encode("utf-8", "surrogatepass")).hexdigest()[:8]
    return "-".join(part for part in (slug.strip("-"), digest) if part)


def marker_for(path_prefix: str) -> str:
    """The first line of the comment for one scanned folder. The whole repo keeps spec 019's
    `MARKER`, so comments written before spec 020 are still found."""
    key = folder_key(path_prefix)
    return f"<!-- auditor:pr-comment folder={key} -->" if key else MARKER


def scanned_paths(changed: Iterable[str], prefix: str) -> frozenset[str]:
    """The PR's changed files, as paths inside the scanned folder `prefix`."""
    base = _folder(prefix)
    inside: set[str] = set()
    for line in changed:
        path = PurePosixPath(line.strip())
        if not line.strip():
            continue
        if str(base) == ".":
            inside.add(path.as_posix())
        elif path.is_relative_to(base):
            inside.add(path.relative_to(base).as_posix())
    return frozenset(inside)


def render_comment(
    result: ScanResult,
    *,
    changed: Iterable[str] | None = None,
    run_url: str | None = None,
    folder: str = ".",
) -> str:
    """The comment for one scan of `folder`. `changed` lists the PR's changed files as paths
    inside the scanned folder (see `scanned_paths`); without it, every finding is listed plainly.
    """
    findings = sorted(result.check.kept, key=_order)
    split = changed is not None
    in_pr = frozenset(changed or ())
    first = [f for f in findings if not split or f.file in in_pr]
    rest = [f for f in findings if split and f.file not in in_pr]

    header = _header(result, len(findings), len(first) if split else None, _folder(folder))
    lines = [marker_for(folder), *header]
    budget = MAX_COMMENT_CHARS - _FOOTER_RESERVE - _length(lines)
    shown = 0

    if not findings:
        lines += ["", "No verified findings."]
    if first:
        if split:
            lines += ["", "### In files this PR changes"]
        blocks, used = _blocks(first, budget)
        lines += blocks
        budget -= used
        shown += len(blocks)
    if rest and budget > 0:
        noun = "finding" if len(rest) == 1 else "findings"
        blocks, used = _blocks(rest, budget - 200)
        if blocks:
            lines += [
                "",
                "<details>",
                f"<summary>{len(rest)} {noun} elsewhere in the scanned folder</summary>",
                *blocks,
                "",
                "</details>",
            ]
            shown += len(blocks)
    hidden = len(findings) - shown
    if hidden:
        noun = "finding" if hidden == 1 else "findings"
        lines += ["", f"**{hidden} more {noun} not shown;** the run's artefact has them all."]
    lines += _footer(run_url)
    return "\n".join(lines) + "\n"


_SEVERITY_ORDER = {Severity.HIGH: 0, Severity.MEDIUM: 1, Severity.LOW: 2}


def _order(kept: VerifiedFinding) -> tuple[int, str, int]:
    return (_SEVERITY_ORDER[kept.finding.severity], kept.file, kept.matched_line)


def _header(result: ScanResult, total: int, in_pr: int | None, folder: PurePosixPath) -> list[str]:
    noun = "finding" if total == 1 else "findings"
    title = f"## Auditor: {total} verified {noun}"
    if str(folder) != ".":
        title += f" in {code_span(folder.as_posix())}"
    if in_pr is not None:
        title += f" ({in_pr} in files this PR changes)"
    usage = result.usage
    tokens_in = usage.input_tokens + usage.cache_read_tokens + usage.cache_write_tokens
    cost = (
        f"est. cost ${result.estimated_cost_usd:.4f}"
        if result.estimated_cost_usd is not None
        else "cost unknown"
    )
    lines = [
        title,
        "",
        f"{code_span(result.model)}, {escape_text(result.effort)} effort, "
        f"{feedback_label(result.checker_feedback)} · {result.turns} turns · "
        f"{tokens_in:,} tokens in, {usage.output_tokens:,} out · {cost}",
    ]
    if result.status in _UNFINISHED:
        detail = escape_text(result.status_detail, limit=300, one_line=True)
        lines += [
            "",
            f"**This scan {_UNFINISHED[result.status]}.**"
            + (f" {detail}" if detail else "")
            + " The findings below are the ones it reported before stopping.",
        ]
    dropped = len(result.check.dropped)
    if dropped:
        noun = "finding" if dropped == 1 else "findings"
        lines += [
            "",
            f"The checker dropped {dropped} {noun} whose quote it couldn't find at the cited "
            "line, or that weren't valid.",
        ]
    return lines


def _blocks(findings: Sequence[VerifiedFinding], budget: int) -> tuple[list[str], int]:
    """As many rendered findings as fit in `budget` characters, and the characters used."""
    blocks: list[str] = []
    used = 0
    for kept in findings:
        block = _finding(kept)
        if used + len(block) + 1 > budget:
            break
        blocks.append(block)
        used += len(block) + 1
    return blocks, used


def _finding(kept: VerifiedFinding) -> str:
    finding = kept.finding
    language = _LANGUAGES.get(PurePosixPath(kept.file).suffix.lower(), "")
    return "\n".join(
        [
            "",
            f"**{finding.severity}** · {finding.category} · "
            f"{code_span(f'{kept.file}:{kept.matched_line}')}",
            f"**{escape_text(finding.title, limit=TITLE_CHARS, one_line=True)}**",
            "",
            code_block(finding.evidence, language),
            "",
            escape_text(finding.explanation, limit=TEXT_CHARS),
            "",
            "*Fix:* " + escape_text(finding.suggested_fix, limit=TEXT_CHARS),
        ]
    )


def _footer(run_url: str | None) -> list[str]:
    run = f" · [This run]({run_url})" if run_url and _RUN_URL.fullmatch(run_url) else ""
    return [
        "",
        "---",
        "<sub>[Auditor](https://github.com/bobdigi80/auditor) checks every quoted line against "
        "the code before showing it. Findings are a review aid, not a verdict. The cost is the "
        f"SDK's estimate.{run}</sub>",
    ]


def _length(lines: Sequence[str]) -> int:
    return sum(len(line) + 1 for line in lines)


# Finding our own comment (spec 019, ADR-021) ---------------------------------------------------


class CommentListError(ValueError):
    """The text isn't what `gh api --paginate .../comments` prints."""


def parse_comment_pages(text: str) -> list[object]:
    """Every item from `gh api --paginate` output: JSON arrays, one per page, back to back."""
    decoder = json.JSONDecoder()
    items: list[object] = []
    position = 0
    while (position := _skip_space(text, position)) < len(text):
        try:
            page, position = decoder.raw_decode(text, position)
        except json.JSONDecodeError as err:
            raise CommentListError(f"not JSON at character {err.pos}") from None
        if not isinstance(page, list):
            raise CommentListError("a page isn't a JSON array")
        for item in cast(list[object], page):
            if not isinstance(item, dict):
                raise CommentListError("an item isn't a JSON object")
            items.append(cast(object, item))
    return items


def _skip_space(text: str, position: int) -> int:
    while position < len(text) and text[position].isspace():
        position += 1
    return position


def find_own_comment(comments: Iterable[object], author: str, folder: str = ".") -> int | None:
    """The id of the newest comment by `author` whose first line is `folder`'s marker, or None.

    Both checks matter: the marker keeps Auditor off another workflow's comments by the same
    bot, and the author keeps it off anyone else's comment that happens to start with the
    marker. The whole first line must match (spec 020), so one folder's comment can never be
    taken for another's. Malformed items are skipped, never trusted."""
    marker = marker_for(folder)
    best: tuple[str, int] | None = None
    for item in comments:
        if not isinstance(item, Mapping):
            continue
        fields = cast(Mapping[str, object], item)
        id_, user, body = fields.get("id"), fields.get("user"), fields.get("body")
        created = fields.get("created_at", "")
        if type(id_) is not int or not isinstance(body, str) or not isinstance(created, str):
            continue
        if not isinstance(user, Mapping) or cast(Mapping[str, object], user).get("login") != author:
            continue
        first_line = body.split("\n", 1)[0].removesuffix("\r")
        if first_line == marker and (best is None or (created, id_) > best):
            best = (created, id_)
    return best[1] if best is not None else None
