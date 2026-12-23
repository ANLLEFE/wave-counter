from contextlib import closing
from pathlib import Path
from sqlite3 import connect
from unittest import TestCase

import pytest


def test_sqlite_wal_transaction_rollback(tmp_path: Path) -> None:
    checks = TestCase()
    with closing(connect(tmp_path / "tooling.sqlite3")) as connection:
        checks.assertEqual(connection.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
        connection.execute("CREATE TABLE fixture (value INTEGER NOT NULL)")

        with pytest.raises(RuntimeError, match="rollback fixture"), connection:
            connection.execute("INSERT INTO fixture VALUES (1)")
            raise RuntimeError("rollback fixture")

        checks.assertEqual(connection.execute("SELECT COUNT(*) FROM fixture").fetchone(), (0,))
