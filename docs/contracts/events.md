# Event contracts

**Status.** Phase 1.6 implementation contract. See the [canonical requirements](../../REQUIREMENTS.md), [architecture](../../ARCHITECTURE.md), and [traceability matrix](../validation/traceability-matrix.md). Values marked provisional require confirmation.

## Envelope and validation

| Field | Contract |
| --- | --- |
| `event_id` | Required canonical lowercase UUIDv4. Generate once per event and preserve on replay. |
| `schema_version` | Required integer `1`. Reject unsupported versions. |
| `type` | Required enum from the table below. |
| `occurred_at` | Required UTC timestamp in `YYYY-MM-DDTHH:MM:SS.sssZ`. Device time for crossings and server time for server transitions. |
| `device_id` | Required canonical lowercase UUIDv4 except `system.warning`, which uses explicit `null` for a system-wide warning. |
| `payload` | Required closed object. Only fields listed for that type are allowed. |
| `received_at` | Server-assigned UTC timestamp in persisted representations. Forbidden on ingestion. For server events it equals `occurred_at`. |

| Type | Producer and durable boundary | Payload and rules |
| --- | --- | --- |
| `person.entered` | Tablet after a confirmed two-line crossing. Persist in `counting_events`. | `{config_version: positive integer}`. Line order maps to entry under that revision. |
| `person.exited` | Tablet after a confirmed crossing in the opposite direction. Persist in `counting_events`. | `{config_version: positive integer}`. Same validation as entry. |
| `device.connected` | Server when an authenticated new heartbeat moves a provisioned device from offline to online. | `{}` |
| `device.disconnected` | Server when a presence sweep commits an online-to-offline transition, an online device is revoked, or enrollment issuance invalidates an online session. | `{reason: "heartbeat_timeout" or "revoked" or "credential_rotated"}` |
| `configuration.updated` | Server in the transaction that publishes a camera revision. | `{config_version: positive integer}` |
| `recording.uploaded` | Server in the transaction marking durable media ready. | `{recording_id: UUIDv4}` |
| `recording.deleted` | Server after file removal and durable deletion finalization. | `{recording_id: UUIDv4, reason: "operator" or "retention"}` |
| `system.warning` | Server on entry to an operational warning condition. | `{code: "LOW_STORAGE" or "DATABASE_UNAVAILABLE" or "MEDIA_RECONCILIATION_REQUIRED"}`. Coalesce repeated observations while a condition remains active. Persist when SQLite is writable and retain operational logs when unavailable. |

```json
{
  "event_id": "f5be9fd0-fa3a-437f-a2be-644d09a7a5ed",
  "schema_version": 1,
  "type": "person.entered",
  "occurred_at": "2026-12-22T08:30:00.125Z",
  "device_id": "850860dd-b804-4467-aaa1-8ec5bac79729",
  "payload": {"config_version": 3}
}
```

- Only the authenticated owning device can ingest counts. Derive ownership from authentication and require the envelope identity to match. Require a known published camera revision for the device. Accept an older published revision for an offline event under [synchronization rules](synchronization.md).
- Match live replays on UUID and canonical typed values of every submitted envelope field. Preserve the first receipt time. Reusing the UUID with a changed field returns `EVENT_CONFLICT`. An existing UUID owned by a different device produces the same generic conflict and no stored data. A retired UUID returns `EVENT_RETIRED` without historical fields. Single and batch APIs share this behavior.
- Persist operational events in `domain_events` alongside the corresponding state mutation in one transaction. Generate their UUIDs server-side. Real transitions, state preconditions, and capture of the event within the committing transaction prevent duplicate rows. The two producer stores use separate UUID namespaces for validation and lookup. Any future combined cursor must include source identity and a server sequence.
- Keep tracker IDs in memory, scoped to the device's current camera session. Reset them on stream or calibration changes. Exclude tracking IDs, geometry anchors, frames, landmarks, and biometric or personal identifiers from event payloads and telemetry.

## Delivery and reconnection

Use HTTPS REST for submission, reads, and reconciliation. No WebSocket is proposed for v1. Poll the latest camera revision with `If-None-Match`, fetch bounded analytics/list snapshots, and drain the local queue after reconnect. Refresh from the last loaded filters after reconnect. Use the recording status endpoint for a known upload UUID. V1 offers current-state recovery and persisted history for server-side operations. It offers no client-visible operational event replay feed.

Gesture candidates, overlay tracks, countdown ticks, local permission states, upload progress, and network indicators are transient UI events. Rebuild them from the current browser session and API state. If a later ADR justifies push, add an authorized cursor-based replay or snapshot protocol with explicit retention and gap handling. A socket reconnect alone cannot resolve missed events.
