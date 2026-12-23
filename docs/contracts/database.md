# SQLite database contract

**Status.** Phase 1.6 implementation contract. See the [canonical requirements](../../REQUIREMENTS.md), [architecture](../../ARCHITECTURE.md), and [traceability matrix](../validation/traceability-matrix.md). Values marked provisional require confirmation.

## Entities and lifecycle

The DDL defines columns, storage types, nullability, defaults, keys, constraints and indexes. All tables are `STRICT`. IDs and timestamps are canonical `TEXT` as specified in the [API](api.md#common-conventions). Resource UUIDs, exact timestamp parsing, JSON field schemas, allowed state transitions and monotonic revisions are validated in the application. `JSON` values use canonical UTF-8 JSON stored as text. Integer booleans are constrained to `0` or `1`.

| Table | Ownership and deletion |
| --- | --- |
| `roles`, `users` | Fixed role codes `admin`, `operator`, `viewer`. One role per user. Disable accounts and revoke sessions. Audit and calibration references restrict hard deletion. |
| `devices`, `device_enrollments`, `auth_sessions` | Register then enroll a device. Reissue credentials by incrementing the revision and invalidating the prior enrollment and sessions. Delete consumed or expired enrollment rows and expired sessions on schedule. Hard deletion cascades enrollment and session rows only and is restricted by history references. |
| `device_heartbeats` | Device-owned heartbeat receipts. Purge after configured retention. Keep latest receipt time separately for presence checks. |
| `camera_configurations` | Immutable per-device revisions. Highest published version is current. Preserve published revisions referenced by counts or still eligible for offline replay. |
| `counting_events`, `retired_count_event_ids` | One raw row per accepted UUID. Raw rows are the source of observed analytics. Approved pruning moves the UUID to a minimal replay-suppression table before removing raw data. Separate, append-only adjustments affect corrected totals. |
| `video_recordings`, `recording_consents` | Device-owned lifecycle plus consent per upload reservation. Deletion and abandonment remove consent and media metadata. Keep minimal tombstones to prevent resurrection. |
| `system_settings` | Singleton with typed API validation and optimistic revision checks. Bootstrap through deployment. Preserve revision history in audit metadata without storing secrets. |
| `domain_events`, `audit_logs` | Operational events and redacted audit history, each with configured retention. Subjects are logical references and can outlive deletions. Audit rows reference at most one authenticated principal. Restricted history references require explicit retention before hard-deleting identities. |

```mermaid
erDiagram
    roles ||--o{ users : grants
    users o|--o{ auth_sessions : authenticates
    devices o|--o{ auth_sessions : authenticates
    devices ||--o| device_enrollments : provisions
    devices ||--o{ device_heartbeats : sends
    devices ||--o{ camera_configurations : owns
    users ||--o{ camera_configurations : publishes
    camera_configurations ||--o{ counting_events : governs
    devices ||--o{ video_recordings : uploads
    video_recordings ||--o| recording_consents : holds
    devices o|--o{ domain_events : concerns
    users o|--o{ audit_logs : acts
    devices o|--o{ audit_logs : acts
    users o|--o{ system_settings : updates
```

## Proposed DDL

```sql
CREATE TABLE roles (
    code TEXT NOT NULL PRIMARY KEY CHECK (code IN ('admin', 'operator', 'viewer'))
) STRICT;
INSERT INTO roles (code) VALUES ('admin'), ('operator'), ('viewer');

CREATE TABLE users (
    user_id TEXT NOT NULL PRIMARY KEY CHECK (length(user_id) = 36),
    username TEXT NOT NULL UNIQUE CHECK (length(username) BETWEEN 1 AND 64),
    password_hash TEXT NOT NULL CHECK (length(password_hash) > 0),
    role_code TEXT NOT NULL REFERENCES roles(code) ON DELETE RESTRICT,
    enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0, 1)),
    created_at TEXT NOT NULL
) STRICT;
CREATE INDEX users_by_role ON users (role_code);

CREATE TABLE devices (
    device_id TEXT NOT NULL PRIMARY KEY CHECK (length(device_id) = 36),
    label TEXT NOT NULL CHECK (length(label) BETWEEN 1 AND 80),
    credential_revision INTEGER NOT NULL DEFAULT 1 CHECK (credential_revision > 0),
    created_at TEXT NOT NULL,
    revoked_at TEXT CHECK (revoked_at IS NULL OR revoked_at >= created_at),
    last_seen_at TEXT,
    online INTEGER NOT NULL DEFAULT 0 CHECK (online IN (0, 1)),
    CHECK (online = 0 OR (last_seen_at IS NOT NULL AND revoked_at IS NULL))
) STRICT;
CREATE INDEX devices_presence ON devices (last_seen_at) WHERE online = 1;

CREATE TABLE device_enrollments (
    device_id TEXT NOT NULL PRIMARY KEY REFERENCES devices(device_id) ON DELETE CASCADE,
    credential_revision INTEGER NOT NULL CHECK (credential_revision > 0),
    code_digest BLOB NOT NULL CHECK (length(code_digest) > 0),
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL CHECK (expires_at > created_at)
) STRICT;
CREATE INDEX enrollments_by_expiry ON device_enrollments (expires_at);

CREATE TABLE auth_sessions (
    token_digest BLOB NOT NULL PRIMARY KEY CHECK (length(token_digest) > 0),
    user_id TEXT REFERENCES users(user_id) ON DELETE CASCADE,
    device_id TEXT REFERENCES devices(device_id) ON DELETE CASCADE,
    credential_revision INTEGER CHECK (credential_revision > 0),
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL CHECK (expires_at > created_at),
    CHECK ((user_id IS NULL) <> (device_id IS NULL)),
    CHECK ((device_id IS NULL) = (credential_revision IS NULL))
) STRICT;
CREATE INDEX sessions_by_user ON auth_sessions (user_id);
CREATE INDEX sessions_by_device ON auth_sessions (device_id);
CREATE INDEX sessions_by_expiry ON auth_sessions (expires_at);

CREATE TABLE device_heartbeats (
    heartbeat_id TEXT NOT NULL PRIMARY KEY CHECK (length(heartbeat_id) = 36),
    device_id TEXT NOT NULL REFERENCES devices(device_id) ON DELETE RESTRICT,
    client_at TEXT NOT NULL,
    received_at TEXT NOT NULL
) STRICT;
CREATE INDEX heartbeats_by_device_time ON device_heartbeats (device_id, received_at);
CREATE INDEX heartbeats_by_time ON device_heartbeats (received_at);

CREATE TABLE camera_configurations (
    device_id TEXT NOT NULL REFERENCES devices(device_id) ON DELETE RESTRICT,
    config_version INTEGER NOT NULL CHECK (config_version > 0),
    schema_version INTEGER NOT NULL CHECK (schema_version = 1),
    config_json TEXT NOT NULL CHECK (json_valid(config_json)),
    created_by TEXT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (device_id, config_version)
) STRICT;
CREATE INDEX configurations_by_author ON camera_configurations (created_by);

CREATE TABLE counting_events (
    event_id TEXT NOT NULL PRIMARY KEY CHECK (length(event_id) = 36),
    device_id TEXT NOT NULL,
    config_version INTEGER NOT NULL,
    schema_version INTEGER NOT NULL CHECK (schema_version = 1),
    event_type TEXT NOT NULL CHECK (event_type IN ('person.entered', 'person.exited')),
    occurred_at TEXT NOT NULL,
    received_at TEXT NOT NULL,
    FOREIGN KEY (device_id, config_version)
        REFERENCES camera_configurations(device_id, config_version) ON DELETE RESTRICT
) STRICT;
CREATE INDEX counts_by_time ON counting_events (occurred_at, event_id);
CREATE INDEX counts_by_device_time ON counting_events (device_id, occurred_at, event_id);
CREATE INDEX counts_by_configuration ON counting_events (device_id, config_version);

CREATE TABLE retired_count_event_ids (
    event_id TEXT NOT NULL PRIMARY KEY CHECK (length(event_id) = 36)
) STRICT;

CREATE TABLE video_recordings (
    recording_id TEXT NOT NULL PRIMARY KEY CHECK (length(recording_id) = 36),
    device_id TEXT NOT NULL REFERENCES devices(device_id) ON DELETE RESTRICT,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'ready', 'deleting', 'deleted', 'abandoned')),
    mime_type TEXT,
    size_bytes INTEGER CHECK (size_bytes > 0),
    sha256 TEXT CHECK (length(sha256) = 64 AND sha256 NOT GLOB '*[^0-9a-f]*'),
    duration_ms INTEGER CHECK (duration_ms > 0),
    created_at TEXT NOT NULL,
    uploaded_at TEXT,
    expires_at TEXT,
    delete_reason TEXT CHECK (delete_reason IN ('operator', 'retention')),
    deleted_at TEXT,
    abandoned_at TEXT,
    CHECK (
        (status IN ('deleted', 'abandoned') AND mime_type IS NULL AND size_bytes IS NULL AND sha256 IS NULL AND duration_ms IS NULL)
        OR (status IN ('pending', 'ready', 'deleting') AND mime_type IS NOT NULL AND size_bytes IS NOT NULL AND sha256 IS NOT NULL AND duration_ms IS NOT NULL)
    ),
    CHECK ((status = 'abandoned') = (abandoned_at IS NOT NULL)),
    CHECK (
        (status = 'pending' AND uploaded_at IS NULL AND expires_at IS NULL AND delete_reason IS NULL AND deleted_at IS NULL)
        OR (status = 'ready' AND uploaded_at IS NOT NULL AND expires_at > uploaded_at AND expires_at IS NOT NULL AND delete_reason IS NULL AND deleted_at IS NULL)
        OR (status = 'deleting' AND uploaded_at IS NOT NULL AND expires_at > uploaded_at AND expires_at IS NOT NULL AND delete_reason IS NOT NULL AND deleted_at IS NULL)
        OR (status = 'deleted' AND uploaded_at IS NULL AND expires_at IS NULL AND delete_reason IS NOT NULL AND deleted_at IS NOT NULL)
        OR (status = 'abandoned' AND uploaded_at IS NULL AND expires_at IS NULL AND delete_reason IS NULL AND deleted_at IS NULL)
    )
) STRICT;
CREATE INDEX videos_by_device ON video_recordings (device_id, uploaded_at, recording_id);
CREATE INDEX videos_by_page ON video_recordings (uploaded_at, recording_id) WHERE status = 'ready';
CREATE INDEX videos_by_expiry ON video_recordings (expires_at) WHERE status = 'ready';
CREATE INDEX videos_for_recovery ON video_recordings (status, created_at) WHERE status IN ('pending', 'deleting');

CREATE TABLE recording_consents (
    recording_id TEXT NOT NULL PRIMARY KEY REFERENCES video_recordings(recording_id) ON DELETE CASCADE,
    accepted_at TEXT NOT NULL,
    notice_version TEXT NOT NULL CHECK (length(notice_version) BETWEEN 1 AND 64)
) STRICT;

CREATE TABLE system_settings (
    singleton INTEGER NOT NULL PRIMARY KEY CHECK (singleton = 1),
    revision INTEGER NOT NULL CHECK (revision > 0),
    policy_json TEXT NOT NULL CHECK (json_valid(policy_json)),
    updated_at TEXT NOT NULL,
    updated_by TEXT REFERENCES users(user_id) ON DELETE RESTRICT
) STRICT;

CREATE TABLE domain_events (
    event_id TEXT NOT NULL PRIMARY KEY CHECK (length(event_id) = 36),
    schema_version INTEGER NOT NULL CHECK (schema_version = 1),
    device_id TEXT REFERENCES devices(device_id) ON DELETE RESTRICT,
    event_type TEXT NOT NULL CHECK (event_type IN (
        'device.connected', 'device.disconnected', 'configuration.updated',
        'recording.uploaded', 'recording.deleted', 'system.warning'
    )),
    occurred_at TEXT NOT NULL,
    payload_json TEXT NOT NULL CHECK (json_valid(payload_json)),
    CHECK (device_id IS NOT NULL OR event_type = 'system.warning')
) STRICT;
CREATE INDEX domain_events_by_time ON domain_events (occurred_at, event_id);
CREATE INDEX domain_events_by_device ON domain_events (device_id, occurred_at);

CREATE TABLE audit_logs (
    audit_id TEXT NOT NULL PRIMARY KEY CHECK (length(audit_id) = 36),
    occurred_at TEXT NOT NULL,
    request_id TEXT CHECK (request_id IS NULL OR length(request_id) = 36),
    actor_user_id TEXT REFERENCES users(user_id) ON DELETE RESTRICT,
    actor_device_id TEXT REFERENCES devices(device_id) ON DELETE RESTRICT,
    action TEXT NOT NULL,
    target_id TEXT,
    outcome TEXT NOT NULL CHECK (outcome IN ('succeeded', 'denied', 'failed')),
    details_json TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(details_json)),
    CHECK (actor_user_id IS NULL OR actor_device_id IS NULL)
) STRICT;
CREATE INDEX audit_by_time ON audit_logs (occurred_at, audit_id);
CREATE INDEX audit_by_user ON audit_logs (actor_user_id, occurred_at);
CREATE INDEX audit_by_device ON audit_logs (actor_device_id, occurred_at);
CREATE INDEX audit_by_request ON audit_logs (request_id) WHERE request_id IS NOT NULL;
```

Store lowercased login names, established password hashes, and digests of high-entropy enrollment codes and session secrets. Keep any plaintext enrollment code in its one-time issuance response and controlled operator delivery only. Production expiry and provisioning policy remain open. Exclude names of recorded people, facial embeddings, persistent subject identifiers, file contents and free-form user inputs from metadata and audit logs. Add schemas for the [MVP extensions](mvp-extensions.md) with their assigned migrations.

## API persistence mapping

| Wire model | Storage mapping |
| --- | --- |
| `User`, `Device`, session and heartbeat responses | Read `users` and `devices`. Map `role_code` to `role` and `online` to a boolean. Session expiry comes from `auth_sessions`. Heartbeat receipts preserve `device_heartbeats.received_at`. CSRF and response tokens never appear in persisted response bodies. |
| `Count` and `Receipt` | Map `type` to `event_type`, flatten `payload.config_version`, and assign `received_at` once. `outcome` is derived from the insert or replay result. Rebuild the canonical payload from these columns for comparison. |
| `CameraConfig` | Revision fields map to columns, with the closed `CameraSpec` stored as `config_json`. `schema_version` matches its JSON value and is checked on publication. |
| `UploadMetadata`, `Recording`, `RecordingStatus` | Store media identity fields in `video_recordings` and split consent into `recording_consents`. Derive duration from inspected media. Status is a projection of lifecycle state and expiration. |
| `Settings` and operational events | Map `Policy` to `policy_json` under its revision. Map event `type` to `event_type`, and `payload` to `payload_json`. For operational events, serialization sets `received_at` to `occurred_at`. |

## Transactions and storage recovery

- **Counts.** Resolve existing and retired UUIDs before first-seen clock/configuration and activated retention cutoff rules. Insert new events under a unique key. On conflict compare canonical fields, including owning device, and return the stored receipt for an exact match. Retired UUIDs return a generic `EVENT_RETIRED` without ownership or historical metadata. Use the same write serialization to insert retired UUIDs and remove their raw rows in one bounded transaction. Reject previously unseen events older than the approved active cutoff with `EVENT_TOO_OLD`. A batch uses one bounded write transaction with item validation and savepoints as needed. Return no accepted outcomes for a rolled-back transaction. Aggregate raw rows by `occurred_at` with half-open UTC buckets and expose corrections separately. No derived mutable totals.
- **Presence.** Authenticate the device and process a new heartbeat in one transaction with `last_seen_at` and any connected event. Duplicate heartbeats return the original time without advancing presence. Timeout and revocation conditionally clear `online` and persist the disconnected event in the same transaction. Sweep using server time. Derive an effective stale display before the sweep catches up if needed.
- **Configuration and administration.** Validate inputs before starting a write. Check the expected revision inside the transaction, write the new revision or setting, and append any event/audit row. On enrollment issuance or revocation invalidate affected codes and sessions transactionally and mark the device offline if previously online. On redemption verify the current revision, consume the code and create the session in one transaction. Record successful security-sensitive mutations in their committing transaction. Use bounded redacted logging for denied requests during database outages.
- **Upload.** Enforce limits while streaming to a private, same-filesystem staging path. Verify bytes, SHA-256, media type, audio/video tracks and duration before reserving a pending row and consent in a short transaction. Serialize publishers per UUID under the proposed single service process, with database uniqueness for concurrent HTTP requests. Derive file paths from server-controlled roots and validated UUIDs. Sync staged bytes, reserve metadata, atomically rename, sync the destination directory, then recheck authorization and applicable policy before marking ready and appending the uploaded event in one transaction. On restart, recheck device is active and current policy before publishing a previously authorized reservation. No write lock spans media I/O. Keep the inspected bytes bound to their reservation. Read only `ready` media that is still within retention.
- **Reconciliation.** Reconcile pending rows and orphan staging files before accepting new uploads and periodically thereafter. A verified pending file may complete after restart while still eligible. Leave a pending reservation retryable if the file is missing and the retry matches within the recovery window. On expiry, turn the reservation into an `abandoned` tombstone under the same per-ID serialization, remove consent, and audit the expiry. Clean up orphan files only after confirming no active publisher. An unverified or newly disallowed pending file cannot become ready. If a ready row has missing bytes, withhold playback and surface a warning for repair or deletion.
- **Abandonment.** The owning device may insert a tombstone even before reservation or transition `pending` to `abandoned` in a short transaction. Remove consent and scrub metadata in that transaction. The publish transaction only transitions the matching `pending` row to `ready`. If abandonment wins even after file rename, unpublishable bytes are removed by immediate cleanup or restart reconciliation. If `ready` wins, abandonment reports the existing commit and never deletes a saved recording. Audit authorized abandonment once. The tombstone and its first time survive exact retries and restore.
- **Deletion.** Mark ready media `deleting` in a short transaction and record the reason. Deny new playback, terminate active reads where feasible, remove the file and sync the directory, then delete consent and scrub the row into a tombstone in the transaction that appends the deleted event. Reconcile `deleting` on restart. Backup restore must reapply known deletions before serving. Tombstones preserve only device ownership, ID, lifecycle timestamps (`created_at`, `deleted_at`), and deletion reason.

## WAL and migrations

- Initialize `PRAGMA journal_mode=WAL` on local storage. For each connection assert `foreign_keys=ON`, use `synchronous=FULL`, and set a bounded `busy_timeout` below the upstream request budget. Monitor WAL growth, keep reads short, and tune checkpoint frequency only from Pi measurements. Verify SQLite build/version, `STRICT` and JSON functions under Python 3.13 on ARM64. [SQLite WAL](https://www.sqlite.org/wal.html) · [SQLite PRAGMAs](https://www.sqlite.org/pragma.html)
- Use ordered versioned migrations and a transactional `PRAGMA user_version` marker. Run once before serving requests in maintenance mode. Refuse startup on schema drift, unknown versions, or failed migrations. Back up via a consistent SQLite backup and a matched snapshot of finalized media. For table rebuilds, test copy and validation against a copy of representative data. Check `foreign_key_check` and integrity after migration, then rehearse restore. Roll back with the prior backup and compatible application version if needed.

P2-02 installs the DDL above as [migration 001](../../wavecounter/migrations/001_initial_schema.sql). [Migration 002](../../wavecounter/migrations/002_bootstrap_policy.sql) creates a singleton when absent with both retention flags set to `null`. This internal bootstrap row is not a complete HTTP `Policy`. Deployment must supply and validate the complete approved policy before it is exposed or applied. The runner owns the transaction and version marker. Migration scripts must omit transaction control and references to attached databases.

[Migration 003](../../wavecounter/migrations/003_camera_profiles.sql) adds per-device named profiles with independently versioned edits. Camera publication uses the existing immutable `camera_configurations` table. Revision comparison, insert, audit and `configuration.updated` event commit together. Profile changes never alter that history.
