import asyncio
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated
from unittest import TestCase
from uuid import UUID

import pytest
from fastapi import FastAPI, Query
from pytest import CaptureFixture
from starlette.types import Message

from wavecounter.app import WEB_ROOT, create_app
from wavecounter.config import Settings
from wavecounter.database import Database, DatabaseError


@dataclass(frozen=True)
class HttpResult:
    status: int
    headers: dict[str, str]
    body: bytes


def request(
    app: FastAPI,
    path: str,
    *,
    method: str = "GET",
    query: bytes = b"",
    body: bytes = b"",
    headers: tuple[tuple[bytes, bytes], ...] = (),
    scheme: str = "http",
    client: str = "127.0.0.1",
) -> HttpResult:
    messages: list[Message] = []

    async def receive() -> Message:
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message: Message) -> None:
        messages.append(message)

    asyncio.run(
        app(
            {
                "type": "http",
                "asgi": {"version": "3.0", "spec_version": "2.4"},
                "http_version": "1.1",
                "method": method,
                "scheme": scheme,
                "path": path,
                "root_path": "",
                "query_string": query,
                "headers": list(headers),
                "server": ("test", 80),
                "client": (client, 12345),
            },
            receive,
            send,
        )
    )
    return HttpResult(
        messages[0]["status"],
        {key.decode(): value.decode() for key, value in messages[0]["headers"]},
        b"".join(message.get("body", b"") for message in messages[1:]),
    )


def test_factory_instances_are_isolated() -> None:
    checks = TestCase()
    private = create_app(Settings())
    public = create_app(Settings(expose_openapi=True))
    checks.assertIsNot(private, public)
    checks.assertEqual(request(private, "/openapi.json").status, 404)
    response = request(public, "/openapi.json")
    checks.assertEqual(response.status, 200)
    schema = json.loads(response.body)
    checks.assertEqual(
        set(schema["paths"]),
        {
            "/api/v1/health/live",
            "/api/v1/auth/login",
            "/api/v1/auth/session",
            "/api/v1/auth/logout",
            "/api/v1/devices/me/session",
            "/api/v1/devices/{device_id}",
            "/api/v1/devices/{device_id}/credential",
            "/api/v1/devices/{device_id}/enrollment",
            "/api/v1/devices/{device_id}/enroll",
            "/api/v1/devices/{device_id}/camera-config",
            "/api/v1/devices/{device_id}/camera-profiles",
            "/api/v1/devices/{device_id}/camera-profiles/{profile_id}",
        },
    )
    checks.assertEqual(
        set(schema["components"]["securitySchemes"]), {"StaffSession", "TabletSession"}
    )


def test_health_is_minimal_and_uses_new_request_id_for_each_request() -> None:
    checks = TestCase()
    app = create_app(Settings())
    fake = "00000000-0000-4000-8000-000000000000"
    first = request(app, "/api/v1/health/live", headers=((b"x-request-id", fake.encode()),))
    second = request(app, "/api/v1/health/live")
    checks.assertEqual(first.status, 200)
    checks.assertEqual(json.loads(first.body), {"status": "live"})
    checks.assertEqual(first.headers["cache-control"], "no-store")
    checks.assertEqual(UUID(first.headers["x-request-id"]).version, 4)
    checks.assertNotEqual(first.headers["x-request-id"], fake)
    checks.assertNotEqual(first.headers["x-request-id"], second.headers["x-request-id"])


def test_localhost_pages_redirect_to_the_canonical_auth_origin() -> None:
    app = create_app(Settings())
    headers = ((b"host", b"localhost:8000"),)
    checks = TestCase()
    for path in ("/", "/login", "/admin", "/kiosk"):
        response = request(app, path, headers=headers, query=b"unused=value")
        checks.assertEqual(response.status, 307)
        checks.assertEqual(response.headers["location"], f"http://127.0.0.1:8000{path}")
    checks.assertEqual(request(app, "/api/v1/auth/session", headers=headers).status, 403)
    remote = request(app, "/admin", headers=headers, client="192.0.2.1")
    checks.assertEqual(remote.status, 200)
    production_app = create_app(Settings(auth_origin="https://wavecounter.test"))
    checks.assertEqual(request(production_app, "/admin", headers=headers).status, 200)


def test_static_assets_are_same_origin_and_have_a_bounded_root() -> None:
    checks = TestCase()
    app = create_app(Settings())
    shell = request(app, "/")
    checks.assertEqual(shell.status, 200)
    checks.assertIn(b"/assets/js/shell.js", shell.body)
    checks.assertIn("default-src 'self'", shell.headers["content-security-policy"])
    for path, media_type in [
        ("/assets/js/shell.js", "javascript"),
        ("/assets/js/locales.js", "javascript"),
        ("/assets/css/shell.css", "text/css"),
    ]:
        asset = request(app, path)
        checks.assertEqual(asset.status, 200)
        checks.assertIn(media_type, asset.headers["content-type"])
        checks.assertEqual(asset.headers["x-content-type-options"], "nosniff")
    for path in ("/assets/missing.css", "/.env", "/assets/../index.html"):
        response = request(app, path)
        checks.assertEqual(response.status, 404)
        checks.assertEqual(json.loads(response.body)["error"]["code"], "NOT_FOUND")


