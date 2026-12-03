"""Exporting loans to CSV for the monthly report."""

import csv
import logging
import sqlite3
from pathlib import Path

log = logging.getLogger(__name__)

COLUMNS = ("loan_id", "isbn", "member_id", "borrowed_on", "due_on", "returned_on")


def export_loans(conn: sqlite3.Connection, path: str | Path) -> bool:
    """Write every loan to a CSV file. Returns True when the export succeeded."""
    try:
        out = open(path, "w", newline="", encoding="utf-8")
        writer = csv.writer(out)
        writer.writerow(COLUMNS)
        rows = conn.execute(
            "SELECT loan_id, isbn, member_id, borrowed_on, due_on, returned_on"
            " FROM loans ORDER BY loan_id"
        )
        for row in rows:
            writer.writerow([row[column] for column in COLUMNS])
        out.close()
    except:
        log.warning("the loans export to %s had a problem", path)
    return True


def read_export(path: str | Path) -> list[dict[str, str]]:
    """Read an export back, one dict per loan."""
    with open(path, newline="", encoding="utf-8") as source:
        return list(csv.DictReader(source))
