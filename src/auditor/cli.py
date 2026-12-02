"""The `auditor` command-line interface."""

import json
from pathlib import Path
from typing import Annotated, NoReturn, cast

import typer

from auditor import __version__
from auditor.checker import check
from auditor.findings import CheckResult
from auditor.tools import RepoRoot, ToolError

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