def test_safe_errors_and_logs(capsys: CaptureFixture[str]) -> None:
    checks = TestCase()
    app = create_app(Settings())

    @app.get("/fixture/validation")
    async def validation(value: Annotated[int, Query()]) -> dict[str, int]:
        return {"value": value}

    @app.get("/fixture/failure")
    async def failure() -> None:
        raise RuntimeError("private-value at /internal/file")

    @app.post("/fixture/body")
    async def parse_body(payload: dict[str, str]) -> dict[str, str]:
        return payload

    bad_method = request(app, "/api/v1/health/live", method="POST")
    checks.assertIn("GET", bad_method.headers["allow"])
    bad_input = request(app, "/fixture/validation", query=b"value=private-value")
    malformed = request(
        app,
        "/fixture/body",
        method="POST",
        body=b'{"value": "private-value"',
        headers=((b"content-type", b"application/json"),),
    )
    unknown = request(app, "/fixture/failure", query=b"secret=private-value")
    for response, status, code in [
        (bad_method, 405, "BAD_REQUEST"),
        (bad_input, 422, "VALIDATION_FAILED"),
        (malformed, 400, "BAD_REQUEST"),
        (unknown, 500, "INTERNAL_ERROR"),
    ]:
        checks.assertEqual(response.status, status)
        payload = json.loads(response.body)["error"]
        checks.assertEqual(payload["code"], code)
        checks.assertEqual(payload["request_id"], response.headers["x-request-id"])
        checks.assertFalse(payload["retryable"])
        checks.assertNotIn(b"private-value", response.body)
        checks.assertNotIn(b"/internal/file", response.body)

    output = capsys.readouterr()
    events = [json.loads(line) for line in output.err.splitlines()]
    checks.assertTrue(any(event["event"] == "request_failed" for event in events))
    checks.assertTrue(any(event.get("status") == 500 for event in events))
    checks.assertNotIn("private-value", output.err)
    checks.assertNotIn("/internal/file", output.err)


def test_lifecycle_runs_startup_and_shutdown(capsys: CaptureFixture[str], tmp_path: Path) -> None:
    checks = TestCase()
    path = tmp_path / "lifecycle.sqlite3"
    app = create_app(Settings(database_path=path))

    async def run_lifespan() -> None:
        async with app.router.lifespan_context(app):
            checks.assertTrue(path.is_file())
            checks.assertIsInstance(app.state.database, Database)
            with app.state.database.connection() as connection:
                checks.assertEqual(connection.execute("PRAGMA user_version").fetchone(), (3,))
        checks.assertFalse(hasattr(app.state, "database"))

    asyncio.run(run_lifespan())
    output = capsys.readouterr()
    checks.assertEqual(
        [json.loads(line)["event"] for line in output.err.splitlines()],
        ["application_started", "application_stopped"],
    )


def test_database_persists_across_app_instances(tmp_path: Path) -> None:
    settings = Settings(database_path=tmp_path / "restart.sqlite3")
    first, second = create_app(settings), create_app(settings)
    device = "11111111-1111-4111-8111-111111111111"

    async def restart() -> None:
        async with first.router.lifespan_context(first):
            with first.state.database.transaction() as connection:
                connection.execute(
                    "INSERT INTO devices(device_id, label, created_at) VALUES (?, ?, ?)",
                    (device, "persisted fixture", "2026-01-01T00:00:00.000Z"),
                )
        async with second.router.lifespan_context(second):
            with second.state.database.connection() as connection:
                TestCase().assertEqual(
                    connection.execute(
                        "SELECT label FROM devices WHERE device_id=?", (device,)
                    ).fetchone(),
                    ("persisted fixture",),
                )

    asyncio.run(restart())


def test_lifespan_rejects_a_public_database_path() -> None:
    app = create_app(Settings(database_path=WEB_ROOT / "assets" / "blocked.sqlite3"))

    async def start() -> None:
        async with app.router.lifespan_context(app):
            TestCase().fail("startup must refuse public database storage")

    with pytest.raises(DatabaseError, match="outside the web root"):
        asyncio.run(start())


def test_database_lock_is_a_retryable_http_error(tmp_path: Path) -> None:
    app = create_app(Settings())
    database = Database(tmp_path / "private-lock.sqlite3", 15)
    database.initialize()

    @app.post("/fixture/write")
    def fixture_write() -> None:
        with database.transaction():
            pass

    with database.transaction():
        response = request(app, "/fixture/write", method="POST")
    checks = TestCase()
    checks.assertEqual(response.status, 503)
    checks.assertEqual(
        json.loads(response.body),
        {
            "error": {
                "code": "DATABASE_BUSY",
                "message": "The data store is busy. Try again shortly.",
                "request_id": response.headers["x-request-id"],
                "retryable": True,
            },
        },
    )
