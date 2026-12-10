"""What's particular to samples/invoicing, the C# sample (spec 007). The checks every sample
shares, including its bug proofs, are in test_samples.py."""

from collections import Counter
from pathlib import Path

from auditor.evals.answer_key import Difficulty, load_answer_key, sample_paths
from auditor.findings import Category

from .dotnet import build_leftovers, dotnet_test
from .test_samples import text_files

SAMPLE = sample_paths(Path(__file__).resolve().parents[1] / "samples" / "invoicing")
KEY = load_answer_key(SAMPLE.key)


def test_the_key_has_five_textbook_and_five_subtle_bugs_two_decoys_and_two_extras() -> None:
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
    # D03 was retired to extra E01 in spec 015: the catch it called correct misses an overflow.
    assert [d.id for d in KEY.decoys] == ["D01", "D02"]
    assert [e.id for e in KEY.extras] == ["E01", "E02"]


def test_the_sample_has_lf_line_endings() -> None:
    crlf = [
        p.relative_to(SAMPLE.repo).as_posix()
        for p in text_files(SAMPLE.repo)
        if b"\r" in p.read_bytes()
    ]
    assert crlf == []


def test_the_sample_builds_and_its_own_tests_pass(tmp_path: Path) -> None:
    dotnet_test(SAMPLE.repo, tmp_path / "artifacts")
    assert build_leftovers(SAMPLE.repo) == []
