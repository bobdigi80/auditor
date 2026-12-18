"""What's particular to samples/rooms, the implied-rules C# sample (spec 012). The checks every
sample shares, including its bug proofs, are in test_samples.py."""

import re
from collections import Counter
from pathlib import Path

from auditor.evals.answer_key import Difficulty, load_answer_key, sample_paths
from auditor.findings import Category

from .dotnet import build_leftovers, dotnet_test
from .test_samples import text_files

SAMPLE = sample_paths(Path(__file__).resolve().parents[1] / "samples" / "rooms")
KEY = load_answer_key(SAMPLE.key)

# Words that would write a rule down. None may appear in a comment or the README: every rule a
# planted bug breaks must be implied by the code itself (spec 012, Q5).
RULE_WORDS = re.compile(
    r"\b(must|should|always|never|inclusive|exclusive|half-open|utc only)\b", re.IGNORECASE
)
COMMENT = re.compile(r"^\s*//+(.*)$")


def test_the_key_has_three_textbook_and_seven_subtle_bugs_and_three_decoys() -> None:
    assert (KEY.sample, KEY.language) == ("rooms", "csharp")
    assert len(KEY.bugs) == 10
    assert Counter(bug.difficulty for bug in KEY.bugs) == {
        Difficulty.TEXTBOOK: 3,
        Difficulty.SUBTLE: 7,
    }
    assert Counter(bug.category for bug in KEY.bugs) == {
        Category.BUG: 6,
        Category.SECURITY: 1,
        Category.RESOURCE_LEAK: 1,
        Category.ERROR_HANDLING: 1,
        Category.TEST_GAP: 1,
    }
    assert len(KEY.decoys) == 3
    # E01-E04 from spec 015; E05-E07 from spec 031.
    assert [e.id for e in KEY.extras] == ["E01", "E02", "E03", "E04", "E05", "E06", "E07"]


def test_every_subtle_bug_cites_its_evidence_of_intent() -> None:
    # B10 is a test gap: its evidence is the gap itself, so it's exempt.
    missing = [
        bug.id
        for bug in KEY.bugs
        if bug.difficulty is Difficulty.SUBTLE
        and bug.category is not Category.TEST_GAP
        and "intent:" not in bug.description.casefold()
    ]
    assert missing == []


def test_no_rule_is_written_down() -> None:
    written: list[str] = []
    for path in text_files(SAMPLE.repo):
        relative = path.relative_to(SAMPLE.repo).as_posix()
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            text = line if path.suffix == ".md" else _comment(line)
            if text and RULE_WORDS.search(text):
                written.append(f"{relative}:{number}: {line.strip()}")
    assert written == []


def _comment(line: str) -> str:
    match = COMMENT.match(line)
    return match.group(1) if match else ""


def test_the_sample_and_its_proofs_have_lf_line_endings() -> None:
    folder = SAMPLE.repo.parent
    crlf = [p.relative_to(folder).as_posix() for p in text_files(folder) if b"\r" in p.read_bytes()]
    assert crlf == []


def test_the_sample_builds_and_its_own_tests_pass(tmp_path: Path) -> None:
    dotnet_test(SAMPLE.repo, tmp_path / "artifacts")
    assert build_leftovers(SAMPLE.repo) == []
