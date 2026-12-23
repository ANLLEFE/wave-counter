"""Device-scoped calibration publication and named presets."""

import sqlite3
from datetime import UTC, datetime
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Header, Request, Response
from pydantic import BaseModel

from wavecounter.auth import (
    AccessError,
    Mutation,
    _audit,
    _device_row,
    _user_session,
    _utc,
    calibration_user,
    device_session_in,
)
from wavecounter.auth_api import DeviceCookie, DeviceId, UserCookie, UserMutation, _token
from wavecounter.calibration import CameraSpec, ProfileBody
from wavecounter.database import Database

router = APIRouter(prefix="/api/v1/devices", tags=["calibration"])
IfMatch = Annotated[str | None, Header(alias="If-Match")]
IfNoneMatch = Annotated[str | None, Header(alias="If-None-Match")]


class CameraConfig(BaseModel):
    device_id: str
    config_version: int
    created_at: str
    config: CameraSpec


class CameraProfile(ProfileBody):
    device_id: str
    profile_id: str
    profile_version: int
    updated_at: str


def _database(request: Request) -> Database:
    database: Database = request.app.state.database
    return database


def _staff(connection: sqlite3.Connection, token: str | None, now: str) -> str:
    session = _user_session(connection, token, now)
    if session is None:
        raise AccessError(401)
    if session.principal.role not in ("admin", "operator"):
        raise AccessError(403)
    return session.principal.user_id


def _writer(connection: sqlite3.Connection, mutation: Mutation, now: str, device_id: str) -> str:
    user = _user_session(connection, mutation.token, now)
    if user is None:
        raise AccessError(401)
    if user.principal.role not in ("admin", "operator"):
        raise AccessError(403)
    user.require_csrf(mutation.csrf)
    if _device_row(connection, device_id)["revoked_at"] is not None:
        raise AccessError(409)
    return user.principal.user_id


def _current(connection: sqlite3.Connection, device_id: str) -> CameraConfig | None:
    row = connection.execute(
        """SELECT config_version, created_at, config_json FROM camera_configurations
           WHERE device_id = ? ORDER BY config_version DESC LIMIT 1""",
        (device_id,),
    ).fetchone()
    if row is None:
        return None
    return CameraConfig(
        device_id=device_id,
        config_version=row[0],
        created_at=row[1],
        config=CameraSpec.model_validate_json(row[2]),
    )


def _match(supplied: str | None, tag: str) -> None:
    if supplied is None:
        raise AccessError(428)
    if supplied != tag:
        raise AccessError(412)


def _profile(device_id: str, row: sqlite3.Row) -> CameraProfile:
    return CameraProfile(
        device_id=device_id,
        profile_id=row["profile_id"],
        profile_version=row["profile_version"],
        name=row["name"],
        updated_at=row["updated_at"],
        config=CameraSpec.model_validate_json(row["config_json"]),
    )


def _profile_row(connection: sqlite3.Connection, device_id: str, profile_id: str) -> sqlite3.Row:
    row: sqlite3.Row | None = connection.execute(
        """SELECT profile_id, profile_version, name, updated_at, config_json FROM camera_profiles
           WHERE device_id = ? AND profile_id = ?""",
        (device_id, profile_id),
    ).fetchone()
    if row is None:
        raise AccessError(404)
    return row


@router.get(
    "/{device_id}/camera-config",
    response_model=CameraConfig,
    responses={
        304: {"description": "Configuration unchanged"},
        404: {"description": "No configuration or device unavailable"},
    },
)
def get_config(
    device_id: DeviceId,
    request: Request,
    response: Response,
    staff: UserCookie,
    tablet: DeviceCookie,
    if_none_match: IfNoneMatch = None,
) -> CameraConfig | Response:
    with _database(request).connection() as connection:
        connection.execute("BEGIN")
        now = _utc(datetime.now(UTC))
        if calibration_user(connection, _token(staff), now) is None:
            device = device_session_in(connection, _token(tablet), now)
            if device is None:
                raise AccessError(403 if _user_session(connection, _token(staff), now) else 401)
            if device.principal.device_id != device_id:
                raise AccessError(404)
        _device_row(connection, device_id)
        config = _current(connection, device_id)
    if config is None:
        raise AccessError(404, headers={"ETag": '"camera-0"'})
    tag = f'"camera-{config.config_version}"'
    if if_none_match and any(
        part.strip().removeprefix("W/") in (tag, "*") for part in if_none_match.split(",")
    ):
        return Response(status_code=304, headers={"ETag": tag})
    response.headers["ETag"] = tag
    return config


