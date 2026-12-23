# WaveCounter engineering instructions

These rules apply throughout the repository. Inspect existing code, contracts, and decisions before editing. Keep changes scoped and preserve existing behavior unless the task changes it. Use the simplest design that preserves correctness and clear ownership.

Use [REQUIREMENTS.md](REQUIREMENTS.md) and [ARCHITECTURE.md](ARCHITECTURE.md) as the product baseline. Link changes to the canonical requirement and implementation task in [TASKS.md](TASKS.md), then synchronize the affected contracts and validation evidence.

- Trace each task through the affected kiosk, browser, API, storage, and operator workflows before choosing a change.
- Start with the existing implementation. Add components only for a demonstrated need, and update documentation where it changes implementation, operations, or verification decisions.

## Skill routing

Read the skills that match the work before editing. Apply each relevant skill's workflow and validation checklist when a change spans modules.

| Work | Project skill |
| --- | --- |
| Module boundaries, dependencies, contracts, and ADRs | [Architecture](.agents/skills/wavecounter-architecture/SKILL.md) |
| Person detection, anonymous tracking, calibration, and crossings | [Vision](.agents/skills/wavecounter-vision/SKILL.md) |
| Hand landmarks, wave recognition, and trigger states | [Gesture](.agents/skills/wavecounter-gesture/SKILL.md) |
| Shared camera, permissions, recording, and upload flow | [Media](.agents/skills/wavecounter-media/SKILL.md) |
| FastAPI, SQLite, device events, analytics, and recording storage | [Backend](.agents/skills/wavecounter-backend/SKILL.md) |
| Trust boundaries, access, consent, retention, and audit | [Security](.agents/skills/wavecounter-security/SKILL.md) |
| Raspberry Pi compatibility, deployment, monitoring, and recovery | [Raspberry Pi](.agents/skills/wavecounter-raspberry/SKILL.md) |
| Regression tests, browser flows, and target-device benchmarks | [Testing](.agents/skills/wavecounter-testing/SKILL.md) |

## Architecture and coding

- Keep one modular FastAPI application on Python 3.13 and Uvicorn, with SQLite in WAL mode. Deploy on Raspberry Pi 5 ARM64 with 2 GB RAM and Debian 13, behind Nginx with HTTPS and systemd service management.
- Use HTML, CSS, and modular JavaScript on the Android tablet. Run computer vision inference and `MediaRecorder` in the browser. One camera owner shares the front-facing stream, and counting continues during recording and upload.
- Keep counting, gesture, recording, access control, and analytics responsibilities distinct. Use typed Python, Pydantic boundary schemas, thin routes, and domain logic independent of HTTP and storage. Keep browser state transitions explicit and testable.
- Expose versioned REST contracts and keep OpenAPI current. Justify WebSocket use with a measured real-time requirement. Use short SQLite transactions, versioned migrations, UTC timestamps, and stable event UUIDs for idempotent counting retries.
- Let operators position the camera and configure the counting region and two crossing lines through the web UI. Use anonymous, session-scoped tracking and count completed crossings in both directions. Benchmark model alternatives on the target tablet before choosing one.
- Let a wave open consent. After explicit consent and permission, use a three-second countdown and a 20-second audio-video capture. Preview and retake stay local. Upload starts on explicit Save.

## Security and resource limits

- Require trusted HTTPS and least privilege. Authenticate devices, authorize protected operations server-side, validate inputs and media, and bound request size and rate. Apply relevant CSRF, XSS, and path safeguards.
- Keep recordings in private storage with authorized reads, configurable retention, and deletion. Redact sensitive content from audit logs. Keep secrets, recordings, and database files out of Git.
- Bound memory, inference work, queues, requests, retries, and storage. Reserve disk headroom for SQLite even when uploads fill their quota. Measure concurrent counting, gesture detection, and recording on the tablet, and load and storage behavior on the Pi.
- Verify the need, license, and compatibility of dependencies before adding them. Check Python 3.13 and Debian ARM64 on the Pi and browser support on the tablet as applicable.

## Testing and Definition of Done

- Before starting a server, inspect the target port, listening PID, and process command line. Use `scripts/dev.ps1` for local Windows runs on port 8000. Report other owners and leave them running.
- After every implementation task, verify the affected workflow in a running application through its normal entry points. Pair unit tests with relevant API, persistence, or browser integration checks. Isolated tests alone cannot close a task.
- Use Pytest for unit and API integration tests, Playwright for browser E2E tests, and deterministic detections, landmarks, and timestamps for vision and gesture regressions.
- Exercise both crossing directions, ambiguous or incomplete passages, replay and recovery, gesture false positives, consent and permissions, capture timing, and failed uploads when affected. Use the real tablet for camera and microphone behavior and performance. Verify deployment and recovery changes on the Pi.
- A change is done when its acceptance criteria and relevant failure paths are verified, contracts and data compatibility are preserved or migrated, and applicable security and resource checks are complete. Report exact commands, observed results, and remaining limitations.
- Sync affected requirements, ADRs, OpenAPI, migration notes, and deployment instructions with the change. Record consequential architecture choices and their evidence in an ADR. Mark unmeasured limits and unresolved choices explicitly.

## Prohibited patterns

- Server-side inference or transcoding, duplicate camera acquisition, and biometric identification.
- Gesture-triggered capture or upload without the required user actions, public recording paths, and sensitive data in logs or fixtures.
- Unbounded queues, workers, or retries, and new services, brokers, or abstractions without a demonstrated need.
- Counting on detection alone, check-then-insert deduplication, long write transactions across network I/O, and claims that unexecuted tests passed.
