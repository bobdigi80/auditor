"""Keep samples/loans and its answer key honest (spec 004).

If one of these fails after an edit to the sample, fix the key in the same change: a key that
points at the wrong lines would quietly score the agent against the wrong code.
"""

import os
import py_compile
import re
import subprocess
import sys
from pathlib import Path

import pytest

from auditor.checker import normalise, verify
from auditor.evals.answer_key import (
    AnswerKey,
    Decoy,
    Location,
    PlantedBug,
    load_answer_key,
    sample_paths,
)
from auditor.findings import Category, Finding, Severity
from auditor.tools import RepoRoot, ToolError, grep, list_files, load_text_lines, read_file

SAMPLE = sample_paths(Path(__file__).resolve().parents[1] / "samples" / "loans")
KEY = load_answer_key(SAMPLE.key)
ENTRIES = [*KEY.bugs, *KEY.decoys]
# Every place an entry can be reported: its own range, then each `also` range (spec 006).
PLACES = [(entry, place) for entry in ENTRIES for place in entry.locations]
PLACE_IDS = [
    entry.id if n == 0 else f"{entry.id}-also{n}"
    for entry in ENTRIES
    for n in range(len(entry.locations))
]

# Words that would tell the agent where to look. Matched case-insensitively anywhere,
# so "debug" counts too.
GIVE_AWAYS = ("bug", "planted", "fixme", "todo", "intentional", "decoy", "answer")


@pytest.fixture(scope="module")
def root() -> RepoRoot:
    return RepoRoot(SAMPLE.repo)


def test_the_key_has_ten_bugs_across_every_category_and_three_decoys() -> None:
    assert isinstance(KEY, AnswerKey)
    assert (KEY.sample, KEY.language) == ("loans", "python")
    assert len(KEY.bugs) == 10
    assert {bug.category for bug in KEY.bugs} == set(Category)
    assert len(KEY.decoys) == 3


@pytest.mark.parametrize(("entry", "place"), PLACES, ids=PLACE_IDS)
def test_each_anchor_is_on_the_first_line_of_its_range(
    root: RepoRoot, entry: PlantedBug | Decoy, place: Location
) -> None:
    # The first line, not anywhere in the range: a one-line shift inside a multi-line range
    # would otherwise go unnoticed (found by breaking the sample on purpose).
    lines = load_text_lines(root, entry.file).lines
    assert place.end <= len(lines), f"{entry.id}: range ends past the end of {entry.file}"
    assert normalise(place.anchor) in normalise(lines[place.start - 1]), (
        f"{entry.id}: anchor {place.anchor!r} isn't on line {place.start} of {entry.file}. "
        "Did the sample change? Update the key with it."
    )


@pytest.mark.parametrize(("entry", "place"), PLACES, ids=PLACE_IDS)
def test_the_checker_keeps_a_finding_quoting_each_anchor(
    root: RepoRoot, entry: PlantedBug | Decoy, place: Location
) -> None:
    finding = Finding(
        file=entry.file,
        line=place.start,
        category=entry.category if isinstance(entry, PlantedBug) else Category.BUG,
        severity=Severity.LOW,
        title=f"Key entry {entry.id}",
        evidence=place.anchor,
        explanation=entry.description,
        suggested_fix="n/a",
    )
    result = verify(root, [finding])
    assert result.dropped == (), result.dropped
    assert len(result.kept) == 1


def test_the_key_is_out_of_the_agents_reach(root: RepoRoot) -> None:
    key_text = SAMPLE.key.read_text(encoding="utf-8")
    assert SAMPLE.key.parent == SAMPLE.repo.parent

    with pytest.raises(ToolError):
        read_file(root, "../answer_key.toml")

    listed = list_files(root).paths
    assert listed, "the sample should list some files"
    assert not any("answer_key" in path for path in listed)

    # Distinctive phrases from the key must not be findable from inside the repo.
    for phrase in ("is an inclusive, 1-based range", "allow-list first"):
        assert phrase in key_text
        assert grep(root, phrase).matches == (), phrase


def test_the_sample_gives_nothing_away() -> None:
    pattern = re.compile("|".join(GIVE_AWAYS), re.IGNORECASE)
    hits = [
        f"{path.relative_to(SAMPLE.repo).as_posix()}:{number}: {line.strip()}"
        for path in sorted(SAMPLE.repo.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if pattern.search(line) or pattern.search(path.name)
    ]
    assert hits == []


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
