"""Markdown that the text inside can't break out of: fences and code spans longer than any run
of backticks they hold. Used by the PR comment (spec 010) and report.md (spec 023)."""

import re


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
