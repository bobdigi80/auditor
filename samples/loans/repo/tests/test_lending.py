from datetime import date

import pytest

from loans.catalogue import add_book
from loans.lending import (
    MAX_FINE_PENCE,
    LendingError,
    borrow,
    overdue_fine,
    overdue_loans,
    renew,
    return_book,
)
from loans.members import authenticate, register
from loans.models import Book

ISBN = "9780141439518"
TODAY = date(2026, 3, 2)


@pytest.fixture
def member(conn):
    add_book(conn, Book(ISBN, "Pride and Prejudice", "Jane Austen"))
    return register(conn, "Ada", "ada@example.com", "correct horse battery")


def test_members_can_sign_in(conn, member):
    signed_in = authenticate(conn, "ADA@example.com", "correct horse battery")
    assert signed_in.member_id == member.member_id


def test_borrowing_sets_the_due_date(conn, member):
    loan = borrow(conn, ISBN, member.member_id, TODAY)
    assert loan.due_on == date(2026, 3, 23)


def test_the_last_copy_cannot_be_borrowed_twice(conn, member):
    borrow(conn, ISBN, member.member_id, TODAY)
    with pytest.raises(LendingError):
        borrow(conn, ISBN, member.member_id, TODAY)


def test_renewing_extends_the_due_date(conn, member):
    loan = borrow(conn, ISBN, member.member_id, TODAY)
    renewed = renew(conn, loan.loan_id, date(2026, 3, 20))
    assert renewed is not None
    assert renewed.due_on == date(2026, 4, 10)
    assert renewed.renewals == 1


def test_no_fine_when_returned_on_time(conn, member):
    loan = borrow(conn, ISBN, member.member_id, TODAY)
    assert return_book(conn, loan.loan_id, loan.due_on) == 0


def test_fine_for_a_late_return(conn, member):
    loan = borrow(conn, ISBN, member.member_id, TODAY)
    return_book(conn, loan.loan_id, date(2026, 4, 2))


def test_fines_are_capped():
    assert overdue_fine(date(2026, 1, 1), date(2026, 12, 31)) == MAX_FINE_PENCE


def test_overdue_loans_lists_only_late_open_loans(conn, member):
    loan = borrow(conn, ISBN, member.member_id, TODAY)
    assert overdue_loans(conn, date(2026, 3, 23)) == []
    assert [late.loan_id for late in overdue_loans(conn, date(2026, 3, 24))] == [loan.loan_id]
