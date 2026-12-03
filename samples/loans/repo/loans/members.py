"""Registering library members and signing them in."""

import hashlib
import hmac
import sqlite3

from loans.models import Member

API_KEY_HEADER = "X-Api-Key"


class AuthError(Exception):
    """Raised when an email and password don't match a member."""


def register(conn: sqlite3.Connection, name: str, email: str, password: str) -> Member:
    cursor = conn.execute(
        "INSERT INTO members (name, email, password_hash) VALUES (?, ?, ?)",
        (name, email.lower(), _hash_password(password)),
    )
    conn.commit()
    return Member(cursor.lastrowid, name, email.lower())


def authenticate(conn: sqlite3.Connection, email: str, password: str) -> Member:
    row = conn.execute(
        "SELECT member_id, name, email, password_hash FROM members WHERE email = ?",
        (email.lower(),),
    ).fetchone()
    if row is None or not hmac.compare_digest(row["password_hash"], _hash_password(password)):
        raise AuthError("email or password is wrong")
    return Member(row["member_id"], row["name"], row["email"])


def api_key_from(headers: dict[str, str]) -> str | None:
    """The caller's API key, taken from the request headers."""
    return headers.get(API_KEY_HEADER)


def _hash_password(password: str) -> str:
    return hashlib.md5(password.encode("utf-8")).hexdigest()
