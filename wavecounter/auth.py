"""Account and managed browser credentials, independent of the HTTP layer."""

import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import pbkdf2_hmac, sha256
from hmac import compare_digest, digest
from secrets import token_bytes, token_urlsafe
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel

from wavecounter.config import Settings
from wavecounter.database import Database

Role = Literal["admin", "operator", "viewer"]
USERNAME_PATTERN = r"^[a-z0-9._-]{1,64}$"
SESSION_VALUE_PATTERN = r"^[A-Za-z0-9_-]{43}$"
CODE_PATTERN = r"^[A-Za-z0-9_-]{32}$"
_ITERATIONS = 600_000


class AccessError(Exception):
    def __init__(self, status: int, *, headers: dict[str, str] | None = None) -> None:
        self.status = status
        self.headers = headers or {}


class User(BaseModel):
    user_id: str
    username: str
    role: Role


class Device(BaseModel):
    device_id: str
    label: str
    created_at: str
    last_seen_at: str | None
    online: bool
    revoked_at: str | None


class Enrollment(BaseModel):
    code: str
    expires_at: str
    credential_revision: int


@dataclass(frozen=True, slots=True)
class Session[Principal: (User, Device)]:
    principal: Principal
    token: str
    expires_at: str

    @property
    def csrf_token(self) -> str:
        return digest(self.token.encode(), b"wavecounter/csrf/v1", "sha256").hex()

    def require_csrf(self, provided: str | None) -> None:
        if provided is None or not compare_digest(self.csrf_token.encode(), provided.encode()):
            raise AccessError(403)


def _utc(value: datetime) -> str:
    return value.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _digest(token: str) -> bytes:
    return sha256(token.encode()).digest()


def _password_key(password: str, salt: bytes) -> bytes:
    return pbkdf2_hmac("sha256", password.encode(), salt, _ITERATIONS)


def password_hash(password: str) -> str:
    salt = token_bytes(16)
    return f"pbkdf2-sha256:{_ITERATIONS}:{salt.hex()}:{_password_key(password, salt).hex()}"


def _password_matches(password: str, stored: str | None) -> bool:
    # Spend the same work on nonexistent and disabled accounts.
    salt, key = bytes(16), bytes(32)
    valid = False
    if stored is not None:
        try:
            scheme, version, salt_hex, key_hex = stored.split(":")
            candidate_salt, candidate_key = bytes.fromhex(salt_hex), bytes.fromhex(key_hex)
            valid = (
                scheme == "pbkdf2-sha256"
                and version == str(_ITERATIONS)
                and len(candidate_salt) == 16
                and len(candidate_key) == 32
            )
            if valid:
                salt, key = candidate_salt, candidate_key
        except ValueError:
            pass
    matches = compare_digest(_password_key(password, salt), key)
    return valid and matches


def _audit(
    connection: sqlite3.Connection,
    action: str,
    now: str,
    *,
    request_id: str | None = None,
    user_id: str | None = None,
    device_id: str | None = None,
    target_id: str | None = None,
) -> None:
    connection.execute(
        """INSERT INTO audit_logs
           (audit_id, occurred_at, request_id, actor_user_id, actor_device_id,
            action, target_id, outcome)
           VALUES (?, ?, ?, ?, ?, ?, ?, 'succeeded')""",
        (str(uuid4()), now, request_id, user_id, device_id, action, target_id),
    )


def provision_user(database: Database, username: str, password: str, role: Role) -> User:
    user = User(user_id=str(uuid4()), username=username, role=role)
    hashed = password_hash(password)
    now = _utc(datetime.now(UTC))
    with database.transaction() as connection:
        saved = connection.execute(
            """INSERT INTO users (user_id, username, password_hash, role_code, created_at)
               VALUES (?, ?, ?, ?, ?) ON CONFLICT(username) DO NOTHING""",
            (user.user_id, username, hashed, role, now),
        )
        if not saved.rowcount:
            raise AccessError(409)
        _audit(connection, "user.provisioned", now, target_id=user.user_id)
    return user


def disable_user(database: Database, username: str) -> None:
    with database.transaction() as connection:
        row = connection.execute(
            "SELECT user_id, enabled FROM users WHERE username = ?", (username,)
        ).fetchone()
        if row is None:
            raise AccessError(404)
        user_id, enabled = row
        if enabled:
            connection.execute("UPDATE users SET enabled = 0 WHERE user_id = ?", (user_id,))
            connection.execute("DELETE FROM auth_sessions WHERE user_id = ?", (user_id,))
            _audit(connection, "user.disabled", _utc(datetime.now(UTC)), target_id=user_id)


def _user_session(
    connection: sqlite3.Connection, token: str | None, now: str
) -> Session[User] | None:
    if token is None:
        return None
    row = connection.execute(
        """SELECT u.user_id, u.username, u.role_code, s.expires_at
           FROM auth_sessions s JOIN users u USING (user_id)
           WHERE s.token_digest = ? AND s.expires_at > ? AND u.enabled = 1""",
        (_digest(token), now),
    ).fetchone()
    if row is None:
        return None
    return Session(User(user_id=row[0], username=row[1], role=row[2]), token, row[3])


