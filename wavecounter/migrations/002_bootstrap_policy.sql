INSERT INTO system_settings (singleton, revision, policy_json, updated_at)
VALUES (
    1,
    1,
    '{"count_event_retention_seconds":null,"recording_retention_seconds":null}',
    strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
)
ON CONFLICT(singleton) DO NOTHING;
