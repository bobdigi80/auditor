"""The answer key of a sample repo: planted bugs, decoys and known extras (004, 015; ADR-009).

A sample lives at `samples/<name>/`, with the code the agent scans in `repo/` and the key in
`answer_key.toml` beside it. The key is outside the scanned root, so the sandbox (ADR-004) keeps
it out of the agent's reach.
"""

import tomllib
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path, PurePosixPath
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

from auditor.findings import Category, Severity

REPO_DIR = "repo"
KEY_FILE = "answer_key.toml"

LineNumber = Annotated[int, Field(ge=1, strict=True)]
Text = Annotated[str, Field(min_length=1, max_length=1_000)]


class AnswerKeyError(ValueError):
    """The answer key can't be read or isn't valid."""


class Difficulty(StrEnum):
    """How hard a planted bug is meant to be to find (spec 007). Our judgement, made before any
    run: `textbook` bugs look wrong on their own; `subtle` ones only once you know the rules."""

    TEXTBOOK = "textbook"
    SUBTLE = "subtle"


def _repo_relative_posix(value: str) -> str:
    path = PurePosixPath(value)
    if "\\" in value or path.is_absolute() or ".." in path.parts or ":" in value:
        raise ValueError("must be a repo-relative path with / separators")
    return value


RepoPath = Annotated[str, Field(min_length=1, max_length=500), AfterValidator(_repo_relative_posix)]


class _Range(BaseModel):
    """An inclusive line range, pinned by a one-line quote of its first line."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    lines: tuple[LineNumber, LineNumber]
    anchor: Annotated[
        str,
        Field(min_length=1, max_length=500, description="A quote from the range's first line."),
    ]

    @field_validator("anchor")
    @classmethod
    def _one_line(cls, value: str) -> str:
        if "\n" in value or "\r" in value:
            raise ValueError("must be a single line")
        return value

    @field_validator("lines")
    @classmethod
    def _start_not_after_end(cls, value: tuple[int, int]) -> tuple[int, int]:
        if value[0] > value[1]:
            raise ValueError("start line must not be after end line")
        return value

    @property
    def start(self) -> int:
        return self.lines[0]

    @property
    def end(self) -> int:
        return self.lines[1]


class Location(_Range):
    """An `also` place as the key writes it. `file` defaults to the entry's own (spec 018)."""

    file: RepoPath | None = None


class Place(_Range):
    """A place an entry can be reported, with its file always filled in (spec 018)."""

    file: RepoPath


class _Entry(_Range):
    """What every key entry shares: a place in the code, and a quote that pins it."""

    id: str
    file: RepoPath
    description: Text

    @property
    def locations(self) -> tuple[Place, ...]:
        """Every place reporting this entry counts: its own range first, then any `also`."""
        return (Place(file=self.file, lines=self.lines, anchor=self.anchor),)

    def overlap_file(self, other: "_Entry") -> str | None:
        """The file in which one of this entry's places overlaps one of `other`'s, if any."""
        return next(
            (
                mine.file
                for mine in self.locations
                for theirs in other.locations
                if _places_overlap(mine, theirs)
            ),
            None,
        )


def _places_overlap(a: Place, b: Place) -> bool:
    return a.file == b.file and a.start <= b.end and b.start <= a.end


class _Relocatable(_Entry):
    """An entry that may be reported in more than one place: planted bugs and known extras."""

    also: tuple[Location, ...] = ()
    """Other places where reporting this entry is just as correct (spec 006), in the entry's
    own file unless an item names another (spec 018)."""

    @property
    def locations(self) -> tuple[Place, ...]:
        return (
            *super().locations,
            *(
                Place(file=place.file or self.file, lines=place.lines, anchor=place.anchor)
                for place in self.also
            ),
        )

    @model_validator(mode="after")
    def _also_apart(self) -> Self:
        places = self.locations
        for i, first in enumerate(places):
            if any(_places_overlap(first, second) for second in places[i + 1 :]):
                raise ValueError(f"{self.id}'s `also` ranges overlap each other or its own range")
        return self


