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
