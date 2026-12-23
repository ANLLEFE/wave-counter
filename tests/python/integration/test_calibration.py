import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, cast
from unittest import TestCase
from uuid import uuid4

import pytest
from pydantic import ValidationError
from test_auth import AccessClient
from test_auth import access as access

from wavecounter.calibration import CameraSpec

CHECK = TestCase()


def spec() -> dict[str, Any]:
    return cast(
        dict[str, Any], json.loads(Path("tests/fixtures/calibration/spec.json").read_text())
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("roi", [[0, 0], [1, 1], [1, 0], [0, 1]]),
        ("gesture_roi", [[0, 0], [0, 1], [0, 0], [1, 0]]),
        ("gesture_roi", [[0, 0], [1, 0], [0.5, 0], [0, 1]]),
        ("gesture_roi", [[0, 0], [1, 0], [1.1, 1]]),
        ("gesture_roi", [[0, 0], [1, 0], [0.1000001, 1]]),
        ("roi", [[0, 0], [1, 0], [1, 1], [0.5, 0.5], [0, 1]]),
        ("lines", {"a": [[0.4, 0.1], [0.7, 0.9]], "b": [[0.6, 0.1], [0.3, 0.9]]}),
        ("lines", {"a": [[0.1, 0.1], [0.9, 0.1]], "b": [[0.6, 0.1], [0.6, 0.9]]}),
        ("lines", {"a": [[0.4, 0.2], [0.4, 0.9]], "b": [[0.6, 0.1], [0.6, 0.9]]}),
        ("lines", {"a": [[0.105, 0.1], [0.105, 0.9]], "b": [[0.6, 0.1], [0.6, 0.9]]}),
        ("line_hysteresis", 0.1),
        ("tracking_timeout_ms", 4000),
        ("schema_version", True),
        ("orientation", {"clockwise_degrees": False, "mirror_preview": False}),
        ("extra", True),
    ],
)
def test_invalid_geometry_or_closed_schema(field: str, value: object) -> None:
    payload = spec()
    payload[field] = value
    with pytest.raises(ValidationError):
        CameraSpec.model_validate(payload)


def test_valid_concave_roi_and_independent_gesture_zone() -> None:
    payload = spec()
    payload["roi"] = [[0, 0], [1, 0], [1, 1], [0.75, 0.8], [0.7, 0.9], [0, 0.9]]
    payload["lines"] = {"a": [[0.2, 0], [0.2, 0.9]], "b": [[0.6, 0], [0.6, 0.9]]}
    payload["gesture_roi"] = [[0.8, 0.9], [1, 1], [0.8, 1]]
    CHECK.assertEqual(CameraSpec.model_validate(payload).model_dump(), payload)


