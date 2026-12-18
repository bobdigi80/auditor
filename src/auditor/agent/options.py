"""The scan's settings, and the Agent SDK options that isolate the agent (spec 005).

The agent sees only our four tools and our prompt: no built-in Claude Code tools, none of the
user's settings, CLAUDE.md, hooks or plugins, and no permission prompts.
"""

from dataclasses import dataclass
from typing import Literal

from claude_agent_sdk import ClaudeAgentOptions
from claude_agent_sdk.types import McpSdkServerConfig

from auditor.agent.prompts import SYSTEM_PROMPT
from auditor.agent.tools import SERVER_NAME, TOOL_NAMES, qualified
from auditor.tools import RepoRoot

Effort = Literal["low", "medium", "high"]

MODELS = {
    "haiku": "claude-haiku-5-5",
    "sonnet": "claude-sonnet-5-5",
}
DEFAULT_MODEL_ALIAS = "haiku"
"""What the CLI shows as `--model`'s default (spec 011)."""
DEFAULT_MODEL = MODELS[DEFAULT_MODEL_ALIAS]

CONNECTORS_VARIABLE = "ENABLE_CLAUDEAI_MCP_SERVERS"
"""Set to "false", Claude Code doesn't load the logged-in account's claude.ai connectors."""


def resolve_model(name: str) -> str:
    """`haiku` or `sonnet`, or a full model ID passed through as given."""
    return MODELS.get(name.lower(), name)


@dataclass(frozen=True)
class ScanSettings:
    model: str = DEFAULT_MODEL
    effort: Effort = "high"  # since spec 032 (ADR-027); medium before
    max_turns: int = 40
    max_budget_usd: float = 0.50
    checker_feedback: bool = True
    """Spec 008: the checker answers the first report, once (AuditTools). On by default since
    spec 013 (ADR-015); the CLI reads its default from here."""


def build_options(
    settings: ScanSettings, root: RepoRoot, server: McpSdkServerConfig
) -> ClaudeAgentOptions:
    return ClaudeAgentOptions(
        tools=[],
        mcp_servers={SERVER_NAME: server},
        allowed_tools=[qualified(name) for name in TOOL_NAMES],
        permission_mode="dontAsk",
        setting_sources=[],
        # setting_sources=[] alone still loads the account's claude.ai connectors and lists
        # installed skills (found in the first live run, spec 005 report R1).
        strict_mcp_config=True,
        env={CONNECTORS_VARIABLE: "false"},
        skills=[],
        system_prompt=SYSTEM_PROMPT,
        cwd=root.path,
        model=settings.model,
        effort=settings.effort,
        max_turns=settings.max_turns,
        max_budget_usd=settings.max_budget_usd,
    )