def _require_user(
    connection: sqlite3.Connection, token: str | None, now: str, *, admin: bool = False
) -> Session[User]:
    session = _user_session(connection, token, now)
    if session is None:
        raise AccessError(401)
    if admin and session.principal.role != "admin":
        raise AccessError(403)
    return session


def calibration_user(
    connection: sqlite3.Connection, token: str | None, now: str
) -> Session[User] | None:
    session = _user_session(connection, token, now)
    return (
        session if session is not None and session.principal.role in ("admin", "operator") else None
    )


def device_session_in(
    connection: sqlite3.Connection, token: str | None, now: str
) -> Session[Device] | None:
    if token is None:
        return None
    connection.row_factory = sqlite3.Row
    row = connection.execute(
        """SELECT d.device_id, d.label, d.created_at, d.last_seen_at,
                  d.online, d.revoked_at, s.expires_at
           FROM auth_sessions s JOIN devices d USING (device_id)
           WHERE s.token_digest = ? AND s.expires_at > ? AND d.revoked_at IS NULL
           AND s.credential_revision = d.credential_revision""",
        (_digest(token), now),
    ).fetchone()
    return None if row is None else Session(_device(row), token, row["expires_at"])


def _device_row(connection: sqlite3.Connection, device_id: str) -> sqlite3.Row:
    connection.row_factory = sqlite3.Row
    row: sqlite3.Row | None = connection.execute(
        """SELECT device_id, label, created_at, last_seen_at, online, revoked_at,
                  credential_revision FROM devices WHERE device_id = ?""",
        (device_id,),
    ).fetchone()
    if row is None:
        raise AccessError(404)
    return row


def _device(row: sqlite3.Row) -> Device:
    return Device.model_validate(dict(row))


def _invalidate_device(
    connection: sqlite3.Connection, row: sqlite3.Row, now: str, reason: str
) -> None:
    device_id = row["device_id"]
    connection.execute("DELETE FROM auth_sessions WHERE device_id = ?", (device_id,))
    connection.execute("DELETE FROM device_enrollments WHERE device_id = ?", (device_id,))
    if row["online"]:
        connection.execute(
            """INSERT INTO domain_events
               (event_id, schema_version, device_id, event_type, occurred_at, payload_json)
               VALUES (?, 1, ?, 'device.disconnected', ?, ?)""",
            (str(uuid4()), device_id, now, json.dumps({"reason": reason})),
        )


def _prune_sessions(connection: sqlite3.Connection, now: str) -> None:
    connection.execute(
        """DELETE FROM auth_sessions WHERE token_digest IN
           (SELECT token_digest FROM auth_sessions WHERE expires_at <= ?
            ORDER BY expires_at LIMIT 64)""",
        (now,),
    )


@dataclass(frozen=True, slots=True)
class Mutation:
    token: str | None
    csrf: str | None
    request_id: str

    def admin_id(self, connection: sqlite3.Connection, now: str) -> str:
        session = _require_user(connection, self.token, now, admin=True)
        session.require_csrf(self.csrf)
        return session.principal.user_id


