"""The agent sees only our four tools and our prompt (spec 005, isolation table)."""

import re
from pathlib import Path

import pytest

from auditor.agent.options import DEFAULT_MODEL, ScanSettings, build_options, resolve_model
from auditor.agent.prompts import SYSTEM_PROMPT, USER_PROMPT
from auditor.agent.tools import AuditTools
from auditor.tools import RepoRoot

from .fakes import LOANS


def test_options_isolate_the_agent(repo: RepoRoot) -> None:
    settings = ScanSettings(model="claude-test-1", effort="high", max_turns=7, max_budget_usd=0.1)
    options = build_options(settings, repo, AuditTools(repo, checker_feedback=False).server())

    assert options.tools == []
    assert options.setting_sources == []
    assert options.strict_mcp_config is True  # only our MCP server, none from any config
    assert options.env == {"ENABLE_CLAUDEAI_MCP_SERVERS": "false"}  # no claude.ai connectors
    assert options.skills == []  # no installed skills listed (None would mean "CLI default")
    assert options.permission_mode == "dontAsk"
    assert sorted(options.allowed_tools) == [
        "mcp__auditor__grep",
        "mcp__auditor__list_files",
        "mcp__auditor__read_file",
        "mcp__auditor__report_findings",
    ]
    assert options.system_prompt == SYSTEM_PROMPT  # a plain string: no Claude Code preset
    assert options.cwd == repo.path
    assert options.model == "claude-test-1"
    assert options.effort == "high"
    assert options.max_turns == 7
    assert options.max_budget_usd == 0.1


def test_our_tools_are_the_only_mcp_server(repo: RepoRoot) -> None:
    options = build_options(ScanSettings(), repo, AuditTools(repo, checker_feedback=True).server())

    assert isinstance(options.mcp_servers, dict)
    assert list(options.mcp_servers) == ["auditor"]
    server = options.mcp_servers["auditor"]
    assert server.get("type") == "sdk"  # in-process: no separate server running


def test_default_settings() -> None:
    settings = ScanSettings()

    # High effort by default since spec 032 (ADR-027).
    assert (settings.model, settings.effort) == ("claude-haiku-5-5", "high")
    assert (settings.max_turns, settings.max_budget_usd) == (40, 0.50)
    assert settings.checker_feedback is True  # spec 013
    assert DEFAULT_MODEL == "claude-haiku-5-5"


@pytest.mark.parametrize(
    ("name", "model"),
    [
        ("haiku", "claude-haiku-5-5"),
        ("Sonnet", "claude-sonnet-5-5"),
        ("claude-opus-5-5", "claude-opus-5-5"),
    ],
)
def test_resolve_model(name: str, model: str) -> None:
    assert resolve_model(name) == model


# The prompt gives nothing away (spec 004 Q4, spec 005) ----------------------------------------

GIVE_AWAYS = ("sample", "planted", "answer")


def _everything_the_model_is_told(root: RepoRoot) -> list[str]:
    # Both feedback modes: the feedback sentence is something the model is told too.
    tools = [
        t for mode in (False, True) for t in AuditTools(root, checker_feedback=mode).definitions()
    ]
    return [SYSTEM_PROMPT, USER_PROMPT, *(t.description for t in tools)]


@pytest.mark.parametrize("word", GIVE_AWAYS)
def test_the_prompt_and_tools_give_nothing_away(word: str) -> None:
    for text in _everything_the_model_is_told(RepoRoot(LOANS.repo)):
        assert word not in text.lower()


def test_the_prompt_holds_no_path() -> None:
    root = RepoRoot(LOANS.repo)
    for text in _everything_the_model_is_told(root):
        assert not re.search(r"[A-Za-z]:[\\/]|\\\\|(^|\s)/[a-z]", text)
        assert str(root.path) not in text
        assert root.path.parent.name not in text  # "loans"; the folder itself is just "repo"
        assert str(Path.home()) not in text