@router.put(
    "/{device_id}/camera-config",
    responses={
        201: {"model": CameraConfig},
        412: {"description": "Configuration is stale"},
        428: {"description": "If-Match required"},
    },
)
def publish_config(
    device_id: DeviceId,
    config: CameraSpec,
    request: Request,
    response: Response,
    mutation: UserMutation,
    if_match: IfMatch = None,
) -> CameraConfig:
    with _database(request).transaction() as connection:
        now = _utc(datetime.now(UTC))
        user = _writer(connection, mutation, now, device_id)
        current = _current(connection, device_id)
        version = current.config_version if current else 0
        _match(if_match, f'"camera-{version}"')
        if current is not None and current.config == config:
            response.headers["ETag"] = f'"camera-{version}"'
            return current
        connection.execute(
            """INSERT INTO camera_configurations
               (device_id, config_version, schema_version, config_json, created_by, created_at)
               VALUES (?, ?, 1, ?, ?, ?)""",
            (device_id, version + 1, config.model_dump_json(), user, now),
        )
        connection.execute(
            """INSERT INTO domain_events
               (event_id, schema_version, device_id, event_type, occurred_at, payload_json)
               VALUES (?, 1, ?, 'configuration.updated', ?, json_object('config_version', ?))""",
            (str(uuid4()), device_id, now, version + 1),
        )
        _audit(
            connection,
            "calibration.published",
            now,
            request_id=mutation.request_id,
            user_id=user,
            target_id=device_id,
        )
    response.status_code = 200 if version else 201
    response.headers["ETag"] = f'"camera-{version + 1}"'
    return CameraConfig(
        device_id=device_id, config_version=version + 1, created_at=now, config=config
    )


@router.get("/{device_id}/camera-profiles")
def list_profiles(device_id: DeviceId, request: Request, staff: UserCookie) -> list[CameraProfile]:
    with _database(request).connection() as connection:
        connection.execute("BEGIN")
        _staff(connection, _token(staff), _utc(datetime.now(UTC)))
        _device_row(connection, device_id)
        return [
            _profile(device_id, row)
            for row in connection.execute(
                """SELECT profile_id, profile_version, name, updated_at, config_json
                   FROM camera_profiles WHERE device_id = ? ORDER BY name""",
                (device_id,),
            )
        ]


@router.post("/{device_id}/camera-profiles", status_code=201)
def create_profile(
    device_id: DeviceId,
    body: ProfileBody,
    request: Request,
    response: Response,
    mutation: UserMutation,
) -> CameraProfile:
    with _database(request).transaction() as connection:
        now = _utc(datetime.now(UTC))
        user = _writer(connection, mutation, now, device_id)
        count = connection.execute(
            "SELECT COUNT(*) FROM camera_profiles WHERE device_id = ?", (device_id,)
        ).fetchone()[0]
        if count >= 32:
            raise AccessError(422)
        profile_id = str(uuid4())
        inserted = connection.execute(
            """INSERT INTO camera_profiles
               (device_id, profile_id, name, profile_version, config_json, updated_at)
               VALUES (?, ?, ?, 1, ?, ?) ON CONFLICT(device_id, name) DO NOTHING""",
            (device_id, profile_id, body.name, body.config.model_dump_json(), now),
        )
        if inserted.rowcount != 1:
            raise AccessError(409)
        _audit(
            connection,
            "calibration.profile_created",
            now,
            request_id=mutation.request_id,
            user_id=user,
            target_id=profile_id,
        )
    response.headers["ETag"] = '"profile-1"'
    return CameraProfile(
        device_id=device_id,
        profile_id=profile_id,
        profile_version=1,
        updated_at=now,
        **body.model_dump(),
    )


@router.put("/{device_id}/camera-profiles/{profile_id}")
def update_profile(
    device_id: DeviceId,
    profile_id: DeviceId,
    body: ProfileBody,
    request: Request,
    response: Response,
    mutation: UserMutation,
    if_match: IfMatch = None,
) -> CameraProfile:
    with _database(request).transaction() as connection:
        now = _utc(datetime.now(UTC))
        user = _writer(connection, mutation, now, device_id)
        current = _profile(device_id, _profile_row(connection, device_id, profile_id))
        _match(if_match, f'"profile-{current.profile_version}"')
        if current.name == body.name and current.config == body.config:
            response.headers["ETag"] = f'"profile-{current.profile_version}"'
            return current
        if connection.execute(
            "SELECT 1 FROM camera_profiles WHERE device_id = ? AND name = ? AND profile_id != ?",
            (device_id, body.name, profile_id),
        ).fetchone():
            raise AccessError(409)
        revision = current.profile_version + 1
        connection.execute(
            """UPDATE camera_profiles
               SET name = ?, config_json = ?, profile_version = ?, updated_at = ?
               WHERE device_id = ? AND profile_id = ?""",
            (body.name, body.config.model_dump_json(), revision, now, device_id, profile_id),
        )
        _audit(
            connection,
            "calibration.profile_updated",
            now,
            request_id=mutation.request_id,
            user_id=user,
            target_id=profile_id,
        )
    response.headers["ETag"] = f'"profile-{revision}"'
    return CameraProfile(
        device_id=device_id,
        profile_id=profile_id,
        profile_version=revision,
        updated_at=now,
        **body.model_dump(),
    )


@router.delete("/{device_id}/camera-profiles/{profile_id}", status_code=204)
def delete_profile(
    device_id: DeviceId,
    profile_id: DeviceId,
    request: Request,
    mutation: UserMutation,
    if_match: IfMatch = None,
) -> Response:
    with _database(request).transaction() as connection:
        now = _utc(datetime.now(UTC))
        user = _writer(connection, mutation, now, device_id)
        version = _profile_row(connection, device_id, profile_id)["profile_version"]
        _match(if_match, f'"profile-{version}"')
        connection.execute(
            "DELETE FROM camera_profiles WHERE device_id = ? AND profile_id = ?",
            (device_id, profile_id),
        )
        _audit(
            connection,
            "calibration.profile_deleted",
            now,
            request_id=mutation.request_id,
            user_id=user,
            target_id=profile_id,
        )
    return Response(status_code=204)
