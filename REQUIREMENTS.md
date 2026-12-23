# WaveCounter requirements

Phase 1.6 establishes the canonical `WC-*` identifiers. The project owner approved the core architecture and prioritized scope in the Phase 1.6 brief. Technical rules and acceptance thresholds are specified in the linked contracts and validation plans. Thresholds are provisional until hardware testing. Production retention and other owner decisions remain open in the [readiness report](docs/validation/foundation-readiness.md).

## MVP

| ID | Requirement |
| --- | --- |
| WC-001 | Run a single modular FastAPI application on Raspberry Pi 5, Debian 13 ARM64, 2 GB RAM, Python 3.13 and SQLite WAL, behind Nginx trusted HTTPS and systemd. Use Chrome on Android with native HTML, CSS and modular JS. Inference and media encoding run in-browser. Use REST for MVP. Exclude native Android, external camera streaming, RTSP, Docker, Redis, PostgreSQL, microservices and server-side video transcoding. |
| WC-002 | Operators configure normalized counting ROI, double lines, direction, tracking anchor, thresholds, orientation, overlays and gesture region. Support named per-device calibration profiles and publishing an active immutable revision. |
| WC-003 | Apply configuration atomically with revision checks, reset partial tracking, and preserve original revisions on queued events. |
| WC-004 | Count completed entry and exit passages independently through calibrated double lines. Benchmark lightweight person models before selection. |
| WC-005 | Handle simultaneous and opposite-direction passages, partial trips, U-turns, occlusions, re-entry, loitering, frame drops and varied lighting and camera geometry. Prevent duplicate passage events. Evaluate IoU, centroid matching, Hungarian assignment and motion prediction as candidates. |
| WC-006 | Keep temporary track IDs in the camera session. Persist no facial embeddings, persistent person identifiers, or frames/landmarks from counting. |
| WC-007 | Recognize temporal in-zone hand waves and open consent once. Begin with MediaPipe Hand Landmarker as a candidate. |
| WC-008 | Debounce hand motion, apply cooldown, and pause gesture work during the entire active recording flow, including consent and upload. Keep counting active while video is available. |
| WC-009 | Require explicit application consent before microphone acquisition and capture, and explicit Save before upload. Associate the displayed notice version and consent time with the saved recording. |
| WC-010 | Share one front-facing video stream across counting, hand detection and recording. Release owned mic resources while preserving the video borrow. |
| WC-011 | Use a three-second countdown and a 20-second audio-video recording via MediaRecorder. Negotiate MIME at runtime and validate tracks, duration and encoded output. Target 720p where supported. |
| WC-012 | Detect permission failures, camera track loss, visibility changes and suspension. Recover shared camera and device session, clear invalid partial state, and report counting interruptions. Use screen wake lock when supported. |
| WC-013 | Support local preview, retake, cancel and Save. Keep media drafts volatile and clean up discarded bytes. Explain uncertain upload outcomes. |
| WC-014 | Stage and publish uploads securely with one UUID per clip, idempotent retries, and durable recovery and pre-commit abandonment under server serialization. |
| WC-015 | Authorize private recording list, byte-range playback and deletion. Enforce approved retention and prevent replay resurrection. |
| WC-016 | Persist immutable anonymous counts in IndexedDB with bounded queues, partial acknowledgments, retry/backoff, session recovery and visible interruption or exhaustion. Never silently discard unsynchronized events. |
| WC-017 | Persist one count per UUID across single and batch ingestion. Reject conflicts and preserve original receipt time on exact active replay. |
| WC-018 | Use versioned event envelopes, UTC timestamps, authenticated device identity, heartbeat and presence transitions. Record count interruptions through bounded, idempotent reporting. |
| WC-019 | Aggregate raw directional counts with half-open UTC buckets. Support auditable append-only corrections, scoped CSV export and configurable dashboard polling. Maintain versioned REST and OpenAPI. |
| WC-020 | Authenticate and authorize operators and managed Chrome device sessions. Use administrator-controlled one-time enrollment, session expiration and revocation, trusted HTTPS and same-origin protections. |
| WC-021 | Validate untrusted inputs, contain media paths and parsing, and bound request sizes, concurrency and rates. Apply CSRF, output encoding, authorization and parameter binding. |
| WC-022 | Minimize sensitive data and redact outputs and audits. Apply configurable video, anonymous count, audit and operational retention, subject to approved policy. Keep deletion and restore consistent. |
| WC-023 | Manage versioned SQLite migrations, automatic database backups, coordinated media recovery, capacity monitoring and reserved storage for count durability. |
| WC-024 | Keep Pi and tablet resource use within provisional budgets. Adapt and bound work, prevent overlapping inference jobs, and benchmark candidate models and codecs on actual hardware. |
| WC-025 | Demonstrate 24-hour stability, acknowledgment reconciliation and zero duplicate persisted UUIDs or unconsented recordings on target hardware. |
| WC-026 | Use locked tooling, least-privilege CI, local smoke checks and safe Git exclusions. Keep development tooling out of production. |
| WC-027 | Provide versioned settings, minimal health endpoints, bounded diagnostics, safe errors and request IDs. |
| WC-028 | Reconcile systemd restart, camera recovery, browser suspension/reconnection and offline state. Keep documentation, ADRs and validation evidence synchronized. |
| WC-029 | Localize workflow, consent and operator UI in Turkish and English. Keep machine codes and API data language-independent. |
| WC-030 | Host reviewed model/runtime assets locally on the trusted application origin with versioning, integrity checks, licensing review and rollback. Network loss must not trigger a dependency on a public model CDN. |
| WC-031 | Keep configurable operating targets for camera/detection/tracking/hand cadence, media frame rate and bitrates, dashboard polling and heartbeat. Treat configured requests and observed rates separately. |

## Deferred scope

| ID | Requirement |
| --- | --- |
| WC-032 | Optional PWA installation and managed kiosk integration require a separate scope decision and supporting lifecycle tests. Baseline website access, foreground recovery and supported wake lock are MVP. |

The [traceability matrix](docs/validation/traceability-matrix.md) maps canonical IDs to the original acceptance rows, planned tests, implementation tasks and logical components.
