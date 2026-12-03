"""SQLite storage for the lending library."""

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    isbn TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    copies INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS members (
    member_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS loans (
    loan_id INTEGER PRIMARY KEY,
    isbn TEXT NOT NULL REFERENCES books (isbn),
    member_id INTEGER NOT NULL REFERENCES members (member_id),
    borrowed_on TEXT NOT NULL,
    due_on TEXT NOT NULL,
    returned_on TEXT,
    renewals INTEGER NOT NULL DEFAULT 0
);
"""


def connect(path: str | Path = ":memory:") -> sqlite3.Connection:
    """Open the database and bring its schema up to date."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    _add_year_column(conn)
    return conn


def _add_year_column(conn: sqlite3.Connection) -> None:
    """Add `books.year` to databases created before the column existed.

    SQLite has no ADD COLUMN IF NOT EXISTS, so a "duplicate column" error means this
    step has already run on this database. Any other error is a real failure.
    """
    try:
        conn.execute("ALTER TABLE books ADD COLUMN year INTEGER")
    except sqlite3.OperationalError as err:
        if "duplicate column" not in str(err):
            raise