def test_publish_permissions_conflicts_and_tablet_retrieval(access: AccessClient) -> None:
    admin, csrf = access.sign_in("admin")
    operator, operator_csrf = access.sign_in("operator")
    viewer, viewer_csrf = access.sign_in("viewer")
    device, other = ("/devices/" + str(uuid4()) for _ in range(2))
    for path in (device, other):
        registered = access.call(
            path, method="PUT", data={"label": "Calibration tablet"}, cookie=admin, csrf=csrf
        )
        CHECK.assertEqual(registered.status, 201)
    target = device + "/camera-config"
    CHECK.assertEqual(access.call(target).status, 401)
    CHECK.assertEqual(access.call(target, cookie=viewer).status, 403)
    empty = access.call(target, cookie=operator)
    CHECK.assertEqual(empty.status, 404)
    CHECK.assertEqual(empty.headers["etag"], '"camera-0"')

    def publish(
        data: dict[str, Any],
        tag: str = '"camera-0"',
        owner: str = operator,
        proof: str = operator_csrf,
    ) -> int:
        return access.call(
            target, method="PUT", data=data, cookie=owner, csrf=proof, revision=tag
        ).status

    CHECK.assertEqual(publish(spec(), owner=viewer, proof=viewer_csrf), 403)
    CHECK.assertEqual(publish(spec(), proof="bad"), 403)
    CHECK.assertEqual(publish(spec(), tag=""), 428)
    invalid = spec()
    invalid["roi"] = [[0, 0], [1, 1], [1, 0], [0, 1]]
    CHECK.assertEqual(publish(invalid), 422)
    first = spec()
    alternative = spec()
    alternative["entry_order"] = "b_then_a"
    with ThreadPoolExecutor(2) as pool:
        CHECK.assertEqual(sorted(pool.map(publish, [first, alternative])), [201, 412])
    latest = access.call(target, cookie=admin)
    CHECK.assertEqual(publish(json.loads(latest.body)["config"], '"camera-1"'), 200)

    tag = access.call(device + "/credential", cookie=admin).headers["etag"]
    issued = access.call(
        device + "/enrollment", method="POST", cookie=admin, csrf=csrf, revision=tag
    )
    enrolled = access.call(
        device + "/enroll", method="POST", data={"code": json.loads(issued.body)["code"]}
    )
    tablet = enrolled.headers["set-cookie"].split(";", 1)[0]
    CHECK.assertEqual(access.call(target, cookie=tablet).status, 200)
    CHECK.assertEqual(access.call(target, cookie=tablet, unchanged='"camera-1"').status, 304)
    CHECK.assertEqual(access.call(other + "/camera-config", cookie=tablet).status, 404)
    CHECK.assertEqual(publish(spec(), owner=tablet), 401)

    next_spec = json.loads(latest.body)["config"]
    next_spec["orientation"]["mirror_preview"] = True
    CHECK.assertEqual(publish(next_spec, '"camera-1"'), 200)
    CHECK.assertEqual(access.call(target, cookie=tablet).headers["etag"], '"camera-2"')
    CHECK.assertEqual(access.call(device, method="DELETE", cookie=admin, csrf=csrf).status, 204)
    CHECK.assertEqual(access.call(target, cookie=tablet).status, 401)
    CHECK.assertEqual(publish(next_spec, '"camera-2"'), 409)
    with access.database.connection() as connection:
        CHECK.assertEqual(
            connection.execute(
                "SELECT config_version FROM camera_configurations ORDER BY config_version"
            ).fetchall(),
            [(1,), (2,)],
        )
        CHECK.assertEqual(
            connection.execute(
                "SELECT count(*) FROM audit_logs WHERE action = 'calibration.published'"
            ).fetchone(),
            (2,),
        )
        CHECK.assertEqual(
            connection.execute(
                "SELECT count(*) FROM domain_events WHERE event_type = 'configuration.updated'"
            ).fetchone(),
            (2,),
        )


def test_presets_are_scoped_and_do_not_change_published_revisions(access: AccessClient) -> None:
    admin, csrf = access.sign_in("admin")
    device = "/devices/" + str(uuid4())
    CHECK.assertEqual(
        access.call(
            device, method="PUT", data={"label": "Named presets"}, cookie=admin, csrf=csrf
        ).status,
        201,
    )
    current = device + "/camera-config"
    profiles = device + "/camera-profiles"
    named = {"name": "Front door", "config": spec()}
    made = access.call(profiles, method="POST", data=named, cookie=admin, csrf=csrf)
    CHECK.assertEqual(made.status, 201)
    CHECK.assertEqual(made.headers["etag"], '"profile-1"')
    item = profiles + "/" + json.loads(made.body)["profile_id"]
    CHECK.assertEqual(len(json.loads(access.call(profiles, cookie=admin).body)), 1)
    CHECK.assertEqual(access.call(current, cookie=admin).status, 404)
    CHECK.assertEqual(
        access.call(
            current, method="PUT", data=spec(), cookie=admin, csrf=csrf, revision='"camera-0"'
        ).status,
        201,
    )
    named["name"] = "New name"
    edited = access.call(
        item, method="PUT", data=named, cookie=admin, csrf=csrf, revision='"profile-1"'
    )
    CHECK.assertEqual(edited.headers["etag"], '"profile-2"')
    CHECK.assertEqual(
        access.call(item, method="DELETE", cookie=admin, csrf=csrf, revision='"profile-1"').status,
        412,
    )
    CHECK.assertEqual(
        access.call(item, method="DELETE", cookie=admin, csrf=csrf, revision='"profile-2"').status,
        204,
    )
    CHECK.assertEqual(access.call(current, cookie=admin).headers["etag"], '"camera-1"')
