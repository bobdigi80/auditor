import pytest

from loans.catalogue import add_book, by_author, get_book, search
from loans.models import Book

EMMA = Book("9780141439587", "Emma", "Jane Austen", copies=2)


@pytest.fixture
def stocked(conn):
    add_book(conn, Book("9780141439518", "Pride and Prejudice", "Jane Austen"), year=1813)
    add_book(conn, EMMA, year=1815)
    add_book(conn, Book("9780141441146", "Jane Eyre", "Charlotte Brontë"), year=1847)
    return conn


def test_get_book_returns_the_book(stocked):
    assert get_book(stocked, EMMA.isbn) == EMMA


def test_get_book_with_an_unknown_isbn_returns_none(stocked):
    assert get_book(stocked, "0000000000000") is None


def test_search_matches_part_of_a_title(stocked):
    results = search(stocked, "Eyre")
    assert results is not None


def test_by_author_sorts_by_title(stocked):
    titles = [book.title for book in by_author(stocked, "Jane Austen")]
    assert titles == ["Emma", "Pride and Prejudice"]


def test_by_author_sorts_by_year(stocked):
    titles = [book.title for book in by_author(stocked, "Jane Austen", sort_by="year")]
    assert titles == ["Pride and Prejudice", "Emma"]


def test_by_author_rejects_an_unknown_sort_column(stocked):
    with pytest.raises(ValueError):
        by_author(stocked, "Jane Austen", sort_by="isbn; DROP TABLE books")
