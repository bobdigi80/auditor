# Lending library

A small service for a community lending library: a catalogue of books, member sign-in, loans with renewals and overdue fines, and a CSV export of loans for the monthly report. Data is stored in SQLite, and the package uses only the Python standard library.

## Layout

- `loans/models.py`: books, members and loans
- `loans/db.py`: the SQLite connection and schema
- `loans/catalogue.py`: adding and searching books
- `loans/members.py`: registering and signing in members
- `loans/lending.py`: borrowing, renewing and returning books, and fines
- `loans/export.py`: the CSV export

## Run the tests

```
python -m pytest
```