class PlantedBug(_Relocatable):
    """A bug put into the sample on purpose. The agent should find it."""

    id: Annotated[str, Field(pattern=r"^B\d{2}$")]
    category: Category
    severity: Severity
    difficulty: Difficulty | None = None
    """Optional, but a key marks every bug or none (spec 007)."""


class Decoy(_Entry):
    """Code that looks wrong but isn't. A finding here is a known false positive."""

    id: Annotated[str, Field(pattern=r"^D\d{2}$")]


class Extra(_Relocatable):
    """A real defect that wasn't planted, found after the key was written (spec 015, ADR-017).

    A finding here counts neither for nor against precision, and not towards recall. Every extra
    has a proof that it's real, like a planted bug's (ADR-013)."""

    id: Annotated[str, Field(pattern=r"^E\d{2}$")]
    category: Category
    severity: Severity
    found_in: Text
    """Where it came to light, e.g. "spec 008 runs, unlisted"."""


class AnswerKey(BaseModel):
    """One sample's key. In TOML, `[[bug]]`, `[[decoy]]` and `[[extra]]` tables become `bugs`,
    `decoys` and `extras`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    sample: Annotated[str, Field(min_length=1, max_length=100)]
    language: Annotated[str, Field(min_length=1, max_length=50)]
    bugs: Annotated[tuple[PlantedBug, ...], Field(alias="bug", min_length=1)]
    decoys: Annotated[tuple[Decoy, ...], Field(alias="decoy")] = ()
    extras: Annotated[tuple[Extra, ...], Field(alias="extra")] = ()

    @model_validator(mode="after")
    def _ids_unique_and_entries_apart(self) -> Self:
        entries: list[_Entry] = [*self.bugs, *self.decoys, *self.extras]
        seen: set[str] = set()
        for entry in entries:
            if entry.id in seen:
                raise ValueError(f"duplicate id {entry.id}")
            seen.add(entry.id)
        for i, first in enumerate(entries):
            for second in entries[i + 1 :]:
                if (shared := first.overlap_file(second)) is not None:
                    raise ValueError(
                        f"{first.id} and {second.id} overlap in {shared}; "
                        "a finding must match at most one entry"
                    )
        marked = [bug.id for bug in self.bugs if bug.difficulty is not None]
        if marked and len(marked) != len(self.bugs):
            unmarked = ", ".join(bug.id for bug in self.bugs if bug.difficulty is None)
            raise ValueError(f"difficulty must be on every bug or none; missing on {unmarked}")
        return self

    @property
    def difficulties(self) -> tuple[Difficulty, ...]:
        """The difficulties this key uses, in enum order. Empty if the key doesn't mark them."""
        used = {bug.difficulty for bug in self.bugs}
        return tuple(d for d in Difficulty if d in used)


@dataclass(frozen=True)
class SamplePaths:
    repo: Path
    key: Path


def sample_paths(sample_dir: Path) -> SamplePaths:
    """Where a sample's scanned code and its answer key live."""
    return SamplePaths(repo=sample_dir / REPO_DIR, key=sample_dir / KEY_FILE)


def load_answer_key(path: Path) -> AnswerKey:
    """Read and validate an answer key. Anything invalid is an error, never repaired."""
    try:
        with path.open("rb") as source:
            data = tomllib.load(source)
    except OSError as err:
        raise AnswerKeyError(f"can't read {path.name}: {err.strerror}") from err
    except tomllib.TOMLDecodeError as err:
        raise AnswerKeyError(f"{path.name} isn't valid TOML: {err}") from err
    try:
        return AnswerKey.model_validate(data)
    except ValidationError as err:
        raise AnswerKeyError(f"{path.name} isn't a valid answer key: {err}") from err
