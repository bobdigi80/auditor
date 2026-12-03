from collections.abc import Iterator
import sqlite3

import pytest

from loans.db import connect


@pytest.fixture
def conn() -> Iterator[sqlite3.Connection]:
    connection = connect()
    yield connection
    connection.close()
