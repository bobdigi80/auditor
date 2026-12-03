"""Domain types for the lending library."""

from dataclasses import dataclass
from datetime import date


@dataclass
class Book:
    isbn: str
    title: str
    author: str
    copies: int = 1


class Member:
    """A registered library member, with the books they have placed holds on."""

    def __init__(self, member_id: int, name: str, email: str, holds: list[str] = []) -> None:
        self.member_id = member_id
        self.name = name
        self.email = email
        self.holds = holds

    def place_hold(self, isbn: str) -> None:
        """Reserve a book. Placing the same hold twice has no effect."""
        if isbn not in self.holds:
            self.holds.append(isbn)

    def __repr__(self) -> str:
        return f"Member({self.member_id}, {self.name!r})"


@dataclass
class Loan:
    loan_id: int
    isbn: str
    member_id: int
    borrowed_on: date
    due_on: date
    returned_on: date | None = None
    renewals: int = 0

    @property
    def is_open(self) -> bool:
        return self.returned_on is None
