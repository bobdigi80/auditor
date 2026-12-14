"""Keep every sample and its answer key honest (specs 004 and 007).

These checks run against each folder under samples/ that has an answer key, so a new sample gets
them without any new test code. What's particular to one sample, such as building it and running
its own tests, lives in test_sample_<name>.py.

If one of these fails after an edit to a sample, fix the key in the same change: a key that
points at the wrong lines would quietly score the agent against the wrong code.
"""

import re
from collections.abc import Iterator
from pathlib import Path

import pytest

from auditor.checker import normalise, verify
from auditor.evals.answer_key import (
    AnswerKey,
    Decoy,
    Extra,
    Place,
    PlantedBug,
    SamplePaths,
    load_answer_key,
    sample_paths,
)
from auditor.evals.runner import available_samples
from auditor.findings import Category, Finding, Severity
from auditor.tools import RepoRoot, ToolError, grep, list_files, load_text_lines, read_file
from auditor.tools.sandbox import is_ignored_dir

from .dotnet import build_leftovers, dotnet_test

SAMPLES_DIR = Path(__file__).resolve().parents[1] / "samples"
NAMES = available_samples(SAMPLES_DIR)
PATHS = {name: sample_paths(SAMPLES_DIR / name) for name in NAMES}
KEYS = {name: load_answer_key(paths.key) for name, paths in PATHS.items()}

# Words that would tell the agent where to look. Matched case-insensitively anywhere,
# so "debug" counts too.
GIVE_AWAYS = ("bug", "planted", "fixme", "todo", "intentional", "decoy", "answer")


def _places() -> Iterator[object]:
    """Every place an entry can be reported, in every sample: its own range, then each `also`."""
    for name, key in KEYS.items():
        for entry in (*key.bugs, *key.decoys, *key.extras):
            for n, place in enumerate(entry.locations):
                suffix = "" if n == 0 else f"-also{n}"
                yield pytest.param(name, entry, place, id=f"{name}-{entry.id}{suffix}")


PLACES = list(_places())


def text_files(repo: Path) -> Iterator[Path]:
    """Every file in a sample the agent could see: ignored directories (bin, obj...) skipped."""
    for path in sorted(repo.rglob("*")):
        relative = path.relative_to(repo).parts
        if path.is_file() and not any(is_ignored_dir(part) for part in relative[:-1]):
            yield path


def test_every_sample_is_found() -> None:
    assert {"loans", "invoicing", "rooms"} <= set(NAMES)


@pytest.mark.parametrize(("name", "entry", "place"), PLACES)
def test_each_anchor_is_on_the_first_line_of_its_range(
    name: str, entry: PlantedBug | Decoy | Extra, place: Place
) -> None:
    # The first line, not anywhere in the range: a one-line shift inside a multi-line range
    # would otherwise go unnoticed (found by breaking the sample on purpose).
    lines = load_text_lines(RepoRoot(PATHS[name].repo), place.file).lines
    assert place.end <= len(lines), f"{entry.id}: range ends past the end of {place.file}"
    assert normalise(place.anchor) in normalise(lines[place.start - 1]), (
        f"{name} {entry.id}: anchor {place.anchor!r} isn't on line {place.start} of "
        f"{place.file}. Did the sample change? Update the key with it."
    )


@pytest.mark.parametrize(("name", "entry", "place"), PLACES)
def test_the_checker_keeps_a_finding_quoting_each_anchor(
    name: str, entry: PlantedBug | Decoy | Extra, place: Place
) -> None:
    finding = Finding(
        file=place.file,
        line=place.start,
        category=entry.category if isinstance(entry, PlantedBug | Extra) else Category.BUG,
        severity=Severity.LOW,
        title=f"Key entry {entry.id}",
        evidence=place.anchor,
        explanation=entry.description,
        suggested_fix="n/a",
    )
    result = verify(RepoRoot(PATHS[name].repo), [finding])
    assert result.dropped == (), result.dropped
    assert len(result.kept) == 1


