"""examples/pr-demo, the target of the PR-comment demo (spec 010): clean, and its tests pass."""

import os
import subprocess
import sys
from pathlib import Path

DEMO = Path(__file__).resolve().parents[1] / "examples" / "pr-demo"


def test_the_demos_own_tests_pass() -> None:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
        cwd=DEMO,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "5 passed" in result.stdout


def test_the_workflow_scans_the_demo() -> None:
    workflow = DEMO.parents[1] / ".github" / "workflows" / "audit-pr.yml"
    assert "path: examples/pr-demo" in workflow.read_text(encoding="utf-8")
