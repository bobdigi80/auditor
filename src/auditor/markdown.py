"""Markdown that the text inside can't break out of: fences and code spans longer than any run
of backticks they hold. Used by the PR comment (spec 010) and report.md (spec 023). And
`clean_text`, for model text in report.md (023) and report.sarif (024)."""

import re
import unicodedata

_KEPT_CONTROLS = "\n\t"


def clean_text(text: str, *, one_line: bool = False) -> str:
    """Model or repo text with no control (Cc: C0, DEL, C1) or format (Cf: bidi overrides and
    isolates, zero-width characters) characters, so a terminal or viewer can't act on them or
    reorder what it shows. Newlines and tabs stay unless `one_line`.

    Markdown in the text is left as it is (spec 023, Q1)."""
    kept = "".join(char for char in text if char in _KEPT_CONTROLS or not _unprintable(char))
    return " ".join(kept.split()) if one_line else kept


def _unprintable(char: str) -> bool:
    return unicodedata.category(char) in {"Cc", "Cf"}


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
