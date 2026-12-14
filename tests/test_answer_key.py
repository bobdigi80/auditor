from pathlib import Path

import pytest

from auditor.evals.answer_key import (
    AnswerKeyError,
    Difficulty,
    load_answer_key,
    sample_paths,
)
from auditor.findings import Category, Severity

BUG = """
[[bug]]
id = "B01"
file = "app/core.py"
lines = [10, 12]
category = "bug"
severity = "high"
anchor = "total = total - 1"
description = "Off by one."
"""

DECOY = """
[[decoy]]
id = "D01"
file = "app/core.py"
lines = [20, 20]
anchor = "except KeyError:"
description = "Expected and handled."
"""

EXTRA = """
[[extra]]
id = "E01"
file = "app/core.py"
lines = [40, 41]
category = "error_handling"
severity = "medium"
anchor = "except ValueError:"
description = "Misses OverflowException."
found_in = "spec 008 runs, decoy D03"
"""

HEADER = 'sample = "demo"\nlanguage = "python"\n'

# Appended straight after BUG, so it belongs to that [[bug]] table (spec 006).
ALSO = 'also = [{ lines = [30, 31], anchor = "return total" }]\n'


def _also_in(file: str, line: int) -> str:
    """An `also` in a named file (spec 018), as a TOML literal string so backslashes stay."""
    return f"also = [{{ file = '{file}', lines = [{line}, {line}], anchor = \"x\" }}]\n"


def _write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "answer_key.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_a_valid_key_loads(tmp_path: Path) -> None:
    key = load_answer_key(_write(tmp_path, HEADER + BUG + DECOY))

    assert key.sample == "demo"
    assert key.language == "python"
    assert len(key.bugs) == 1
    bug = key.bugs[0]
    assert (bug.id, bug.file, bug.lines) == ("B01", "app/core.py", (10, 12))
    assert (bug.category, bug.severity) == (Category.BUG, Severity.HIGH)
    assert (bug.start, bug.end) == (10, 12)
    assert [decoy.id for decoy in key.decoys] == ["D01"]


