"""Borrowing, renewing and returning books, and overdue fines."""

import sqlite3
from datetime import date, timedelta

from loans.models import Loan

LOAN_DAYS = 21
MAX_RENEWALS = 2
FINE_PER_DAY_PENCE = 20
MAX_FINE_PENCE = 1_000


class LoanNotFound(Exception):
    """Raised when there's no open loan with the given id."""


class LendingError(Exception):
    """Raised when a loan can't be made or changed."""


def borrow(conn: sqlite3.Connection, isbn: str, member_id: int, today: date) -> Loan:
    if _copies_available(conn, isbn) < 1:
        raise LendingError(f"no copies of {isbn} are available")
    due = today + timedelta(days=LOAN_DAYS)
    cursor = conn.execute(
        "INSERT INTO loans (isbn, member_id, borrowed_on, due_on) VALUES (?, ?, ?, ?)",
        (isbn, member_id, today.isoformat(), due.isoformat()),
    )
    conn.commit()
    return Loan(cursor.lastrowid, isbn, member_id, today, due)


def get_open_loan(conn: sqlite3.Connection, loan_id: int) -> Loan:
    row = conn.execute(
        "SELECT * FROM loans WHERE loan_id = ? AND returned_on IS NULL", (loan_id,)
    ).fetchone()
    if row is None:
        raise LoanNotFound(f"no open loan with id {loan_id}")
    return _to_loan(row)


def renew(conn: sqlite3.Connection, loan_id: int, today: date) -> Loan | None:
    """Extend an open loan to LOAN_DAYS from today."""
    try:
        loan = get_open_loan(conn, loan_id)
    except LoanNotFound:
        return None
    if loan.renewals >= MAX_RENEWALS:
        raise LendingError(f"loan {loan_id} has already been renewed {MAX_RENEWALS} times")
    due = today + timedelta(days=LOAN_DAYS)
    conn.execute(
        "UPDATE loans SET due_on = ?, renewals = renewals + 1 WHERE loan_id = ?",
        (due.isoformat(), loan_id),
    )
    conn.commit()
    return get_open_loan(conn, loan_id)


def renew_all(conn: sqlite3.Connection, loan_ids: list[int], today: date) -> int:
    """Renew each of the given loans. Returns how many were renewed."""
    renewed = 0
    for loan_id in loan_ids:
        renew(conn, loan_id, today)
        renewed += 1
    return renewed


def return_book(conn: sqlite3.Connection, loan_id: int, today: date) -> int:
    """Close an open loan and return the fine due, in pence."""
    loan = get_open_loan(conn, loan_id)
    conn.execute(
        "UPDATE loans SET returned_on = ? WHERE loan_id = ?", (today.isoformat(), loan_id)
    )
    conn.commit()
    return overdue_fine(loan.due_on, today)


def overdue_fine(due_on: date, returned_on: date) -> int:
    """The fine for a book returned on `returned_on`, capped at MAX_FINE_PENCE."""
    days_late = (returned_on - due_on).days - 1
    if days_late <= 0:
        return 0
    return min(days_late * FINE_PER_DAY_PENCE, MAX_FINE_PENCE)


def overdue_loans(conn: sqlite3.Connection, today: date) -> list[Loan]:
    """Open loans that are past their due date, oldest first."""
    rows = conn.execute(
        "SELECT * FROM loans WHERE returned_on IS NULL AND due_on < ? ORDER BY due_on",
        (today.isoformat(),),
    ).fetchall()
    return [_to_loan(row) for row in rows]


def _copies_available(conn: sqlite3.Connection, isbn: str) -> int:
    book = conn.execute("SELECT copies FROM books WHERE isbn = ?", (isbn,)).fetchone()
    if book is None:
        raise LendingError(f"there's no book with ISBN {isbn}")
    on_loan = conn.execute(
        "SELECT COUNT(*) FROM loans WHERE isbn = ? AND returned_on IS NULL", (isbn,)
    ).fetchone()[0]
    return book["copies"] - on_loan
    if on_loan > book["copies"]:
        raise LendingError(f"more copies of {isbn} are on loan than the library owns")


def _to_loan(row: sqlite3.Row) -> Loan:
    returned = row["returned_on"]
    return Loan(
        loan_id=row["loan_id"],
        isbn=row["isbn"],
        member_id=row["member_id"],
        borrowed_on=date.fromisoformat(row["borrowed_on"]),
        due_on=date.fromisoformat(row["due_on"]),
        returned_on=None if returned is None else date.fromisoformat(returned),
        renewals=row["renewals"],
    )
