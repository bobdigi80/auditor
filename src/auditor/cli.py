"""The `auditor` command-line interface."""

from typing import Annotated

import typer

from auditor import __version__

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