def test_decoys_are_optional(tmp_path: Path) -> None:
    assert load_answer_key(_write(tmp_path, HEADER + BUG)).decoys == ()


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(HEADER + DECOY, "bug", id="no bugs"),
        pytest.param('language = "python"\n' + BUG, "sample", id="missing sample"),
        pytest.param(
            HEADER + BUG.replace('anchor = "total = total - 1"\n', ""),
            "anchor",
            id="missing anchor",
        ),
        pytest.param(HEADER + BUG + 'extra = "x"\n', "extra", id="unknown field"),
        pytest.param(
            HEADER + BUG.replace('"bug"\nseverity', '"style"\nseverity'),
            "category",
            id="unknown category",
        ),
        pytest.param(
            HEADER + BUG.replace('"bug"\nseverity', '"Bug"\nseverity'),
            "category",
            id="wrong-case category",
        ),
        pytest.param(
            HEADER + BUG.replace("[10, 12]", "[12, 10]"), "start line", id="inverted range"
        ),
        pytest.param(
            HEADER + BUG.replace('"total = total - 1"', '"total = 0\\ntotal -= 1"'),
            "single line",
            id="multi-line anchor",
        ),
        pytest.param(HEADER + BUG.replace("[10, 12]", "[0, 2]"), "lines", id="line zero"),
        pytest.param(HEADER + BUG.replace("[10, 12]", "[10]"), "lines", id="one number"),
        pytest.param(
            HEADER + BUG.replace("[10, 12]", '["10", "12"]'), "lines", id="strings for lines"
        ),
        pytest.param(
            HEADER + BUG + BUG.replace("[10, 12]", "[40, 41]"),
            "duplicate id B01",
            id="duplicate id",
        ),
        pytest.param(HEADER + BUG.replace('"B01"', '"D01"'), "id", id="D prefix on a bug"),
        pytest.param(
            HEADER + BUG + DECOY.replace('"D01"', '"B02"'), "id", id="B prefix on a decoy"
        ),
        pytest.param(
            HEADER + BUG + DECOY.replace("[20, 20]", "[12, 14]"),
            "overlap",
            id="overlapping entries",
        ),
        pytest.param(
            HEADER + BUG.replace('"app/core.py"', '"app\\\\core.py"'),
            "repo-relative",
            id="backslash path",
        ),
        pytest.param(
            HEADER + BUG.replace('"app/core.py"', '"../core.py"'),
            "repo-relative",
            id="escaping path",
        ),
        pytest.param(
            HEADER + BUG.replace('"app/core.py"', '"/app/core.py"'),
            "repo-relative",
            id="absolute path",
        ),
        pytest.param(
            HEADER + BUG.replace('"app/core.py"', '"C:/app/core.py"'),
            "repo-relative",
            id="drive path",
        ),
        pytest.param(HEADER + BUG + DECOY + ALSO, "also", id="also on a decoy"),
        pytest.param(
            HEADER + BUG + ALSO.replace("[30, 31]", "[31, 30]"), "start line", id="inverted also"
        ),
        pytest.param(
            HEADER + BUG + ALSO.replace('"return total"', '"return\\ntotal"'),
            "single line",
            id="multi-line also anchor",
        ),
        pytest.param(
            HEADER + BUG + ALSO.replace("[30, 31]", "[11, 13]"),
            "overlap each other",
            id="also overlapping its own range",
        ),
        pytest.param(
            HEADER + BUG + ALSO.replace("[30, 31]", "[20, 21]") + DECOY,
            "overlap",
            id="also overlapping another entry",
        ),
        pytest.param(
            HEADER + BUG + "also = [{ lines = [30, 31] }]\n", "anchor", id="also without anchor"
        ),
        pytest.param(HEADER + BUG + 'difficulty = "hard"\n', "difficulty", id="unknown difficulty"),
        pytest.param(
            HEADER + BUG + 'difficulty = "Subtle"\n', "difficulty", id="wrong-case difficulty"
        ),
        pytest.param(
            HEADER
            + BUG
            + 'difficulty = "subtle"\n'
            + BUG.replace("B01", "B02").replace("[10, 12]", "[40, 40]"),
            "missing on B02",
            id="difficulty on some bugs only",
        ),
        pytest.param(
            HEADER + BUG + EXTRA.replace('"E01"', '"D02"'), "id", id="D prefix on an extra"
        ),
        pytest.param(
            HEADER + BUG + EXTRA.replace("[40, 41]", "[12, 13]"),
            "overlap",
            id="extra overlapping a bug",
        ),
        pytest.param(
            HEADER + BUG + DECOY + EXTRA.replace("[40, 41]", "[20, 20]"),
            "overlap",
            id="extra overlapping a decoy",
        ),
        pytest.param(
            HEADER + BUG + EXTRA + EXTRA.replace("[40, 41]", "[60, 60]"),
            "duplicate id E01",
            id="duplicate extra id",
        ),
        pytest.param(
            HEADER + BUG + EXTRA.replace('found_in = "spec 008 runs, decoy D03"\n', ""),
            "found_in",
            id="extra without found_in",
        ),
        pytest.param(
            HEADER + BUG + EXTRA.replace('severity = "medium"\n', ""),
            "severity",
            id="extra without severity",
        ),
        pytest.param(
            HEADER + BUG + EXTRA + 'also = [{ lines = [41, 42], anchor = "x" }]\n',
            "E01's `also` ranges overlap",
            id="extra's also overlapping its own range",
        ),
        pytest.param(
            HEADER + BUG + EXTRA + 'also = [{ lines = [11, 11], anchor = "x" }]\n',
            "B01 and E01 overlap in app/core.py",
            id="extra's also overlapping a bug",
        ),
        pytest.param(
            HEADER + BUG + EXTRA + _also_in("app/core.py", 12),
            "B01 and E01 overlap in app/core.py",
            id="extra's also naming its own file, overlapping a bug",
        ),
        pytest.param(
            HEADER + BUG + DECOY + _also_in("app/other.py", 5),
            "also",
            id="also with a file on a decoy",
        ),
        *(
            pytest.param(
                HEADER + BUG + EXTRA + _also_in(path, 5),
                "must be a repo-relative path",
                id=f"also file {path}",
            )
            for path in ("../outside.py", r"app\other.py", "/abs/other.py", "C:/other.py")
        ),
        pytest.param(
            HEADER + BUG + EXTRA + 'difficulty = "subtle"\n',
            "difficulty",
            id="difficulty on an extra",
        ),
    ],
)
def test_invalid_keys_are_rejected(tmp_path: Path, text: str, expected: str) -> None:
    with pytest.raises(AnswerKeyError, match="isn't a valid answer key") as err:
        load_answer_key(_write(tmp_path, text))
    assert expected in str(err.value)


def test_extras_are_optional(tmp_path: Path) -> None:
    assert load_answer_key(_write(tmp_path, HEADER + BUG + DECOY)).extras == ()


