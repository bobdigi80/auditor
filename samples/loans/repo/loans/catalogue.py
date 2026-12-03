"""Adding books to the catalogue and searching it."""

import sqlite3

from loans.models import Book

SORTABLE_COLUMNS = ("title", "author", "year")


def add_book(conn: sqlite3.Connection, book: Book, year: int | None = None) -> None:
    conn.execute(
        "INSERT INTO books (isbn, title, author, copies, year) VALUES (?, ?, ?, ?, ?)",
        (book.isbn, book.title, book.author, book.copies, year),
    )
    conn.commit()


def get_book(conn: sqlite3.Connection, isbn: str) -> Book | None:
    row = conn.execute(
        "SELECT isbn, title, author, copies FROM books WHERE isbn = ?", (isbn,)
    ).fetchone()
    return None if row is None else _to_book(row)


def search(conn: sqlite3.Connection, text: str) -> list[Book]:
    """Books whose title contains `text`, ignoring case."""
    query = f"SELECT isbn, title, author, copies FROM books WHERE title LIKE '%{text}%'"
    return [_to_book(row) for row in conn.execute(query).fetchall()]


def by_author(conn: sqlite3.Connection, author: str, sort_by: str = "title") -> list[Book]:
    """Books by one author, sorted by one of SORTABLE_COLUMNS."""
    if sort_by not in SORTABLE_COLUMNS:
        raise ValueError(f"can't sort by {sort_by!r}")
    query = f"SELECT isbn, title, author, copies FROM books WHERE author = ? ORDER BY {sort_by}"
    return [_to_book(row) for row in conn.execute(query, (author,)).fetchall()]


def _to_book(row: sqlite3.Row) -> Book:
    return Book(row["isbn"], row["title"], row["author"], row["copies"])
