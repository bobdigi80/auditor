"""Run `dotnet test` on a C# sample, its proofs, or anything else (specs 007 and 012)."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

TIMEOUT_S = 300


def dotnet_test(folder: Path, artifacts: Path) -> str:
    """`dotnet test` in `folder`, building into `artifacts` so nothing lands beside the code.
    Skips without the .NET SDK, but fails when CI is set: CI must install it. Returns stdout."""
    dotnet = shutil.which("dotnet")
    if dotnet is None:
        if os.environ.get("CI"):
            pytest.fail("dotnet isn't installed; CI must install the .NET SDK (spec 007)")
        pytest.skip("the .NET SDK isn't installed")

    result = subprocess.run(
        [dotnet, "test", "--artifacts-path", str(artifacts)],
        cwd=folder,
        env={
            **os.environ,
            "DOTNET_CLI_TELEMETRY_OPTOUT": "1",
            "TESTINGPLATFORM_TELEMETRY_OPTOUT": "1",
            "DOTNET_NOLOGO": "1",
        },
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=TIMEOUT_S,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "failed: 0" in result.stdout, result.stdout
    return result.stdout


def build_leftovers(folder: Path) -> list[Path]:
    """Any bin/ or obj/ folder under `folder`: a build that wrote beside the code."""
    return [p for p in folder.rglob("*") if p.is_dir() and p.name in ("bin", "obj")]