def test_an_extra_loads(tmp_path: Path) -> None:
    key = load_answer_key(_write(tmp_path, HEADER + BUG + DECOY + EXTRA))

    extra = key.extras[0]
    assert (extra.id, extra.file, extra.lines) == ("E01", "app/core.py", (40, 41))
    assert (extra.category, extra.severity) == (Category.ERROR_HANDLING, Severity.MEDIUM)
    assert extra.found_in == "spec 008 runs, decoy D03"
    assert [p.lines for p in extra.locations] == [(40, 41)]


def test_an_extra_may_have_also_locations(tmp_path: Path) -> None:
    extra = load_answer_key(_write(tmp_path, HEADER + BUG + EXTRA + ALSO)).extras[0]

    assert [(p.file, p.lines) for p in extra.locations] == [
        ("app/core.py", (40, 41)),
        ("app/core.py", (30, 31)),
    ]
    assert extra.also[0].file is None  # left out: the entry's own file


def test_an_also_may_be_in_another_file(tmp_path: Path) -> None:
    """The same lines as B01, but in another file: no overlap (spec 018)."""
    key = load_answer_key(_write(tmp_path, HEADER + BUG + EXTRA + _also_in("app/other.py", 10)))

    assert [(p.file, p.lines, p.anchor) for p in key.extras[0].locations] == [
        ("app/core.py", (40, 41), "except ValueError:"),
        ("app/other.py", (10, 10), "x"),
    ]


def test_a_bugs_also_may_be_in_another_file(tmp_path: Path) -> None:
    bug = load_answer_key(_write(tmp_path, HEADER + BUG + _also_in("app/other.py", 10))).bugs[0]

    assert [(p.file, p.lines) for p in bug.locations] == [
        ("app/core.py", (10, 12)),
        ("app/other.py", (10, 10)),
    ]


def test_a_bug_may_have_also_locations(tmp_path: Path) -> None:
    bug = load_answer_key(_write(tmp_path, HEADER + BUG + ALSO)).bugs[0]

    assert [place.lines for place in bug.locations] == [(10, 12), (30, 31)]
    assert bug.also[0].anchor == "return total"


def test_difficulty_is_optional(tmp_path: Path) -> None:
    key = load_answer_key(_write(tmp_path, HEADER + BUG))

    assert key.bugs[0].difficulty is None
    assert key.difficulties == ()


def test_a_key_may_mark_every_bug_with_a_difficulty(tmp_path: Path) -> None:
    second = BUG.replace("B01", "B02").replace("[10, 12]", "[40, 40]")
    text = HEADER + BUG + 'difficulty = "subtle"\n' + second + 'difficulty = "textbook"\n'
    key = load_answer_key(_write(tmp_path, text))

    assert [bug.difficulty for bug in key.bugs] == [Difficulty.SUBTLE, Difficulty.TEXTBOOK]
    assert key.difficulties == (Difficulty.TEXTBOOK, Difficulty.SUBTLE)  # enum order


def test_entries_without_also_have_one_location(tmp_path: Path) -> None:
    key = load_answer_key(_write(tmp_path, HEADER + BUG + DECOY))

    assert [p.lines for p in key.bugs[0].locations] == [(10, 12)]
    assert [p.lines for p in key.decoys[0].locations] == [(20, 20)]


def test_entries_in_different_files_may_share_lines(tmp_path: Path) -> None:
    other_file = DECOY.replace('"app/core.py"', '"app/other.py"').replace("[20, 20]", "[10, 12]")
    assert len(load_answer_key(_write(tmp_path, HEADER + BUG + other_file)).decoys) == 1


def test_malformed_toml_is_an_answer_key_error(tmp_path: Path) -> None:
    with pytest.raises(AnswerKeyError, match="isn't valid TOML"):
        load_answer_key(_write(tmp_path, "sample = \n"))


def test_a_missing_file_is_an_answer_key_error(tmp_path: Path) -> None:
    with pytest.raises(AnswerKeyError, match=r"can't read answer_key.toml"):
        load_answer_key(tmp_path / "answer_key.toml")


def test_sample_paths_puts_the_key_beside_the_repo(tmp_path: Path) -> None:
    paths = sample_paths(tmp_path / "demo")
    assert paths.repo == tmp_path / "demo" / "repo"
    assert paths.key == tmp_path / "demo" / "answer_key.toml"
    assert paths.key.parent == paths.repo.parent
