"""Shared fixtures: a small fake repository, and the guard that keeps tests off the real model."""

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any, NoReturn

import claude_agent_sdk
import pytest

import auditor.agent.run
from auditor.tools import RepoRoot

LONG_FILE_LINES = 1_200

REAL_QUERY_CALLED = "A test reached the Claude Agent SDK's real query()"


@pytest.fixture
def anyio_backend() -> str:
    """Async tests (`@pytest.mark.anyio`) run on asyncio, the loop the SDK uses."""
    return "asyncio"


@pytest.fixture(autouse=True)
def no_real_model(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail any test that would start Claude Code or reach the network (ADR-006, spec 005)."""

    def refuse(*args: Any, **kwargs: Any) -> NoReturn:
        pytest.fail(REAL_QUERY_CALLED)

    async def refuse_async(*args: Any, **kwargs: Any) -> AsyncIterator[Any]:
        refuse()
        yield  # pragma: no cover - makes this an async generator, like the real one

    monkeypatch.setattr(claude_agent_sdk, "query", refuse_async)
    monkeypatch.setattr(auditor.agent.run, "sdk_query", refuse_async)
    monkeypatch.setattr(claude_agent_sdk, "ClaudeSDKClient", refuse)


def _write(path: Path, content: str | bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content, encoding="utf-8", newline="\n")


@pytest.fixture
def repo(tmp_path: Path) -> RepoRoot:
    """A repo at tmp_path/repo, with a file just outside it at tmp_path/outside.txt."""
    root = tmp_path / "repo"
    _write(tmp_path / "outside.txt", "secret outside the repo\n")

    _write(root / "README.md", "# Sample\nA sample repo.\n")
    _write(root / "src/app/main.py", "import os\n\n\ndef main():\n    print('hello')\n")
    _write(root / "src/app/util.py", "def add(a, b):\n    return a + b  # TODO check types\n")
    _write(root / "src/Program.cs", "class Program {\n    // TODO: tidy\n}\n")
    _write(root / "lib/Service.cs", "class Service { }\n")
    _write(root / "long.py", "".join(f"line {n}\n" for n in range(1, LONG_FILE_LINES + 1)))
    _write(root / "bad_utf8.txt", b"ok\nbad \xff\xfe byte\n")
    _write(root / "image.png", b"\x89PNG\r\n\x1a\n\x00\x00\x00binary")
    _write(root / "empty.txt", "")

    _write(root / ".git/config", "[core]\n\tTODO = secret-ish\n")
    _write(root / "node_modules/pkg/index.js", "// TODO in a dependency\n")
    _write(root / "bin/Debug/app.txt", "TODO build output\n")
    return RepoRoot(root)


def make_symlink(link: Path, target: Path, *, is_dir: bool = False) -> None:
    """Create a symlink, or skip the test where the OS won't allow it (Windows without
    Developer Mode)."""
    try:
        link.symlink_to(target, target_is_directory=is_dir)
    except OSError as err:
        pytest.skip(f"can't create symlinks here: {err}")


def finding_data(**overrides: object) -> dict[str, object]:
    """A valid finding as the model would send it (a plain dict), with fields overridden."""
    data: dict[str, object] = {
        "file": "src/app.py",
        "line": 20,
        "category": "security",
        "severity": "high",
        "title": "Secret loaded inline",
        "evidence": "password = load_secret('db')",
        "explanation": "The secret name is hard-coded.",
        "suggested_fix": "Read the secret name from configuration.",
    }
    data.update(overrides)
    return data
