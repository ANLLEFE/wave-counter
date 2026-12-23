"""P2-03 REST routes and browser credential handling."""

import re
from threading import BoundedSemaphore, Lock
from time import monotonic
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Path, Request, Response
from fastapi.security import APIKeyCookie
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from wavecounter.auth import (
    CODE_PATTERN,
    SESSION_VALUE_PATTERN,
    USERNAME_PATTERN,
    AccessError,
    AuthService,
    Device,
    Enrollment,
    Mutation,
    Session,
    User,
)

USER_COOKIE = "__Host-wavecounter-user"
DEVICE_COOKIE = "__Host-wavecounter-device"
UUID_PATTERN = r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"

router = APIRouter(
    prefix="/api/v1",
    tags=["access"],
    responses={
        400: {"description": "Invalid request"},
        401: {"description": "Authentication required or credentials invalid"},
        403: {"description": "Origin, role, or CSRF proof rejected"},
        413: {"description": "Request body too large"},
        429: {"description": "Authentication rate or concurrency limit"},
    },
)

DeviceId = Annotated[str, Path(pattern=UUID_PATTERN)]
UserCookie = Annotated[
    str | None,
    Depends(APIKeyCookie(name=USER_COOKIE, scheme_name="StaffSession", auto_error=False)),
]
DeviceCookie = Annotated[
    str | None,
    Depends(APIKeyCookie(name=DEVICE_COOKIE, scheme_name="TabletSession", auto_error=False)),
]


class LoginBody(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    username: Annotated[str, Field(pattern=USERNAME_PATTERN)]
    password: Annotated[str, Field(min_length=1, max_length=256)]


class EnrollBody(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    code: Annotated[str, Field(pattern=CODE_PATTERN)]


class DeviceBody(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class UserSessionResponse(BaseModel):
    user: User
    csrf_token: str
    expires_at: str


class DeviceSessionResponse(BaseModel):
    device: Device
    csrf_token: str
    expires_at: str


class Credential(BaseModel):
    credential_revision: int


class AuthLimits:
    """Bounded, per-process limits for the single-worker application."""

    def __init__(self) -> None:
        self.password_slots = BoundedSemaphore(2)
        self._lock = Lock()
        self._window = -1
        self._totals: dict[str, int] = {}
        self._sources: dict[tuple[str, str], int] = {}

    def admit(self, kind: Literal["login", "enroll"], source: str) -> None:
        with self._lock:
            window = int(monotonic() // 60)
            if window != self._window:
                self._window = window
                self._totals.clear()
                self._sources.clear()
            total = self._totals.get(kind, 0)
            key = (kind, source)
            hits = self._sources.get(key, 0)
            if total >= 120 or hits >= 12:
                raise AccessError(429)
            self._totals[kind] = total + 1
            self._sources[key] = hits + 1


def _auth(request: Request) -> AuthService:
    return AuthService(request.app.state.database, request.app.state.settings)


def _token(value: str | None) -> str | None:
    return value if value is not None and re.fullmatch(SESSION_VALUE_PATTERN, value) else None


def _mutation(
    request: Request,
    cookie: UserCookie,
    csrf: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
) -> Mutation:
    return Mutation(_token(cookie), csrf, request.state.request_id)


UserMutation = Annotated[Mutation, Depends(_mutation)]


def _set_cookie(response: Response, name: str, token: str, seconds: int) -> None:
    response.set_cookie(
        name, token, max_age=seconds, path="/", secure=True, httponly=True, samesite="strict"
    )


def _user_view(session: Session[User]) -> UserSessionResponse:
    return UserSessionResponse(
        user=session.principal, csrf_token=session.csrf_token, expires_at=session.expires_at
    )


def _device_view(session: Session[Device]) -> DeviceSessionResponse:
    return DeviceSessionResponse(
        device=session.principal, csrf_token=session.csrf_token, expires_at=session.expires_at
    )


@router.post("/auth/login")
def login(body: LoginBody, request: Request, response: Response) -> UserSessionResponse:
    limits: AuthLimits = request.app.state.auth_limits
    limits.admit("login", request.client.host if request.client else "")
    if not limits.password_slots.acquire(blocking=False):
        raise AccessError(429)
    auth = _auth(request)
    try:
        session = auth.login(
            body.username,
            body.password,
            _token(request.cookies.get(USER_COOKIE)),
            request.state.request_id,
        )
    finally:
        limits.password_slots.release()
    _set_cookie(response, USER_COOKIE, session.token, auth.settings.user_session_seconds)
    return _user_view(session)


@router.get("/auth/session")
def user_session(request: Request, cookie: UserCookie) -> UserSessionResponse:
    return _user_view(_auth(request).user_session(_token(cookie)))


@router.post("/auth/logout", status_code=204)
def logout(request: Request, mutation: UserMutation) -> Response:
    _auth(request).logout(mutation)
    response = Response(status_code=204)
    response.delete_cookie(USER_COOKIE, path="/", secure=True, httponly=True, samesite="strict")
    return response


# Register the fixed kiosk session path before the administrator's UUID paths.
@router.get("/devices/me/session")
def device_session(request: Request, cookie: DeviceCookie) -> DeviceSessionResponse:
    return _device_view(_auth(request).device_session(_token(cookie)))


@router.put(
    "/devices/{device_id}",
    status_code=201,
    responses={200: {"model": Device}, 409: {"description": "Device conflicts with registration"}},
)
def register_device(
    device_id: DeviceId,
    body: DeviceBody,
    request: Request,
    response: Response,
    mutation: UserMutation,
) -> Device:
    device, created = _auth(request).register_device(mutation, device_id, body.label)
    response.status_code = 201 if created else 200
    return device


@router.get("/devices/{device_id}")
def read_device(device_id: DeviceId, request: Request, cookie: UserCookie) -> Device:
    device, _ = _auth(request).read_device(_token(cookie), device_id)
    return device


@router.get("/devices/{device_id}/credential")
def credential(
    device_id: DeviceId, request: Request, response: Response, cookie: UserCookie
) -> Credential:
    _, revision = _auth(request).read_device(_token(cookie), device_id)
    response.headers["ETag"] = f'"credential-{revision}"'
    return Credential(credential_revision=revision)


@router.post(
    "/devices/{device_id}/enrollment",
    status_code=201,
    responses={
        409: {"description": "Device is revoked"},
        412: {"description": "Credential revision changed"},
        428: {"description": "If-Match is required"},
    },
)
def issue_code(
    device_id: DeviceId,
    request: Request,
    response: Response,
    mutation: UserMutation,
    if_match: Annotated[str | None, Header()] = None,
) -> Enrollment:
    enrollment = _auth(request).issue_code(mutation, device_id, if_match)
    response.headers["ETag"] = f'"credential-{enrollment.credential_revision}"'
    return enrollment


@router.post("/devices/{device_id}/enroll")
def enroll(
    device_id: DeviceId, body: EnrollBody, request: Request, response: Response
) -> DeviceSessionResponse:
    limits: AuthLimits = request.app.state.auth_limits
    limits.admit("enroll", request.client.host if request.client else "")
    auth = _auth(request)
    session = auth.enroll(device_id, body.code, request.state.request_id)
    _set_cookie(response, DEVICE_COOKIE, session.token, auth.settings.device_session_seconds)
    return _device_view(session)


@router.delete("/devices/{device_id}", status_code=204)
def revoke_device(device_id: DeviceId, request: Request, mutation: UserMutation) -> Response:
    _auth(request).revoke_device(mutation, device_id)
    return Response(status_code=204)
