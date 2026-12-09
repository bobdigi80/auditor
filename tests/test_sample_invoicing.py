"""What's particular to samples/invoicing, the C# sample (spec 007). The checks every sample
shares are in test_samples.py."""

import os
import shutil
import subprocess
from collections import Counter
from pathlib import Path

import pytest

from auditor.evals.answer_key import Difficulty, load_answer_key, sample_paths
from auditor.findings import Category

from .test_samples import text_files

SAMPLE = sample_paths(Path(__file__).resolve().parents[1] / "samples" / "invoicing")
KEY = load_answer_key(SAMPLE.key)

DOTNET_TIMEOUT_S = 300


def test_the_key_has_five_textbook_and_five_subtle_bugs_and_three_decoys() -> None:
    assert (KEY.sample, KEY.language) == ("invoicing", "csharp")
    assert len(KEY.bugs) == 10
    assert Counter(bug.difficulty for bug in KEY.bugs) == {
        Difficulty.TEXTBOOK: 5,
        Difficulty.SUBTLE: 5,
    }
    assert Counter(bug.category for bug in KEY.bugs) == {
        Category.BUG: 4,
        Category.SECURITY: 2,
        Category.ERROR_HANDLING: 2,
        Category.RESOURCE_LEAK: 1,
        Category.TEST_GAP: 1,
    }
    assert len(KEY.decoys) == 3


def test_the_sample_has_lf_line_endings() -> None:
    crlf = [
        p.relative_to(SAMPLE.repo).as_posix()
        for p in text_files(SAMPLE.repo)
        if b"\r" in p.read_bytes()
    ]
    assert crlf == []


def test_the_sample_builds_and_its_own_tests_pass(tmp_path: Path) -> None:
    dotnet = shutil.which("dotnet")
    if dotnet is None:
        if os.environ.get("CI"):
            pytest.fail("dotnet isn't installed; CI must install the .NET SDK (spec 007)")
        pytest.skip("the .NET SDK isn't installed")

    result = subprocess.run(
        [dotnet, "test", "--artifacts-path", str(tmp_path / "artifacts")],
        cwd=SAMPLE.repo,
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
        timeout=DOTNET_TIMEOUT_S,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "failed: 0" in result.stdout, result.stdout
    # The build goes to tmp_path; nothing may land in the scanned repo.
    leftovers = [p for p in SAMPLE.repo.rglob("*") if p.is_dir() and p.name in ("bin", "obj")]
    assert leftovers == []
