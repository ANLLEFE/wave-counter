CREATE TABLE camera_profiles (
    device_id TEXT NOT NULL REFERENCES devices(device_id) ON DELETE RESTRICT,
    profile_id TEXT NOT NULL CHECK (length(profile_id) = 36),
    name TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 64),
    profile_version INTEGER NOT NULL CHECK (profile_version > 0),
    config_json TEXT NOT NULL CHECK (json_valid(config_json)),
    updated_at TEXT NOT NULL,
    PRIMARY KEY (device_id, profile_id),
    UNIQUE (device_id, name)
) STRICT;
