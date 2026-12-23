# REST API contract

**Status.** Phase 1.6 implementation contract. See the [canonical requirements](../../REQUIREMENTS.md), [architecture](../../ARCHITECTURE.md), and [traceability matrix](../validation/traceability-matrix.md). Values marked provisional require confirmation.

## Common conventions

- Require trusted HTTPS. JSON uses UTF-8 and closed objects with all listed fields required unless marked optional. Reject unknown fields, non-finite values and out-of-range integers. UUID means canonical lowercase UUIDv4. UTC is `YYYY-MM-DDTHH:MM:SS.sssZ`. Use parameter lengths and body limits enforced at both proxy and app. Positive counters and byte values must fit the interoperable JSON integer range and deployment caps.
- `A`, `O`, `V` mean signed-in administrator, operator and viewer. Operators can manage calibration and recordings. Viewers can read count analytics. `D` means active enrolled device authenticated by its separate managed browser session cookie. Device reads and writes are scoped to its own ID. User roles and account/device revocation are checked on each request. Protect user cookies with `Secure`, `HttpOnly` and an appropriate `SameSite` policy. Unsafe user and device cookie-auth requests require same-origin and a session-bound `X-CSRF-Token` header. Enforce same-origin for login and enrollment. Keep user and device sessions separate. Resolve device mutations with the device session and management mutations with the user session. Mixed-scope reads use an authorized admin/operator session when available, otherwise verify device ownership. Prefer same-origin deployment and keep credentials and media out of logs and caches. Do not allow caller-supplied roles or ownership.
- Bounded defaults and hard limits are deployment inputs. A path may have no body or query, represented by `—`. Error statuses use the [error envelope](errors.md#representation) when a response body is possible. All routes inherit `429`, `500`, `502`, `503`, `504`. Protected routes also inherit `401` and `403`. Body-bearing routes inherit `400`, `413`, `422`. Routes with query/path inputs may return `422`. Object-scoped routes return `404` for missing or out-of-scope resources unless specified otherwise. `507 STORAGE_FULL` applies to persistent writes. An unavailable DB can yield `503 DATABASE_BUSY` for any DB-dependent operation. `Retry-After` uses seconds when supplied. Request IDs appear on all responses.
- GET is read-only and safe to retry. Conditional edits listed below require a strong `If-Match`. Missing header is `428`. A stale version returns `412`. After a lost edit response, fetch the resource and compare before retrying. Never replay an edit against an automatically refreshed revision.
- Recording lists use opaque validated cursors containing the sort key and bound to filters and caller scope. Sort by `(uploaded_at DESC, recording_id DESC)`. Optional `limit` is a positive integer with a configured default and hard cap. `next_cursor: null` means no next page. `from` is inclusive and `to` exclusive. New recordings and deletion may change subsequent views. Refresh from page one to see new uploads. Analytics returns one bounded range with UTC-aligned buckets and includes empty bucket intersections as zeroes.

## Shared schemas

The following notation uses `?` for an optional field and `T|null` for a required nullable field. Enumerations are quoted. Fields use the same names on the wire across the related contracts.

| Name | Fields and validation |
| --- | --- |
| `User` | `{user_id:UUID, username:string, role:"admin" or "operator" or "viewer"}`. Login name 1–64 lowercase ASCII letters, digits, `.`, `_`, or `-`. |
| `Device` | `{device_id:UUID, label:string, created_at:UTC, last_seen_at:UTC|null, online:boolean, revoked_at:UTC|null}`. Label 1–80 characters after trimming. |
| `Count` | Exact [crossing event envelope](events.md#envelope-and-validation), with no `received_at`. |
| `Receipt` | `{event_id:UUID, outcome:"stored" or "duplicate", received_at:UTC}`. A duplicate retains first receipt time. |
| `BatchResult` | `{results:[{index:nonnegative integer,event_id:UUID|null, outcome:"stored" or "duplicate",received_at:UTC} or {index:nonnegative integer,event_id:UUID|null,outcome:"rejected",http_status:integer,error:Error}]}`. Every input position has one result. Accepted results carry the UUID. Rejected results carry a valid input UUID when available and `null` otherwise. `Error` is the inner object defined in [errors](errors.md). |
| `CameraSpec`, `CameraConfig` | `CameraSpec` is the closed [calibration schema](calibration.md#schema). `CameraConfig` is `{device_id:UUID,config_version:positive integer,created_at:UTC,config:CameraSpec}`. |
| `UploadMetadata` | `{mime_type:string,size_bytes:positive integer,sha256:string,consent:{accepted_at:UTC,notice_version:string}}`. Digest is 64 lowercase hexadecimal characters of file bytes. Notice version is 1–64 characters and must match the served notice. `accepted_at` must pass first-seen timestamp checks. |
| `Recording` | `{recording_id:UUID,device_id:UUID,mime_type:string,size_bytes:positive integer,duration_ms:positive integer,uploaded_at:UTC,expires_at:UTC}`. Duration is from verified media. Status is available through `RecordingStatus`. |
| `RecordingStatus` | Tagged union `{status:"ready",recording:Recording}` or `{recording_id:UUID,status:"pending" or "deleting"}` or `{recording_id:UUID,status:"deleted",deleted_at:UTC}` or `{recording_id:UUID,status:"abandoned",abandoned_at:UTC}`. No storage path, consent details, or media digest. |
| `Policy`, `Settings` | `Policy` is `{upload_max_bytes:positive integer,accepted_mime_types:[string],duration_tolerance_ms:positive integer,notice_version:string,recording_retention_seconds:positive integer|null,count_event_retention_seconds:positive integer|null,heartbeat_interval_seconds:positive integer,heartbeat_stale_seconds:positive integer,heartbeat_retention_seconds:positive integer,audit_retention_seconds:positive integer,domain_event_retention_seconds:positive integer,batch_max_items:positive integer,batch_max_bytes:positive integer,max_future_skew_seconds:positive integer,queue_max_items:positive integer,queue_max_bytes:positive integer}`. `Settings` is `{revision:positive integer,updated_at:UTC,policy:Policy}`. MIME list is nonempty, unique and from a server-controlled allowlist, and notice version must resolve in the approved notice catalog. Stale time exceeds heartbeat interval. Heartbeat retention exceeds the entire accepted heartbeat timestamp window. Policy inputs must stay within hard deployment caps and counters must permit at least one event. Duration tolerance must be less than 20 seconds. Null video retention blocks new live saves until policy is explicitly approved and configured. Null count retention disables pruning. Configure those settings only after the deployment approval described in [ADR 0003](../adr/0003-upload-recovery-and-retention.md). |

## Authentication, device registration, and heartbeat

Provision users and roles through controlled administration. Device enrollment follows [ADR 0002](../adr/0002-device-enrollment-and-consent.md). Admin issuance and redemption return `Cache-Control: no-store`. Both user and device session cookies are opaque, host-only, Secure and HttpOnly with an appropriate SameSite policy. Return a session-bound CSRF token to the authorized app. Keep secrets out of URLs, app storage, logs and caches. A failed enrollment returns a generic authentication error.

P2-03 implements login, session, logout, device registration and lookup, credential revision lookup, issuance, redemption, and revocation. Heartbeat and kiosk policy remain assigned to later tasks. The access routes accept requests through the configured origin only. Mutation requests require an exact `Origin` header, with a 4 KiB body cap and a five-second body deadline. Staff and tablet cookies use separate `__Host-` names and SameSite Strict. Browser pages use `/login` or `/admin` for staff and `/kiosk` for enrollment and the device session. Provisioning and account disablement use the local [administration command](../../README.md#provision-staff-and-enroll-a-tablet).

| Method and path | Authorization | Request and validation | Success response | Additional errors and retry behavior |
| --- | --- | --- | --- | --- |
| `POST /auth/login` | Anonymous, same-origin | `{username:string,password:string}`. Validate caps and shape. Generic failure for invalid credentials or disabled account. | `200 {user:User,csrf_token:string,expires_at:UTC}` and session cookie. `Cache-Control: no-store`. | `401` for failed authentication. On timeout check `GET /auth/session` before retrying session issuance. |
| `GET /auth/session` | A/O/V | — | `200 {user:User,csrf_token:string,expires_at:UTC}`. `no-store`. | Common errors. Safe read. |
| `POST /auth/logout` | A/O/V or no active session | Empty body. Enforce CSRF for active session and origin in all cases. | `204`, delete session and clear cookie. | `403` on origin/CSRF failure. Repeated logout succeeds with `204` after prior logout. |
| `PUT /devices/{device_id}` | A | `{label:string}`. Register a durable device ID. | `201 Device` or `200 Device` on matching active registration. | `409 DEVICE_CONFLICT` for differing label or revoked registration. |
| `GET /devices/{device_id}` | A | — | `200 Device`. | Safe read. |
| `POST /devices/{device_id}/enroll` | One-time enrollment code, same-origin | `{code:string}`. Validate expiry and credential revision. Consume once and create a session atomically. | `200 {device:Device,csrf_token:string,expires_at:UTC}` with device cookie. | Generic `401` for invalid, consumed, expired or revoked enrollment. On response loss check the device session before asking an admin for a new code. |
| `GET /devices/me/session` | D | — | `200 {device:Device,csrf_token:string,expires_at:UTC}` with `no-store`. | Safe read. On expiry or revoked session, preserve the original queue and obtain authorized re-enrollment. |
| `GET /devices/{device_id}/credential` | A | — | `200 {credential_revision:positive integer}` with `ETag: "credential-<revision>"`. No secret echoed. | Safe read. |
| `POST /devices/{device_id}/enrollment` | A | Empty body and `If-Match` from the credential resource. Issue a fresh short-lived code and invalidate earlier code/session credentials in the same transaction. | `201 {code:string,expires_at:UTC,credential_revision:positive integer}` with new credential ETag and `no-store`. Return the code once. | `409 DEVICE_CONFLICT` for revoked device, `412`, `428`. On response loss, fetch the revision and issue a fresh code with the updated ETag. |
| `DELETE /devices/{device_id}` | A | Empty body requests logical revocation. | `204`, including previously revoked devices. | Missing device `404`. Revoke sessions and transition online presence in the same transaction. |
| `POST /devices/me/heartbeat` | D | `{heartbeat_id:UUID,client_at:UTC}`. Apply a bounded first-seen clock-age window. Do not buffer obsolete heartbeats offline. | `200 {heartbeat_id:UUID,received_at:UTC,duplicate:boolean}`. | `409 EVENT_CONFLICT` on conflicting ID. Exact replay returns original timestamp and never changes presence. |
| `GET /devices/me/policy` | D | — | `200 {policy_revision:positive integer,upload_max_bytes:positive integer,accepted_mime_types:[string],duration_tolerance_ms:positive integer,notice:{version:string,text:string},heartbeat_interval_seconds:positive integer,batch_max_items:positive integer,batch_max_bytes:positive integer,queue_max_items:positive integer,queue_max_bytes:positive integer}`. | Common errors. Safe read. Render notice as text. |

## Counts, analytics, and calibration

| Method and path | Authorization | Request and validation | Success response | Additional errors and retry behavior |
| --- | --- | --- | --- | --- |
| `POST /counting-events` | D | JSON `Count`. Require matching device, published revision and clock policy. | `201 Receipt` stored or `200 Receipt` duplicate. | `409 EVENT_CONFLICT` or `CONFIG_UNKNOWN`. `410 EVENT_RETIRED` for a pruned UUID or `EVENT_TOO_OLD` for a first-seen event outside active retention. Reuse UUID after ambiguous commit. |
| `POST /counting-events/batch` | D | `{events:[Count candidates]}`. Nonempty and subject to byte/item caps. Validate outer envelope first, then each item independently. Each candidate can fail full `Count` validation and still receive an item rejection. Evaluate repeated IDs in request order. | `200 BatchResult` once the transaction commits, including all-item rejection. | Item `403`, `409`, `410`, `422`. A request-level DB, rate or transport failure yields no valid item receipts. Resend unacknowledged UUIDs only. |
| `GET /analytics/counts` | A/O/V | Query `from:UTC,to:UTC,bucket:"hour" or "day",device_id?:UUID`. Require `from < to` and enforce a range and bucket-count cap. | `200 {from:UTC,to:UTC,bucket:string,device_id:UUID|null,buckets:[{start_at:UTC,end_at:UTC,entered:nonnegative integer,exited:nonnegative integer}]}`. Bucket limits clipped to requested half-open range. | Read-only. Totals reflect committed raw events by occurrence time and may change after offline sync. Counts are directional volumes. |
| `GET /devices/{device_id}/camera-config` | A/O, or owning D | Optional `If-None-Match`. | `200 CameraConfig` with `ETag: "camera-<version>"`, or `304` for matching ETag. | `404` if none published. Response for a known authorized device without a revision includes `ETag: "camera-0"`. |
| `PUT /devices/{device_id}/camera-config` | A/O | `CameraSpec` and `If-Match`. Use `"camera-0"` for first publish. Validate geometry and device active status. | `201 CameraConfig` for first revision, `200 CameraConfig` for updates, with new ETag. | `409 DEVICE_CONFLICT` if revoked, `412`, `428`. Same canonical config with current ETag returns current revision. Rollback publishes content as a new version when it differs from current. |
| `GET /devices/{device_id}/camera-profiles` | A/O | — | `200 CameraProfile[]`, ordered by name and scoped to this device. | A device can hold up to 32 profiles. |
| `POST /devices/{device_id}/camera-profiles` | A/O | `{name,config:CameraSpec}`. Trimmed name 1–64 characters and unique on the device. | `201 CameraProfile`, `ETag: "profile-1"`. | `409` for duplicate name or revoked tablet, `422` at the profile limit. |
| `PUT /devices/{device_id}/camera-profiles/{profile_id}` | A/O | Same body as POST, `If-Match: "profile-<version>"` using the list result. | `200 CameraProfile`, with current or incremented profile ETag. | `409` for duplicate name or revoked tablet, `412`, `428`. |
| `DELETE /devices/{device_id}/camera-profiles/{profile_id}` | A/O | Empty body, with the strong profile `If-Match`. | `204`. Published revisions remain available. | `409` for revoked tablet, `412`, `428`. |

A `CameraProfile` contains `device_id`, `profile_id`, `profile_version`, `name`, `config` and UTC `updated_at`. To publish a preset, load it as a draft and use the current camera ETag with the existing PUT. A profile revision is independent of the camera revision.

```json
{
  "results": [
    {
      "index": 0,
      "event_id": "f5be9fd0-fa3a-437f-a2be-644d09a7a5ed",
      "outcome": "duplicate",
      "received_at": "2026-12-22T08:31:00.000Z"
    },
    {
      "index": 1,
      "event_id": null,
      "outcome": "rejected",
      "http_status": 422,
      "error": {
        "code": "VALIDATION_FAILED",
        "message": "Check the highlighted fields.",
        "request_id": "c5e2dde3-2088-4254-9ef9-4eb3ca60f86d",
        "retryable": false
      }
    }
  ]
}
```

## Recordings

Recording metadata is private. Serve media only through authenticated routes. Validate streamed byte count, digest, declared MIME and actual container, track types and duration with bounded inspection. Reject unsupported or invalid data before publication. Use private staging and generated paths. Rate-limit recording requests and reserve disk headroom. Preserve the identity of an existing ready recording across policy changes if a replay matches. Exact content replay requires byte verification, so prefer status GET after a lost response. A verified first upload must match the active consent and explicitly configured recording policy at publication. Validate device ownership and the evidence submitted by the managed browser. Server validation is limited to metadata and session trust. See [ADR 0002](../adr/0002-device-enrollment-and-consent.md). [OWASP file upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)

| Method and path | Authorization | Request and validation | Success response | Additional errors and retry behavior |
| --- | --- | --- | --- | --- |
| `PUT /recordings/{recording_id}` | D | `multipart/form-data` with one JSON `metadata` part (`UploadMetadata`) and one binary `file` part. No other parts. Validate size, digest, MIME, complete audio/video, duration and consent. Ignore client filename. | `201 Recording` with `Location: /api/v1/recordings/{recording_id}` after commit, `200 Recording` for exact unexpired ready replay. | `409 UPLOAD_CONFLICT` for changed metadata/content or out-of-scope ID, `UPLOAD_IN_PROGRESS` for concurrent publisher, `410 RECORDING_DELETED` for owned expired/deleting/deleted ID, `410 UPLOAD_ABANDONED` for an abandoned UUID, `415`, `507`. `503 SERVICE_UNAVAILABLE` if production recording policy is unset. Compare only canonical metadata fields and verified content. |
| `PUT /recordings/{recording_id}/abandon` | D | Empty body. Atomically cancel a pending upload or create a tombstone for a not-yet-reserved UUID in this device scope. | `200 {recording_id:UUID,status:"abandoned",abandoned_at:UTC}` with the original time on replay. | `409 RECORDING_ALREADY_COMMITTED` if already ready or deleting, `409 UPLOAD_CONFLICT` for another owner, `410 RECORDING_DELETED` after deletion. A committed upload requires authorized deletion. |
| `GET /recordings` | A/O | Optional `device_id:UUID,from:UTC,to:UTC,limit:integer,cursor:string`. Filter by upload time with `from < to` if both provided. | `200 {items:[Recording],next_cursor:string|null}` of ready, unexpired recordings. | Safe read. Invalid cursor/filter is `422`. |
| `GET /recordings/{recording_id}` | A/O, or owning D | — | `200 RecordingStatus` with `Cache-Control: no-store`. | `404` missing/unowned. `410 RECORDING_DELETED` for expired ready media pending retention cleanup. For unexpired `ready`, playback can be temporarily unavailable if its bytes need reconciliation. |
| `GET /recordings/{recording_id}/content` | A/O | Optional HTTP `Range` for a single byte range. Validate before serving. | `200` for whole file or `206` for satisfiable range, with verified `Content-Type`, `Content-Length`, `Accept-Ranges: bytes`, `Cache-Control: private, no-store`, and `Content-Range` for partial content. | `409 NOT_READY` while pending, `410 UPLOAD_ABANDONED` if abandoned, `410 RECORDING_DELETED` when expired/deleting/deleted, `416` with `Content-Range: bytes */<size>` for unsupported or unsatisfiable ranges, `503 SERVICE_UNAVAILABLE` for a ready row with unavailable bytes. Re-authorize each request. |
| `DELETE /recordings/{recording_id}` | A/O | Empty body requests logical deletion and physical cleanup. | `202 {recording_id:UUID,status:"deleting"}` if cleanup remains, or `204` on completed or already deleted. | `409 NOT_READY` while pending. An already abandoned upload returns `204`. If reservation has not yet committed, `404` can race the upload. Reconcile through status. Deletion blocks new reads before physical cleanup. |

```json
{
  "mime_type": "video/webm",
  "size_bytes": 1200000,
  "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
  "consent": {"accepted_at": "2026-12-22T08:30:00.000Z", "notice_version": "notice-1"}
}
```

This metadata illustrates serialization. The digest and MIME are illustrative, and supported formats remain pending tablet and server validation.

## Health and administrative settings

| Method and path | Authorization | Request and validation | Success response | Additional errors and retry behavior |
| --- | --- | --- | --- | --- |
| `GET /health/live` | Local monitor or anonymous through configured HTTPS ingress | — | `200 {status:"live"}`. No dependency check or build details. | Infrastructure failure may prevent a response. Safe read. |
| `GET /health/ready` | A | — | `200 {status:"ready"}` when DB, schema and critical storage are ready for count ingestion. Low media quota alone need not fail readiness. | `503 SERVICE_UNAVAILABLE` or `DATABASE_BUSY`. No internal diagnostics in responses. |
| `GET /admin/settings` | A | — | `200 Settings` and `ETag: "settings-<revision>"`. | Safe read. |
| `PUT /admin/settings` | A | Complete `Policy` and `If-Match`. Validate bounds and linked fields before writing. Audit changed field names and revision. | `200 Settings` with current or incremented ETag. | `412`, `428`. Equivalent current body is a no-op with a matching ETag. Revised recording retention applies to newly finalized recordings. Changes to existing expiry need a separately approved policy. |

## Source and decision review

[Canonical requirements](../../REQUIREMENTS.md) and the [approved architecture](../../ARCHITECTURE.md) supersede the provisional setup assumptions. [ADR 0002](../adr/0002-device-enrollment-and-consent.md) and [ADR 0003](../adr/0003-upload-recovery-and-retention.md) govern device credentials, consent trust, recording abandonment and retention. [MVP extensions](mvp-extensions.md) define the additive scope to sequence during Phase 2. The [readiness report](../validation/foundation-readiness.md) records owner decisions and remaining runtime evidence.
