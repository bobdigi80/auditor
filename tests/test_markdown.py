"""Fences and code spans that the text inside can't close early (spec 010; shared since 023)."""

from auditor.markdown import code_block, code_span


def test_code_block_fence_is_longer_than_any_backtick_run() -> None:
    block = code_block("a ``` b\n````\nc", "python")
    fence = block.split("\n")[0].removesuffix("python")
    assert fence == "`" * 5
    assert block.endswith("\n" + fence)


def test_code_block_uses_at_least_three_backticks() -> None:
    assert code_block("x = 1").startswith("```\n")


def test_code_span_survives_backticks_in_a_file_name() -> None:
    assert code_span("we`ird.py:3") == "`` we`ird.py:3 ``"
    assert code_span("app.py:3") == "`app.py:3`"
