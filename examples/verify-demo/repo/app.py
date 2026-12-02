"""A tiny app for trying `auditor verify` by hand. Its bugs are deliberate."""

import sqlite3

DB_PASSWORD = "admin123"


def find_user(conn: sqlite3.Connection, name: str):
    query = f"SELECT * FROM users WHERE name = '{name}'"
    return conn.execute(query).fetchone()


def read_config(path: str) -> str:
    f = open(path)
    return f.read()


def parse_port(value: str) -> int:
    try:
        return int(value)
    except:
        return 0
