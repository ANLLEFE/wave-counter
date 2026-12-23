# Error contract

**Status.** Phase 1.6 implementation contract. See the [canonical requirements](../../REQUIREMENTS.md), [architecture](../../ARCHITECTURE.md), and [traceability matrix](../validation/traceability-matrix.md). Values marked provisional require confirmation.

## Representation

JSON errors use the following shape. `details` is optional and limited to safe field paths and stable issue identifiers. `retryable` means the same logical request can be tried after the stated recovery condition and does not guarantee success.

```json
{
  "error": {
    "code": "VALIDATION_FAILED",
    "message": "Check the highlighted fields.",
    "request_id": "c5e2dde3-2088-4254-9ef9-4eb3ca60f86d",
    "retryable": false,
    "details": [{"field": "payload.config_version", "issue": "positive_integer_required"}]
  }
}
```

Assign a server-generated UUIDv4 per request at the trusted boundary. Propagate it to the app and set `X-Request-ID` on responses, including proxy-generated errors where configurable. Ignore inbound correlation IDs from untrusted clients. Batch item errors use the same inner `error` object and request ID, plus a sibling `http_status` in the item result. A client without a server response may generate a local correlation ID and label it as local. Clients branch on codes, and message text can be localized. Logs may include IDs, codes, latency, and redacted actor references. Never send stack traces, SQL, filesystem paths, credentials, raw values, or personal content.

## HTTP errors

| Status | Code | Safe message | Retry conditions |
| --- | --- | --- | --- |
| 400 | `BAD_REQUEST` | The request could not be read. | Correct malformed JSON or multipart framing. |
| 401 | `UNAUTHENTICATED` | Sign in or re-enroll the device. | Check session status. Re-enroll an expired or invalid device session before retry. |
| 403 | `FORBIDDEN` | This action is unavailable for this account or device. | Change authorization. Includes failed CSRF checks. |
| 404 | `NOT_FOUND` | The resource is unavailable. | Verify identity or scope. Avoid revealing inaccessible objects. |
| 409 | `EVENT_CONFLICT` | The event ID is already in use. | Quarantine conflicting input. Keep the original UUID. |
| 409 | `CONFIG_UNKNOWN` | The event refers to an unavailable configuration revision. | Verify device and revision. Hold the item for operator review. |
| 409 | `DEVICE_CONFLICT` | The device cannot be modified in its current state. | Verify registration or revocation status. |
| 409 | `UPLOAD_CONFLICT` | This recording ID has different upload metadata or content. | Inspect the original upload. A different clip needs a new UUID. |
| 409 | `UPLOAD_IN_PROGRESS` | An upload with this ID is still being processed. | Poll recording status or wait for `Retry-After` before retry. |
| 409 | `RECORDING_ALREADY_COMMITTED` | This recording was already saved. | Reconcile status. Removal requires the authorized deletion flow. |
| 409 | `NOT_READY` | The recording is still being prepared. | Poll status if pending. |
| 410 | `RECORDING_DELETED` | This recording is no longer available. | An expired or deleted upload ID cannot be reused. |
| 410 | `UPLOAD_ABANDONED` | This upload was abandoned. | Treat the UUID as terminal and discard local bytes. |
| 410 | `EVENT_RETIRED` | This event can no longer be ingested. | Retain the blocked event for operator reconciliation. |
| 410 | `EVENT_TOO_OLD` | This event falls before the active retention window. | Retain the blocked event for operator reconciliation. |
| 412 | `VERSION_CONFLICT` | The resource changed. Refresh before editing again. | Fetch current data and resolve edits. |
| 413 | `BODY_TOO_LARGE` | The request exceeds the permitted size. | Split batch or capture within the upload limit. |
| 415 | `UNSUPPORTED_MEDIA` | This media format is unsupported. | Choose a supported format and retake. |
| 416 | `INVALID_RANGE` | The requested byte range is unavailable. | Request a valid range. |
| 422 | `VALIDATION_FAILED` | Check the highlighted fields. | Correct semantic errors. Includes malformed media, bad geometry, clock bounds, and unsupported event versions. |
| 428 | `PRECONDITION_REQUIRED` | Supply the current resource version. | Fetch the latest ETag. |
| 429 | `RATE_LIMITED` | Too many requests. Try again shortly. | Honor `Retry-After`. |
| 500 | `INTERNAL_ERROR` | The operation could not be completed. | Treat commit as unknown for writes. Reconcile before a bounded retry with the same key. |
| 502, 504 | `UPSTREAM_UNAVAILABLE` | The service did not respond in time. | Same ambiguous-write handling as 500. |
| 503 | `DATABASE_BUSY` | The data store is busy. Try again shortly. | Honor `Retry-After`. Retry the same logical request. |
| 503 | `SERVICE_UNAVAILABLE` | The service is temporarily unavailable. | Honor `Retry-After` when present. Probe with bounded backoff. |
| 507 | `STORAGE_FULL` | Storage is full. Ask the operator to free space. | Retain queued counts and eligible drafts. Probe after backoff and retry when storage recovers. |

Return `retryable: true` for temporary processing/availability codes, 429 and 507. For `INTERNAL_ERROR` use `false` as the conservative default, and still reconcile ambiguous writes. Other HTTP codes use `false`. Streaming playback errors after headers become transport failures. If a proxy cannot emit the JSON format or the response cannot be parsed, preserve the status and handle the write outcome as unknown.

## Browser errors

| Code | User message | Recovery |
| --- | --- | --- |
| `CAMERA_PERMISSION` | Allow camera access to start counting. | Show instructions and reacquire through the camera owner after permission changes. |
| `MIC_PERMISSION` | Allow microphone access to record with sound. | Return to consent and retry after an explicit action. Counting can continue. |
| `CAMERA_UNAVAILABLE` | The camera is unavailable. | Pause affected consumers and reacquire one shared stream. |
| `MODEL_INIT_FAILED` | Vision could not start. | Identify the affected feature. Retry with a bounded budget or request operator action. |
| `RECORDER_UNSUPPORTED` | This browser cannot record a supported format. | Use a supported browser or negotiated format. |
| `RECORDING_FAILED` | The recording did not finish. Retake it. | Clean up and start a new attempt. Reject partial output. |
| `NETWORK_UNAVAILABLE` | Connection interrupted. | Keep queued counts, reconcile saves, and retry with backoff. |
| `LOCAL_STORAGE_FULL` | Counts cannot be saved on this tablet. | Pause acceptance of new counts, preserve the existing queue, and show operator recovery. |
