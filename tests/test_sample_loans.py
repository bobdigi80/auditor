"""What's particular to samples/loans (spec 004). The checks every sample shares are in
test_samples.py."""

import os
import py_compile
import subprocess
import sys
from pathlib import Path

from auditor.evals.answer_key import Difficulty, load_answer_key, sample_paths
from auditor.findings import Category

SAMPLE = sample_paths(Path(__file__).resolve().parents[1] / "samples" / "loans")
KEY = load_answer_key(SAMPLE.key)


def test_the_key_has_ten_textbook_bugs_across_every_category_and_three_decoys() -> None:
    assert (KEY.sample, KEY.language) == ("loans", "python")
    assert len(KEY.bugs) == 10
    assert {bug.category for bug in KEY.bugs} == set(Category)
    assert {bug.difficulty for bug in KEY.bugs} == {Difficulty.TEXTBOOK}  # spec 007, Q3
    assert len(KEY.decoys) == 3
    assert [e.id for e in KEY.extras] == ["E01"]  # spec 015


def test_the_sample_compiles(tmp_path: Path) -> None:
    sources = sorted(SAMPLE.repo.rglob("*.py"))
    assert len(sources) >= 8
    for index, source in enumerate(sources):
        py_compile.compile(str(source), cfile=str(tmp_path / f"{index}.pyc"), doraise=True)


def test_the_samples_own_tests_pass() -> None:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
        cwd=SAMPLE.repo,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert " passed" in result.stdout
