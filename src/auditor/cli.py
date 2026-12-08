"""The `auditor` command-line interface."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, NoReturn, cast

import anyio
import typer

from auditor import __version__
from auditor.agent.options import Effort, ScanSettings, resolve_model
from auditor.agent.run import QueryFn, ScanRun, api_key_variables, run_scan, sdk_query_fn
from auditor.checker import check
from auditor.findings import CheckResult, ScanStatus
from auditor.reporting import run_folder, summary_lines, write_run
from auditor.tools import RepoRoot, ToolError

scan_query: QueryFn = sdk_query_fn
"""How `scan` runs the agent. Tests replace it with a fake; nothing else should."""

app = typer.Typer(
    help="Audit a code repository with an AI agent and report findings checked against the code.",
    no_args_is_help=True,
)


def _show_version(value: bool) -> None:
    if value:
        typer.echo(f"auditor {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            callback=_show_version,
            is_eager=True,
            help="Show the version and exit.",
        ),
    ] = False,
) -> None:
    """Audit a code repository with an AI agent and report findings checked against the code."""


@app.command()
def verify(
    repo: Annotated[Path, typer.Argument(help="The repository the findings are about.")],
    findings: Annotated[Path, typer.Argument(help="A JSON file holding a list of findings.")],
    as_json: Annotated[bool, typer.Option("--json", help="Print the full result as JSON.")] = False,
) -> None:
    """Check findings against the code: keep those whose quote is really there."""
    try:
        root = RepoRoot(repo)
    except ToolError as err:
        _fail(f"{err} ({repo})")
    try:
        raw: object = json.loads(findings.read_text(encoding="utf-8"))
    except OSError:
        _fail(f"Couldn't read {findings}.")
    except json.JSONDecodeError as err:
        _fail(f"{findings} isn't valid JSON: {err}")
    if not isinstance(raw, list):
        _fail(f"{findings} must hold a JSON list of findings.")

    result = check(root, cast(list[object], raw))
    if as_json:
        typer.echo(result.model_dump_json(indent=2))
    else:
        for line in _describe(result):
            typer.echo(line)


@app.command()
def scan(
    path: Annotated[Path, typer.Argument(help="The repository to audit.")],
    model: Annotated[str, typer.Option(help="haiku, sonnet, or a full model ID.")] = "haiku",
    effort: Annotated[Effort, typer.Option(help="How hard the model thinks.")] = "medium",
    max_turns: Annotated[int, typer.Option(min=1, help="Stop after this many turns.")] = 40,
    max_budget: Annotated[
        float,
        typer.Option(min=0.01, help="Stop when the SDK's cost estimate (USD) reaches this."),
    ] = 0.50,
    out: Annotated[Path, typer.Option(help="Where run folders are written.")] = Path("runs"),
    as_json: Annotated[bool, typer.Option("--json", help="Print the result as JSON.")] = False,
    allow_api_key: Annotated[
        bool,
        typer.Option(
            "--allow-api-key", help="Run even though an API key is set, and let it be billed."
        ),
    ] = False,
) -> None:
    """Audit a repository with the agent, check its findings, and write a report."""
    try:
        root = RepoRoot(path)
    except ToolError as err:
        _fail(f"{err} ({path})")
    keys = api_key_variables()
    if keys and not allow_api_key:
        _fail(
            f"{', '.join(keys)} is set, so this scan would be billed to it rather than use "
            "your Claude Code login. Unset it, or pass --allow-api-key to run anyway."
        )

    settings = ScanSettings(
        model=resolve_model(model),
        effort=effort,
        max_turns=max_turns,
        max_budget_usd=max_budget,
    )

    def show_tool(name: str, args: dict[str, Any]) -> None:
        detail = args.get("path") or args.get("text") or ""
        if name == "report_findings":
            findings: object = args.get("findings")
            detail = (
                f"{len(cast(list[object], findings))} findings"
                if isinstance(findings, list)
                else ""
            )
        typer.echo(f"  {name} {detail}".rstrip(), err=True)

    started = datetime.now(UTC)
    typer.echo(f"Scanning {root.path.name} with {settings.model}...", err=True)

    async def go() -> ScanRun:
        return await run_scan(root, settings, query=scan_query, on_tool=show_tool)

    run = anyio.run(go)
    folder = run_folder(out, root.path, started)
    write_run(folder, run.result, run.messages)

    result = run.result
    if as_json:
        typer.echo(result.model_dump_json(indent=2))
    else:
        for line in summary_lines(result, folder / "report.md"):
            typer.echo(line)
    if result.status is ScanStatus.ERROR:
        if "model" in result.status_detail.lower():
            typer.echo("If your plan can't use that model, try --model haiku or sonnet.", err=True)
        raise typer.Exit(1)
    if result.status is not ScanStatus.COMPLETED:
        raise typer.Exit(2)


def _describe(result: CheckResult) -> list[str]:
    lines = [
        f"KEPT     {k.file}:{k.matched_line}  {k.finding.category}  {k.finding.title}"
        for k in result.kept
    ]
    lines += [f"DROPPED  #{d.index}  {d.reason}  {d.detail}" for d in result.dropped]
    lines.append(f"{len(result.kept)} kept, {len(result.dropped)} dropped.")
    return lines


def _fail(message: str) -> NoReturn:
    typer.echo(message, err=True)
    raise typer.Exit(1)