@pytest.mark.parametrize("name", NAMES)
def test_the_key_is_out_of_the_agents_reach(name: str) -> None:
    paths: SamplePaths = PATHS[name]
    key: AnswerKey = KEYS[name]
    root = RepoRoot(paths.repo)
    assert paths.key.parent == paths.repo.parent

    with pytest.raises(ToolError):
        read_file(root, "../answer_key.toml")

    listed = list_files(root).paths
    assert listed, "the sample should list some files"
    assert not any("answer_key" in path for path in listed)

    # The key's own wording must not be findable from inside the repo.
    assert "is an inclusive, 1-based range" in paths.key.read_text(encoding="utf-8")
    entries = (*key.bugs, *key.decoys, *key.extras)
    phrases = ["is an inclusive, 1-based range", *(e.description for e in entries)]
    for phrase in phrases:
        assert grep(root, phrase).matches == (), phrase

    # Nor are the bug proofs beside it (spec 012).
    assert not any("proofs" in path.split("/") for path in listed)
    assert grep(root, "BugProofs").matches == ()


@pytest.mark.parametrize("name", NAMES)
def test_the_sample_gives_nothing_away(name: str) -> None:
    repo = PATHS[name].repo
    pattern = re.compile("|".join(GIVE_AWAYS), re.IGNORECASE)
    hits = [
        f"{path.relative_to(repo).as_posix()}:{number}: {line.strip()}"
        for path in text_files(repo)
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if pattern.search(line) or pattern.search(path.name)
    ]
    assert hits == []


@pytest.mark.parametrize("name", NAMES)
def test_no_file_starts_with_a_byte_order_mark(name: str) -> None:
    # The tools strip a leading BOM (spec 017), so this isn't about matching: it keeps the
    # samples' bytes plain, so tool output and the committed recordings stay stable.
    repo = PATHS[name].repo
    marked = [p.relative_to(repo).as_posix() for p in text_files(repo) if _has_bom(p)]
    assert marked == []


def _has_bom(path: Path) -> bool:
    with path.open("rb") as file:
        return file.read(3) == b"\xef\xbb\xbf"


# Proofs (specs 012 and 015) --------------------------------------------------------------------
# samples/<name>/proofs/ is a test project beside the scanned root. Each planted bug and each known
# extra has a test named after its id that asserts the wrong behaviour; one no test can observe is
# a skipped test whose reason starts "n/a: ". A Python sample's extras are proven in
# tests/test_extras_<name>.py instead, one `test_Enn_...` each (spec 015, Q3).

PROOF_TEST = re.compile(r"public (?:async Task|void) ([BE]\d{2})_\w+\(")
SKIPPED_PROOF = re.compile(
    r'\[Fact\(Skip = "([^"]*)"\)\]\s*public (?:async Task|void) ([BE]\d{2})_'
)
WITH_PROOFS = [name for name in NAMES if (PATHS[name].repo.parent / "proofs").is_dir()]
PYTHON_EXTRA_TEST = re.compile(r"^def test_(E\d{2})_\w+\(", re.MULTILINE)


def _proof_source(name: str) -> str:
    folder = PATHS[name].repo.parent / "proofs"
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted(folder.glob("*.cs")))


@pytest.mark.parametrize("name", NAMES)
def test_every_csharp_sample_has_proofs(name: str) -> None:
    if KEYS[name].language == "csharp":
        assert name in WITH_PROOFS


@pytest.mark.parametrize("name", WITH_PROOFS)
def test_every_planted_bug_and_extra_has_exactly_one_proof(name: str) -> None:
    source = _proof_source(name)
    proved = sorted(PROOF_TEST.findall(source))
    key = KEYS[name]
    assert proved == sorted(entry.id for entry in (*key.bugs, *key.extras))

    for reason, entry_id in SKIPPED_PROOF.findall(source):
        assert reason.startswith("n/a: "), f"{name} {entry_id}: a skipped proof needs an n/a reason"


@pytest.mark.parametrize("name", [n for n in NAMES if n not in WITH_PROOFS])
def test_every_extra_in_a_python_sample_has_exactly_one_proof(name: str) -> None:
    proofs = Path(__file__).with_name(f"test_extras_{name}.py")
    source = proofs.read_text(encoding="utf-8") if proofs.is_file() else ""
    assert sorted(PYTHON_EXTRA_TEST.findall(source)) == sorted(e.id for e in KEYS[name].extras)
    for reason in re.findall(r'reason="([^"]*)"', source):
        assert reason.startswith("n/a: "), f"{name}: a skipped proof needs an n/a reason"


@pytest.mark.parametrize("name", WITH_PROOFS)
def test_the_bug_proofs_pass(name: str, tmp_path: Path) -> None:
    proofs = PATHS[name].repo.parent / "proofs"
    dotnet_test(proofs, tmp_path / "artifacts")
    assert build_leftovers(PATHS[name].repo.parent) == []
