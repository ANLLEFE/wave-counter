import json
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from secrets import token_urlsafe
from unittest import TestCase
from uuid import uuid4

import pytest
from fastapi import FastAPI
from test_app import HttpResult, request

from wavecounter.app import create_app, open_database
from wavecounter.auth import Role, disable_user, provision_user
from wavecounter.config import Settings
from wavecounter.database import Database

ORIGIN = "https://wavecounter.test"
checks = TestCase()


@dataclass(frozen=True)
class AccessClient:
    app: FastAPI
    database: Database
    password: str

    def call(
        self,
        path: str,
        *,
        method: str = "GET",
        data: Mapping[str, object] | None = None,
        cookie: str = "",
        csrf: str = "",
        revision: str = "",
        unchanged: str = "",
        origin: str = ORIGIN,
        host: str = "wavecounter.test",
        scheme: str = "https",
        client: str = "192.0.2.1",
    ) -> HttpResult:
        headers = {"host": host}
        if method != "GET" and origin:
            headers["origin"] = origin
        if cookie:
            headers["cookie"] = cookie
        if csrf:
            headers["x-csrf-token"] = csrf
        if revision:
            headers["if-match"] = revision
        if unchanged:
            headers["if-none-match"] = unchanged
        if data is not None:
            headers["content-type"] = "application/json"
        result = request(
            self.app,
            "/api/v1" + path,
            method=method,
            body=json.dumps(data).encode() if data is not None else b"",
            headers=tuple((key.encode(), value.encode()) for key, value in headers.items()),
            scheme=scheme,
            client=client,
        )
        checks.assertEqual(result.headers["cache-control"], "no-store")
        return result

    def sign_in(self, role: str) -> tuple[str, str]:
        response = self.call(
            "/auth/login", method="POST", data={"username": role, "password": self.password}
        )
        checks.assertEqual(response.status, 200)
        raw = response.headers["set-cookie"]
        for part in ("__Host-wavecounter-user=", "HttpOnly", "Secure", "Path=/", "SameSite=strict"):
            checks.assertIn(part, raw)
        checks.assertNotIn("Domain=", raw)
        return raw.split(";", 1)[0], str(json.loads(response.body)["csrf_token"])


@pytest.fixture
def access(tmp_path: Path) -> AccessClient:
    settings = Settings(database_path=tmp_path / "auth.sqlite3", auth_origin=ORIGIN)
    app = create_app(settings)
    database = open_database(settings)
    app.state.database = database
    secret = token_urlsafe(24)
    # Keep fixtures synthetic and generate passwords anew for each test run.
    roles: tuple[Role, ...] = ("admin", "operator", "viewer")
    for role in roles:
        provision_user(database, role, secret, role)
    return AccessClient(app, database, secret)


def test_staff_roles_logout_account_revocation_and_csrf(access: AccessClient) -> None:
    path = "/devices/" + str(uuid4())
    label = {"label": "Roles tablet"}
    checks.assertEqual(access.call("/auth/session").status, 401)
    checks.assertEqual(access.call(path, method="PUT", data=label).status, 401)
    for role in ("operator", "viewer"):
        cookie, csrf = access.sign_in(role)
        checks.assertEqual(
            json.loads(access.call("/auth/session", cookie=cookie).body)["user"]["role"], role
        )
        for _ in range(5):
            checks.assertEqual(access.call(path, cookie=cookie).status, 403)
            checks.assertEqual(
                access.call(path, method="PUT", data=label, cookie=cookie, csrf=csrf).status, 403
            )

    cookie, csrf = access.sign_in("admin")
    _, other_csrf = access.sign_in("admin")
    for _ in range(5):
        for proof in ("", "different", other_csrf):
            checks.assertEqual(
                access.call(path, method="PUT", data=label, cookie=cookie, csrf=proof).status, 403
            )
        checks.assertEqual(
            access.call(
                path,
                method="PUT",
                data=label,
                cookie=cookie,
                csrf=csrf,
                origin="https://other.test",
            ).status,
            403,
        )
        checks.assertEqual(
            access.call(path, method="PUT", data=label, cookie=cookie, csrf=csrf, origin="").status,
            403,
        )
    checks.assertEqual(access.call(path, cookie=cookie).status, 404)
    checks.assertEqual(
        access.call(path, method="PUT", data=label, cookie=cookie, csrf=csrf).status, 201
    )
    checks.assertEqual(
        access.call(path, method="PUT", data=label, cookie=cookie, csrf=csrf).status, 200
    )
    checks.assertEqual(
        access.call(path, method="PUT", data={"label": "Other"}, cookie=cookie, csrf=csrf).status,
        409,
    )
    checks.assertEqual(access.call("/auth/logout", method="POST", cookie=cookie).status, 403)
    logged_out = access.call("/auth/logout", method="POST", cookie=cookie, csrf=csrf)
    checks.assertEqual(logged_out.status, 204)
    checks.assertIn("Max-Age=0", logged_out.headers["set-cookie"])
    checks.assertEqual(access.call("/auth/logout", method="POST", cookie=cookie).status, 204)
    checks.assertEqual(access.call("/auth/session", cookie=cookie).status, 401)
    viewer, _ = access.sign_in("viewer")
    disable_user(access.database, "viewer")
    checks.assertEqual(access.call("/auth/session", cookie=viewer).status, 401)
    denied = access.call(
        "/auth/login", method="POST", data={"username": "viewer", "password": access.password}
    )
    missing = access.call(
        "/auth/login", method="POST", data={"username": "missing", "password": access.password}
    )
    checks.assertTrue(denied.status == missing.status == 401)
    checks.assertEqual(
        json.loads(denied.body)["error"]["code"], json.loads(missing.body)["error"]["code"]
    )


