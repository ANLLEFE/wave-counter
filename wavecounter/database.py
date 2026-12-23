import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from time import monotonic, sleep

MIGRATIONS = Path(__file__).with_name("migrations")


class DatabaseCode(StrEnum):
    BUSY = "DATABASE_BUSY"
    FULL = "STORAGE_FULL"
    UNAVAILABLE = "SERVICE_UNAVAILABLE"
    INTERNAL = "INTERNAL_ERROR"


class DatabaseError(RuntimeError):
    def __init__(self, code: DatabaseCode, message: str = "Database operation failed.") -> None:
        super().__init__(message)
        self.code = code


def _sqlite_code(error: sqlite3.Error) -> int:
    return getattr(error, "sqlite_errorcode", 0) & 0xFF


def _database_error(error: sqlite3.Error) -> DatabaseError:
    match _sqlite_code(error):
        case sqlite3.SQLITE_BUSY | sqlite3.SQLITE_LOCKED:
            return DatabaseError(DatabaseCode.BUSY, "The database is busy.")
        case sqlite3.SQLITE_FULL:
            return DatabaseError(DatabaseCode.FULL, "Database storage is full.")
        case sqlite3.SQLITE_CANTOPEN | sqlite3.SQLITE_READONLY | sqlite3.SQLITE_IOERR:
            return DatabaseError(DatabaseCode.UNAVAILABLE, "Database storage is unavailable.")
        case _:
            return DatabaseError(DatabaseCode.INTERNAL)


@contextmanager
def write_transaction(connection: sqlite3.Connection) -> Iterator[None]:
    """Take the writer lock before reads and roll back failed statements or commits."""
    connection.execute("BEGIN IMMEDIATE")
    try:
        yield
        connection.execute("COMMIT")
    except BaseException:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        raise


def _migration_scripts(directory: Path) -> tuple[str, ...]:
    files = sorted(directory.glob("*.sql"))
    if not files or any(
        not re.fullmatch(rf"{version:03d}_[a-z0-9_]+\.sql", path.name)
        for version, path in enumerate(files, 1)
    ):
        raise DatabaseError(DatabaseCode.INTERNAL, "Database migration versions are invalid.")
    return tuple(path.read_text(encoding="utf-8") for path in files)


def _schema(connection: sqlite3.Connection) -> list[tuple[str, ...]]:
    return connection.execute(
        "SELECT type, name, tbl_name, sql FROM sqlite_schema "
        "WHERE sql IS NOT NULL AND name NOT GLOB 'sqlite_*' ORDER BY type, name"
    ).fetchall()


def _apply_script(connection: sqlite3.Connection, script: str) -> None:
    def authorize(
        action: int, _: str | None, __: str | None, ___: str | None, ____: str | None
    ) -> int:
        if action in {sqlite3.SQLITE_TRANSACTION, sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH}:
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    connection.set_authorizer(authorize)
    try:
        # autocommit=True permits executescript inside the runner's explicit transaction.
        connection.executescript(script)
    finally:
        connection.set_authorizer(None)


def _expected_schemas(scripts: tuple[str, ...]) -> list[list[tuple[str, ...]]]:
    with closing(sqlite3.connect(":memory:", autocommit=True)) as reference:
        reference.execute("PRAGMA foreign_keys=ON")
        schemas = [_schema(reference)]
        for script in scripts:
            _apply_script(reference, script)
            schemas.append(_schema(reference))
        return schemas


@dataclass(frozen=True, slots=True)
class Database:
    path: Path
    busy_timeout_ms: int

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Open a short-lived connection in the calling thread and always close it."""
        try:
            with closing(
                sqlite3.connect(self.path, timeout=self.busy_timeout_ms / 1000, autocommit=True)
            ) as connection:
                connection.execute("PRAGMA foreign_keys=ON")
                if connection.execute("PRAGMA foreign_keys").fetchone() != (1,):
                    raise DatabaseError(
                        DatabaseCode.INTERNAL, "Foreign key enforcement unavailable."
                    )
                connection.execute("PRAGMA synchronous=FULL")
                yield connection
        except sqlite3.Error as error:
            raise _database_error(error) from None

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Run one unit of write work on its own connection."""
        with self.connection() as connection, write_transaction(connection):
            yield connection

    def _enable_wal(self, connection: sqlite3.Connection) -> None:
        # The first mode switch can contend before SQLite invokes its busy handler.
        deadline = monotonic() + self.busy_timeout_ms / 1000
        connection.execute("PRAGMA busy_timeout=0")
        try:
            while True:
                try:
                    mode = connection.execute("PRAGMA journal_mode=WAL").fetchone()
                except sqlite3.OperationalError as error:
                    remaining = deadline - monotonic()
                    if _sqlite_code(error) not in {sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED} or (
                        remaining <= 0
                    ):
                        raise
                    sleep(min(0.02, remaining))
                else:
                    if mode != ("wal",):
                        raise DatabaseError(
                            DatabaseCode.UNAVAILABLE, "Database WAL is unavailable."
                        )
                    return
        finally:
            connection.execute(f"PRAGMA busy_timeout={self.busy_timeout_ms}")

    def initialize(self, migrations: Path = MIGRATIONS) -> None:
        try:
            scripts = _migration_scripts(migrations)
            expected = _expected_schemas(scripts)
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        except OSError:
            raise DatabaseError(
                DatabaseCode.UNAVAILABLE, "Database files are unavailable."
            ) from None
        except sqlite3.Error:
            raise DatabaseError(
                DatabaseCode.INTERNAL, "Database migration SQL is invalid."
            ) from None

        with self.connection() as connection:
            self._enable_wal(connection)
            with write_transaction(connection):
                # Read the marker after taking SQLite's cross-process write lock.
                version = int(connection.execute("PRAGMA user_version").fetchone()[0])
                if not 0 <= version <= len(scripts):
                    raise DatabaseError(
                        DatabaseCode.INTERNAL, "Database schema version is unknown."
                    )
                if _schema(connection) != expected[version]:
                    raise DatabaseError(DatabaseCode.INTERNAL, "Database schema drift detected.")
                for number, script in enumerate(scripts[version:], version + 1):
                    _apply_script(connection, script)
                    connection.execute(f"PRAGMA user_version={number}")
                if version != len(scripts) and (
                    _schema(connection) != expected[-1]
                    or connection.execute("PRAGMA foreign_key_check").fetchone() is not None
                    or connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
                ):
                    raise DatabaseError(
                        DatabaseCode.INTERNAL, "Database migration verification failed."
                    )
