import json
import logging
from asyncio import timeout
from datetime import UTC, datetime
from time import perf_counter
from uuid import uuid4

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from starlette.datastructures import Headers, MutableHeaders
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from wavecounter.auth import AccessError
from wavecounter.config import LogLevel
from wavecounter.database import DatabaseCode, DatabaseError

SAFE_ERRORS = {
    400: ("BAD_REQUEST", "The request could not be read."),
    401: ("UNAUTHENTICATED", "Sign in or re-enroll the device."),
    403: ("FORBIDDEN", "This action is unavailable for this account or device."),
    404: ("NOT_FOUND", "The resource is unavailable."),
    405: ("BAD_REQUEST", "This method is unavailable for the resource."),
    408: ("BAD_REQUEST", "The request did not arrive in time."),
    409: ("DEVICE_CONFLICT", "The device registration conflicts with the request."),
    412: ("VERSION_CONFLICT", "The resource changed. Refresh before editing again."),
    413: ("BODY_TOO_LARGE", "The request exceeds the permitted size."),
    422: ("VALIDATION_FAILED", "Check the highlighted fields."),
    428: ("PRECONDITION_REQUIRED", "Supply the current resource version."),
    429: ("RATE_LIMITED", "Too many requests. Try again shortly."),
    500: ("INTERNAL_ERROR", "The operation could not be completed."),
}

DATABASE_ERRORS = {
    DatabaseCode.BUSY: (503, "The data store is busy. Try again shortly."),
    DatabaseCode.FULL: (507, "Storage is full. Ask the operator to free space."),
    DatabaseCode.UNAVAILABLE: (503, "The service is temporarily unavailable."),
    DatabaseCode.INTERNAL: (500, SAFE_ERRORS[500][1]),
}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        fields = {
            "timestamp": datetime.fromtimestamp(record.created, UTC)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z"),
            "level": record.levelname,
            "event": record.getMessage(),
        }
        for key in ("request_id", "status", "duration_ms"):
            if key in record.__dict__:
                fields[key] = record.__dict__[key]
        return json.dumps(fields, separators=(",", ":"))


def build_logger(level: LogLevel) -> logging.Logger:
    logger = logging.Logger("wavecounter", logging.getLevelName(level))
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    return logger


def error_response(
    request_id: str, status: int, *, database_code: DatabaseCode | None = None
) -> JSONResponse:
    fallback = 500 if status >= 500 else 400
    code, message = SAFE_ERRORS.get(status, SAFE_ERRORS[fallback])
    if database_code is not None:
        code, message = database_code.value, DATABASE_ERRORS[database_code][1]
    return JSONResponse(
        {
            "error": {
                "code": code,
                "message": message,
                "request_id": request_id,
                "retryable": status == 429
                or (database_code is not None and database_code != DatabaseCode.INTERNAL),
            }
        },
        status_code=status,
        headers={"Cache-Control": "no-store"},
    )


async def handle_http_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, HTTPException):
        raise exc
    response = error_response(request.state.request_id, exc.status_code)
    if exc.status_code == 405 and exc.headers and (allow := exc.headers.get("Allow")):
        response.headers["Allow"] = allow
    return response


async def handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, RequestValidationError):
        raise exc
    malformed = any(error.get("type") == "json_invalid" for error in exc.errors())
    return error_response(request.state.request_id, 400 if malformed else 422)


class RequestBoundary:
    def __init__(self, app: ASGIApp, logger: logging.Logger, auth_origin: str) -> None:
        self.app = app
        self.logger = logger
        self.auth_origin = auth_origin

    async def _access_request(self, scope: Scope, receive: Receive) -> Receive | None:
        headers = Headers(scope=scope)
        if [f"{scope['scheme']}://{host}" for host in headers.getlist("host")] != [
            self.auth_origin
        ]:
            raise AccessError(403)
        if self.auth_origin.startswith("http:") and (
            not scope.get("client") or scope["client"][0] != "127.0.0.1"
        ):
            raise AccessError(403)
        if scope["method"] in {"GET", "HEAD", "OPTIONS"}:
            return receive
        if headers.getlist("origin") != [self.auth_origin]:
            raise AccessError(403)
        body = bytearray()
        try:
            async with timeout(5):
                while True:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        return None
                    chunk = message.get("body", b"")
                    if len(body) + len(chunk) > 4096:
                        raise AccessError(413)
                    body.extend(chunk)
                    if not message.get("more_body", False):
                        break
        except TimeoutError:
            raise AccessError(408) from None
        no_body = scope["method"] == "DELETE" or scope["path"].rstrip("/").endswith(
            ("/logout", "/enrollment")
        )
        media_type = headers.get("content-type", "").split(";", 1)[0].strip().lower()
        if body and (no_body or media_type != "application/json"):
            raise AccessError(400)

        async def replay() -> Message:
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        return replay

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = str(uuid4())
        scope = {**scope, "state": {**scope.get("state", {}), "request_id": request_id}}
        started_at = perf_counter()
        status: int | None = None
        path = scope["path"].rstrip("/")
        access_route = path.startswith(("/api/v1/auth/", "/api/v1/devices/"))

        async def send_with_headers(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                headers["X-Content-Type-Options"] = "nosniff"
                if access_route:
                    headers["Cache-Control"] = "no-store"
                headers["Content-Security-Policy"] = (
                    "default-src 'self'; object-src 'none'; base-uri 'none'; "
                    "frame-ancestors 'none'; form-action 'self'"
                )
            await send(message)

        try:
            receiver = await self._access_request(scope, receive) if access_route else receive
            if receiver is not None:
                await self.app(scope, receiver, send_with_headers)
        except AccessError as error:
            response = error_response(request_id, error.status)
            response.headers.update(error.headers)
            if error.status == 429:
                response.headers["Retry-After"] = "60"
            await response(scope, receive, send_with_headers)
        except Exception as error:
            self.logger.error("request_failed", extra={"request_id": request_id})
            if status is not None:
                raise RuntimeError("HTTP response interrupted.") from None
            database_code = error.code if isinstance(error, DatabaseError) else None
            error_status = 500 if database_code is None else DATABASE_ERRORS[database_code][0]
            await error_response(request_id, error_status, database_code=database_code)(
                scope, receive, send_with_headers
            )
        finally:
            self.logger.info(
                "request_finished",
                extra={
                    "request_id": request_id,
                    "status": status,
                    "duration_ms": round((perf_counter() - started_at) * 1000, 2),
                },
            )
