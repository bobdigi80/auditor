"""Proofs of the known extras in samples/loans (spec 015, Q3).

One test per `[[extra]]` in the key, named `test_Enn_...`, asserting the WRONG behaviour, so it
passes while the defect is there and fails if it's fixed. A defect no test can observe has a
skipped test whose reason starts "n/a: ", as the C# samples' proofs do. A runnable proof imports
the sample in a subprocess, so nothing here puts the sample on the test process's import path.
"""

import pytest


@pytest.mark.skip(
    reason="n/a: a race between two borrow calls on separate connections; a test can't make "
    "the availability check and the insert interleave"
)
def test_E01_two_borrowers_can_both_take_the_last_copy() -> None:
    """borrow() checks _copies_available, then inserts in a separate implicit transaction."""