@dataclass(frozen=True, slots=True)
class AuthService:
    database: Database
    settings: Settings

    def login(
        self, username: str, password: str, previous_token: str | None, request_id: str
    ) -> Session[User]:
        with self.database.connection() as connection:
            entry = connection.execute(
                "SELECT password_hash FROM users WHERE username = ? AND enabled = 1",
                (username,),
            ).fetchone()
        stored = entry[0] if entry is not None else None
        if not _password_matches(password, stored):
            raise AccessError(401)
        token = token_urlsafe(32)
        with self.database.transaction() as connection:
            row = connection.execute(
                """SELECT user_id, username, role_code FROM users
                   WHERE username = ? AND password_hash = ? AND enabled = 1""",
                (username, stored),
            ).fetchone()
            if row is None:
                raise AccessError(401)
            current = datetime.now(UTC)
            now = _utc(current)
            expires = _utc(current + timedelta(seconds=self.settings.user_session_seconds))
            user = User(user_id=row[0], username=row[1], role=row[2])
            _prune_sessions(connection, now)
            if previous_token is not None:
                connection.execute(
                    "DELETE FROM auth_sessions WHERE token_digest = ? AND user_id IS NOT NULL",
                    (_digest(previous_token),),
                )
            connection.execute(
                """DELETE FROM auth_sessions WHERE token_digest IN
                   (SELECT token_digest FROM auth_sessions WHERE user_id = ?
                    ORDER BY created_at DESC, token_digest LIMIT -1 OFFSET 15)""",
                (user.user_id,),
            )
            connection.execute(
                """INSERT INTO auth_sessions (token_digest, user_id, created_at, expires_at)
                   VALUES (?, ?, ?, ?)""",
                (_digest(token), user.user_id, now, expires),
            )
            _audit(connection, "user.login", now, request_id=request_id, user_id=user.user_id)
        return Session(user, token, expires)

    def user_session(self, token: str | None) -> Session[User]:
        with self.database.connection() as connection:
            return _require_user(connection, token, _utc(datetime.now(UTC)))

    def logout(self, mutation: Mutation) -> None:
        if mutation.token is None:
            return
        with self.database.transaction() as connection:
            now = _utc(datetime.now(UTC))
            session = _user_session(connection, mutation.token, now)
            if session is not None:
                session.require_csrf(mutation.csrf)
                connection.execute(
                    "DELETE FROM auth_sessions WHERE token_digest = ?", (_digest(session.token),)
                )
                _audit(
                    connection,
                    "user.logout",
                    now,
                    request_id=mutation.request_id,
                    user_id=session.principal.user_id,
                )

    def register_device(
        self, mutation: Mutation, device_id: str, label: str
    ) -> tuple[Device, bool]:
        with self.database.transaction() as connection:
            now = _utc(datetime.now(UTC))
            admin_id = mutation.admin_id(connection, now)
            created = bool(
                connection.execute(
                    """INSERT INTO devices (device_id, label, created_at) VALUES (?, ?, ?)
                   ON CONFLICT(device_id) DO NOTHING""",
                    (device_id, label, now),
                ).rowcount
            )
            row = _device_row(connection, device_id)
            if row["revoked_at"] is not None or row["label"] != label:
                raise AccessError(409)
            if created:
                _audit(
                    connection,
                    "device.registered",
                    now,
                    request_id=mutation.request_id,
                    user_id=admin_id,
                    target_id=device_id,
                )
            return _device(row), created

    def read_device(self, token: str | None, device_id: str) -> tuple[Device, int]:
        with self.database.connection() as connection:
            connection.execute("BEGIN")
            _require_user(connection, token, _utc(datetime.now(UTC)), admin=True)
            row = _device_row(connection, device_id)
            return _device(row), int(row["credential_revision"])

    def issue_code(self, mutation: Mutation, device_id: str, if_match: str | None) -> Enrollment:
        code = token_urlsafe(24)
        with self.database.transaction() as connection:
            current = datetime.now(UTC)
            now = _utc(current)
            admin_id = mutation.admin_id(connection, now)
            row = _device_row(connection, device_id)
            if row["revoked_at"] is not None:
                raise AccessError(409)
            if if_match is None:
                raise AccessError(428)
            revision = int(row["credential_revision"])
            if if_match != f'"credential-{revision}"':
                raise AccessError(412)
            revision += 1
            expires = _utc(current + timedelta(seconds=self.settings.enrollment_seconds))
            _invalidate_device(connection, row, now, "credential_rotated")
            connection.execute(
                "UPDATE devices SET credential_revision = ?, online = 0 WHERE device_id = ?",
                (revision, device_id),
            )
            connection.execute(
                """INSERT INTO device_enrollments
                   (device_id, credential_revision, code_digest, created_at, expires_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (device_id, revision, _digest(code), now, expires),
            )
            _audit(
                connection,
                "device.enrollment_issued",
                now,
                request_id=mutation.request_id,
                user_id=admin_id,
                target_id=device_id,
            )
        return Enrollment(code=code, expires_at=expires, credential_revision=revision)

    def enroll(self, device_id: str, code: str, request_id: str) -> Session[Device]:
        token = token_urlsafe(32)
        with self.database.transaction() as connection:
            current = datetime.now(UTC)
            now = _utc(current)
            redeemed = connection.execute(
                """DELETE FROM device_enrollments
                   WHERE device_id = ? AND code_digest = ? AND expires_at > ?
                   AND credential_revision = (SELECT credential_revision FROM devices
                       WHERE device_id = ? AND revoked_at IS NULL)
                   RETURNING credential_revision""",
                (device_id, _digest(code), now, device_id),
            ).fetchone()
            if redeemed is None:
                raise AccessError(401)
            row = _device_row(connection, device_id)
            expires = _utc(current + timedelta(seconds=self.settings.device_session_seconds))
            _prune_sessions(connection, now)
            connection.execute(
                """INSERT INTO auth_sessions
                   (token_digest, device_id, credential_revision, created_at, expires_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (_digest(token), device_id, redeemed[0], now, expires),
            )
            _audit(connection, "device.enrolled", now, request_id=request_id, device_id=device_id)
            return Session(_device(row), token, expires)

    def device_session(self, token: str | None) -> Session[Device]:
        with self.database.connection() as connection:
            session = device_session_in(connection, token, _utc(datetime.now(UTC)))
        if session is None:
            raise AccessError(401)
        return session

    def revoke_device(self, mutation: Mutation, device_id: str) -> None:
        with self.database.transaction() as connection:
            now = _utc(datetime.now(UTC))
            admin_id = mutation.admin_id(connection, now)
            row = _device_row(connection, device_id)
            if row["revoked_at"] is not None:
                return
            _invalidate_device(connection, row, now, "revoked")
            connection.execute(
                "UPDATE devices SET revoked_at = ?, online = 0 WHERE device_id = ?",
                (now, device_id),
            )
            _audit(
                connection,
                "device.revoked",
                now,
                request_id=mutation.request_id,
                user_id=admin_id,
                target_id=device_id,
            )