def test_enrollment_rotation_concurrency_and_revocation(access: AccessClient) -> None:
    admin, csrf = access.sign_in("admin")
    path = "/devices/" + str(uuid4())
    other_device = "/devices/" + str(uuid4())
    checks.assertEqual(
        access.call(
            other_device, method="PUT", data={"label": "Other tablet"}, cookie=admin, csrf=csrf
        ).status,
        201,
    )
    checks.assertEqual(
        access.call(
            path, method="PUT", data={"label": "First tablet"}, cookie=admin, csrf=csrf
        ).status,
        201,
    )
    initial = access.call(path + "/credential", cookie=admin).headers["etag"]

    def issue(etag: str) -> HttpResult:
        return access.call(
            path + "/enrollment", method="POST", cookie=admin, csrf=csrf, revision=etag
        )

    def redeem(code: str) -> HttpResult:
        return access.call(path + "/enroll", method="POST", data={"code": code})

    checks.assertEqual(issue("").status, 428)
    first = issue(initial)
    checks.assertEqual(first.status, 201)
    checks.assertEqual(issue(initial).status, 412)
    second = issue(first.headers["etag"])
    checks.assertEqual(second.status, 201)
    checks.assertEqual(redeem(json.loads(first.body)["code"]).status, 401)
    code = str(json.loads(second.body)["code"])
    checks.assertEqual(
        access.call(other_device + "/enroll", method="POST", data={"code": code}).status, 401
    )
    with access.database.connection() as connection:
        checks.assertEqual(
            connection.execute("SELECT code_digest FROM device_enrollments").fetchall(),
            [(sha256(code.encode()).digest(),)],
        )
    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(redeem, (code, code)))
    checks.assertEqual(sorted(result.status for result in responses), [200, 401])
    result = next(result for result in responses if result.status == 200)
    tablet = result.headers["set-cookie"].split(";", 1)[0]
    checks.assertTrue(tablet.startswith("__Host-wavecounter-device="))
    with access.database.connection() as connection:
        checks.assertEqual(
            connection.execute(
                "SELECT token_digest FROM auth_sessions WHERE device_id IS NOT NULL"
            ).fetchall(),
            [(sha256(tablet.split("=", 1)[1].encode()).digest(),)],
        )
    checks.assertEqual(access.call("/auth/session", cookie=tablet).status, 401)
    checks.assertEqual(access.call("/devices/me/session", cookie=admin).status, 401)
    checks.assertEqual(access.call(path, cookie=tablet).status, 401)
    reload = access.call("/devices/me/session", cookie=tablet)
    checks.assertEqual(reload.status, 200)
    checks.assertEqual(json.loads(reload.body)["csrf_token"], json.loads(result.body)["csrf_token"])
    revision = second.headers["etag"]
    for transition in ("credential_rotated", "revoked"):
        with access.database.transaction() as connection:
            connection.execute(
                "UPDATE devices SET last_seen_at = created_at, online = 1 WHERE device_id = ?",
                (path.split("/")[-1],),
            )
        if transition == "credential_rotated":
            next_code = issue(revision)
            checks.assertEqual(next_code.status, 201)
            checks.assertEqual(access.call("/devices/me/session", cookie=tablet).status, 401)
            tablet = (
                redeem(json.loads(next_code.body)["code"]).headers["set-cookie"].split(";", 1)[0]
            )
            checks.assertEqual(access.call("/devices/me/session", cookie=tablet).status, 200)
        else:
            checks.assertEqual(
                access.call(path, method="DELETE", cookie=admin, csrf=csrf).status, 204
            )
            checks.assertEqual(
                access.call(path, method="DELETE", cookie=admin, csrf=csrf).status, 204
            )
            checks.assertEqual(access.call("/devices/me/session", cookie=tablet).status, 401)
            checks.assertEqual(issue(next_code.headers["etag"]).status, 409)
    with access.database.connection() as connection:
        events = connection.execute(
            "SELECT payload_json FROM domain_events ORDER BY rowid"
        ).fetchall()
        checks.assertEqual(
            [json.loads(event[0])["reason"] for event in events],
            [
                "credential_rotated",
                "revoked",
            ],
        )
        actions = connection.execute("SELECT action FROM audit_logs").fetchall()
        checks.assertEqual(actions.count(("device.revoked",)), 1)
        checks.assertEqual(actions.count(("device.enrolled",)), 2)
        checks.assertEqual(
            connection.execute("SELECT COUNT(*) FROM device_enrollments").fetchone(), (0,)
        )


