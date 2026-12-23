import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest import TestCase

import pytest

from wavecounter.database import MIGRATIONS, Database, DatabaseCode, DatabaseError

CHECK = TestCase()


def test_initial_schema_matches_the_contract_and_bootstraps_disabled_retention(
    tmp_path: Path,
) -> None:
    database = Database(tmp_path / "subdirectory" / "wavecounter.sqlite3", 137)
    database.initialize()
    contract = Path("docs/contracts/database.md").read_text(encoding="utf-8")
    approved_sql = contract.split("```sql\n", 1)[1].split("\n```", 1)[0]
    CHECK.assertEqual((MIGRATIONS / "001_initial_schema.sql").read_text().strip(), approved_sql)
    with database.connection() as connection:
        CHECK.assertEqual(connection.execute("PRAGMA user_version").fetchone(), (3,))
        CHECK.assertEqual(connection.execute("PRAGMA journal_mode").fetchone(), ("wal",))
        CHECK.assertEqual(connection.execute("PRAGMA foreign_keys").fetchone(), (1,))
        CHECK.assertEqual(connection.execute("PRAGMA synchronous").fetchone(), (2,))
        CHECK.assertEqual(connection.execute("PRAGMA busy_timeout").fetchone(), (137,))
        CHECK.assertEqual(connection.execute("PRAGMA foreign_key_check").fetchall(), [])
        CHECK.assertEqual(connection.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
        schema = connection.execute(
            "SELECT name, type FROM sqlite_schema WHERE sql IS NOT NULL"
        ).fetchall()
        CHECK.assertEqual(sum(kind == "table" for _, kind in schema), 15)
        CHECK.assertEqual(sum(kind == "index" for _, kind in schema), 22)
        CHECK.assertEqual(
            connection.execute("SELECT code FROM roles ORDER BY code").fetchall(),
            [
                ("admin",),
                ("operator",),
                ("viewer",),
            ],
        )
        settings = connection.execute(
            "SELECT revision, policy_json, updated_by FROM system_settings"
        ).fetchone()
        CHECK.assertEqual(settings[0], 1)
        CHECK.assertIsNone(settings[2])
        CHECK.assertEqual(
            json.loads(settings[1]),
            {
                "count_event_retention_seconds": None,
                "recording_retention_seconds": None,
            },
        )
    with pytest.raises(sqlite3.ProgrammingError, match="closed database"):
        connection.execute("SELECT 1")


def test_concurrent_fresh_initialization_is_serialized(tmp_path: Path) -> None:
    database = Database(tmp_path / "concurrent.sqlite3", 2000)
    ready = Barrier(4, timeout=5)

    def initialize() -> None:
        ready.wait()
        database.initialize()

    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [executor.submit(initialize) for _ in range(4)]
        for future in futures:
            future.result(timeout=10)
    with database.connection() as connection:
        CHECK.assertEqual(connection.execute("PRAGMA user_version").fetchone(), (3,))
        CHECK.assertEqual(connection.execute("SELECT count(*) FROM roles").fetchone(), (3,))
        CHECK.assertEqual(
            connection.execute("SELECT count(*) FROM system_settings").fetchone(), (1,)
        )


def test_v1_upgrade_and_repeated_initialization_preserve_existing_settings(tmp_path: Path) -> None:
    migrations = tmp_path / "version-one"
    migrations.mkdir()
    schema = MIGRATIONS / "001_initial_schema.sql"
    (migrations / schema.name).write_bytes(schema.read_bytes())
    database = Database(tmp_path / "upgrade.sqlite3", 1000)
    database.initialize(migrations)
    with database.transaction() as connection:
        CHECK.assertEqual(connection.execute("PRAGMA user_version").fetchone(), (1,))
        connection.execute(
            "INSERT INTO system_settings VALUES (1, 7, ?, ?, NULL)",
            ('{"recording_retention_seconds":42}', "2026-01-01T00:00:00.000Z"),
        )

    database.initialize()
    database.initialize()
    with database.connection() as connection:
        CHECK.assertEqual(connection.execute("PRAGMA user_version").fetchone(), (3,))
        CHECK.assertEqual(
            connection.execute("SELECT revision, policy_json FROM system_settings").fetchone(),
            (7, '{"recording_retention_seconds":42}'),
        )


def test_migrations_roll_back_ddl_data_and_version_when_a_later_step_fails(tmp_path: Path) -> None:
    migrations = tmp_path / "migrations"
    migrations.mkdir()
    (migrations / "001_initial.sql").write_text("CREATE TABLE sample (id INTEGER PRIMARY KEY);")
    database = Database(tmp_path / "rollback.sqlite3", 1000)
    database.initialize(migrations)
    with database.transaction() as connection:
        connection.execute("INSERT INTO sample VALUES (1)")
    next_script = migrations / "002_intermediate.sql"
    next_script.write_text("CREATE TABLE later (n INTEGER); INSERT INTO later VALUES (2);")
    (migrations / "003_conflict.sql").write_text("INSERT INTO sample VALUES (1);")

    with pytest.raises(DatabaseError, match="Database operation failed"):
        database.initialize(migrations)
    with database.connection() as connection:
        CHECK.assertEqual(connection.execute("PRAGMA user_version").fetchone(), (1,))
        CHECK.assertEqual(connection.execute("SELECT id FROM sample").fetchall(), [(1,)])
        CHECK.assertIsNone(
            connection.execute("SELECT name FROM sqlite_schema WHERE name='later'").fetchone()
        )


def test_out_of_sequence_migrations_fail_before_opening_a_database(tmp_path: Path) -> None:
    migrations = tmp_path / "migrations"
    migrations.mkdir()
    (migrations / "002_gap.sql").write_text("CREATE TABLE sample (id INTEGER);")
    database = Database(tmp_path / "gap.sqlite3", 1000)
    with pytest.raises(DatabaseError, match="migration versions are invalid"):
        database.initialize(migrations)
    CHECK.assertFalse(database.path.exists())


def test_migration_sql_cannot_commit_outside_the_runner(tmp_path: Path) -> None:
    migrations = tmp_path / "migrations"
    migrations.mkdir()
    (migrations / "001_invalid.sql").write_text(
        "CREATE TABLE sample (id INTEGER); COMMIT; CREATE TABLE partial (id INTEGER);"
    )
    database = Database(tmp_path / "invalid.sqlite3", 1000)
    with pytest.raises(DatabaseError, match="migration SQL is invalid"):
        database.initialize(migrations)
    CHECK.assertFalse(database.path.exists())


@pytest.mark.parametrize(
    ("change", "message"),
    [("PRAGMA user_version=9", "version is unknown"), ("DROP INDEX users_by_role", "schema drift")],
)
def test_unknown_version_or_schema_drift_fails_closed(
    tmp_path: Path, change: str, message: str
) -> None:
    database = Database(tmp_path / "drift.sqlite3", 1000)
    database.initialize()
    with database.transaction() as connection:
        connection.execute(change)
    with pytest.raises(DatabaseError, match=message):
        database.initialize()
    with database.connection() as connection:
        CHECK.assertEqual(connection.execute("SELECT count(*) FROM roles").fetchone(), (3,))


def test_foreign_key_check_constraints_and_transaction_rollback(tmp_path: Path) -> None:
    database = Database(tmp_path / "constraints.sqlite3", 1000)
    database.initialize()
    timestamp = "2026-01-01T00:00:00.000Z"
    device = "11111111-1111-4111-8111-111111111111"
    insert_device = "INSERT INTO devices(device_id, label, created_at) VALUES (?, ?, ?)"
    with pytest.raises(RuntimeError, match="cancel write"), database.transaction() as connection:
        connection.execute(insert_device, (device, "fixture", timestamp))
        raise RuntimeError("cancel write")
    with database.connection() as connection:
        CHECK.assertEqual(connection.execute("SELECT count(*) FROM devices").fetchone(), (0,))
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
            connection.execute(
                "INSERT INTO device_heartbeats VALUES (?, ?, ?, ?)",
                (device, device, timestamp, timestamp),
            )
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            connection.execute(insert_device, (device, "", timestamp))
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            connection.execute("UPDATE system_settings SET policy_json = 'malformed'")


def test_busy_writer_returns_a_safe_error_and_recovers(tmp_path: Path) -> None:
    database = Database(tmp_path / "busy.sqlite3", 20)
    database.initialize()
    with database.transaction():
        with pytest.raises(DatabaseError) as failure, database.transaction():
            pass
        CHECK.assertEqual(failure.value.code, DatabaseCode.BUSY)
    with database.transaction() as connection:
        CHECK.assertEqual(connection.execute("SELECT count(*) FROM roles").fetchone(), (3,))


def test_invalid_path_and_invalid_file_preserve_existing_storage(tmp_path: Path) -> None:
    path = tmp_path / "private-path.sqlite3"
    path.mkdir()
    with pytest.raises(DatabaseError) as failure:
        Database(path, 1000).initialize()
    CHECK.assertEqual(failure.value.code, DatabaseCode.UNAVAILABLE)
    CHECK.assertNotIn(str(path), str(failure.value))

    file = tmp_path / "existing-file.sqlite3"
    file.write_bytes(b"not a database fixture")
    with pytest.raises(DatabaseError):
        Database(file, 1000).initialize()
    CHECK.assertEqual(file.read_bytes(), b"not a database fixture")
