from typer.testing import CliRunner

from auditor import __version__
from auditor.cli import app

runner = CliRunner()


def test_version_prints_name_and_version() -> None:
    result = runner.invoke(app, ["--version"])

    assert result.exit_code == 0
    assert result.output.strip() == f"auditor {__version__}"


def test_help_exits_cleanly() -> None:
    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0
    assert "Audit a code repository" in result.output