def test_expiry_and_request_limits(access: AccessClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("wavecounter.auth_api.monotonic", lambda: 120.0)
    admin, csrf = access.sign_in("admin")
    path = "/devices/" + str(uuid4())
    checks.assertEqual(
        access.call(
            path, method="PUT", data={"label": "Expiry tablet"}, cookie=admin, csrf=csrf
        ).status,
        201,
    )
    etag = access.call(path + "/credential", cookie=admin).headers["etag"]
    issued = access.call(
        path + "/enrollment", method="POST", cookie=admin, csrf=csrf, revision=etag
    )
    checks.assertEqual(issued.status, 201)
    with access.database.transaction() as connection:
        for sql in (
            """UPDATE device_enrollments SET created_at = '2000-01-01T00:00:00.000Z',
               expires_at = '2000-01-02T00:00:00.000Z'""",
            """UPDATE auth_sessions SET created_at = '2000-01-01T00:00:00.000Z',
               expires_at = '2000-01-02T00:00:00.000Z'""",
        ):
            connection.execute(sql)
    checks.assertEqual(access.call("/auth/session", cookie=admin).status, 401)
    checks.assertEqual(access.call(path, method="DELETE", cookie=admin, csrf=csrf).status, 401)
    checks.assertEqual(
        access.call(
            path + "/enroll", method="POST", data={"code": json.loads(issued.body)["code"]}
        ).status,
        401,
    )
    checks.assertEqual(
        access.call("/auth/login", method="POST", data={"password": "x" * 4096}).status, 413
    )
    checks.assertEqual(access.call("/auth/session", scheme="http", cookie=admin).status, 403)
    checks.assertEqual(access.call("/auth/session", host="other.test", cookie=admin).status, 403)

    payload = {"code": token_urlsafe(24)}
    for _ in range(12):
        checks.assertEqual(
            access.call(path + "/enroll", method="POST", data=payload, client="192.0.2.2").status,
            401,
        )
    limited = access.call(path + "/enroll", method="POST", data=payload, client="192.0.2.2")
    checks.assertEqual(limited.status, 429)
    checks.assertEqual(limited.headers["retry-after"], "60")
    checks.assertEqual(
        access.call(path + "/enroll", method="POST", data=payload, client="192.0.2.3").status, 401
    )
    with access.database.connection() as connection:
        checks.assertEqual(
            connection.execute(
                "SELECT COUNT(*) FROM auth_sessions WHERE device_id IS NOT NULL"
            ).fetchone(),
            (0,),
        )
