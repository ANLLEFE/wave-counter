# Recording lifecycle contract

**Status.** Phase 1.6 implementation contract. See the [canonical requirements](../../REQUIREMENTS.md), [architecture](../../ARCHITECTURE.md), and [traceability matrix](../validation/traceability-matrix.md). Values marked provisional require confirmation.

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> GESTURE_DETECTED: confirmed wave
    GESTURE_DETECTED --> CONSENT: notice ready
    GESTURE_DETECTED --> CANCELLED: dismiss or timeout
    GESTURE_DETECTED --> ERROR: notice unavailable
    CONSENT --> COUNTDOWN: consent and permissions ready
    CONSENT --> CANCELLED: decline, dismiss, or timeout
    CONSENT --> ERROR: permission or setup failure
    COUNTDOWN --> RECORDING: 3 s and recorder started
    COUNTDOWN --> CANCELLED: cancel
    COUNTDOWN --> ERROR: readiness lost or start failed
    RECORDING --> PREVIEW: target 20 s, stop and validate
    RECORDING --> CANCELLED: cancel
    RECORDING --> ERROR: capture invalid or interrupted
    PREVIEW --> CONSENT: retake and consent required again
    PREVIEW --> COUNTDOWN: retake, consent valid and permissions ready
    PREVIEW --> UPLOADING: explicit Save
    PREVIEW --> CANCELLED: discard or draft expiry
    PREVIEW --> ERROR: preview or retake setup failed
    UPLOADING --> COMPLETED: server confirms ready
    UPLOADING --> ERROR: failure, timeout, or transport interrupted
    ERROR --> CONSENT: retry permissions or renew consent
    ERROR --> PREVIEW: retained valid draft and confirmed unpublished
    ERROR --> UPLOADING: reconcile or retry with same ID
    ERROR --> COMPLETED: reconciliation confirms ready
    ERROR --> CANCELLED: dismiss or explicitly abandon
    COMPLETED --> IDLE: dismiss or confirmation timeout
    CANCELLED --> IDLE: cleanup settled
```

## State rules

Process events serially and bind callbacks to attempt identity. Ignore stale or illegal triggers. For any timed state, enforce a monotonic deadline and recheck it on resume. Operator-owned timeout settings need device validation. Suppress duplicate gesture triggers during the flow and re-arm only after dismissal and cooldown with a fresh gesture.

| State | Accepted events and allowed transitions | Timeout, cancellation and cleanup |
| --- | --- | --- |
| `IDLE` | Qualified in-zone wave enters `GESTURE_DETECTED`. | No timeout or active attempt. Release remnants. Camera owner stays active for counting. |
| `GESTURE_DETECTED` | Load the active notice and show it in `CONSENT`. Loading failure enters `ERROR`. | Dismiss or notice-load deadline enters `CANCELLED`. Keep microphone off. |
| `CONSENT` | User explicitly accepts displayed notice. With permissions and recorder ready, enter `COUNTDOWN`. Setup or device permission failure enters `ERROR`. | Decline, dismiss, or inactivity/permission-wait deadline enters `CANCELLED`. Stop any late microphone grant from a cancelled attempt. |
| `COUNTDOWN` | After three continuous seconds with a valid consent, visible page and ready tracks, start recorder and enter `RECORDING` on start. | Cancel enters `CANCELLED`. Lost readiness, suspended timer outside tolerance or start timeout enters `ERROR`. Cancel timers and release microphone on exit to a terminal path. |
| `RECORDING` | Time capture from actual recorder start. Request stop at 20 seconds, collect final data and wait for stop, then validate and enter `PREVIEW`. | Cancel enters `CANCELLED`. Track loss, background interruption, stop watchdog, empty blob or invalid length enters `ERROR`. Release microphone and recorder handlers. Ignore late chunks after discard. |
| `PREVIEW` | Play local blob. Retake discards it, reacquires readiness, and enters `COUNTDOWN` if consent still covers retakes. Otherwise enter `CONSENT`. Save enters `UPLOADING`. Preview or setup failure enters `ERROR`. | Discard or draft expiry enters `CANCELLED`. Revoke preview URLs when replaced or leaving the flow. No microphone between takes. |
| `UPLOADING` | Report progress separately from durable completion. Confirmed `ready` enters `COMPLETED`. Failure enters `ERROR`. | Stalled transfer/status deadline or Stop Upload interrupts transport and enters `ERROR` with unknown save status. Abort local request and release transfer resources. Transport abort cannot revoke a server commit. |
| `COMPLETED` | Display saved result, then enter `IDLE` on dismissal or confirmation timeout. | Clear draft bytes and transfer state. A saved recording is removed only through authorized deletion. |
| `CANCELLED` | Return to `IDLE` after teardown. | No further actions for this attempt. Clear local draft, timers and listeners. If an upload was abandoned while unresolved, report that server status may be unknown and keep a bounded non-media receipt reference for reconciliation where available. |
| `ERROR` | Retry permission/setup through `CONSENT`. Return to `PREVIEW` only after known non-commit with the same unchanged draft, then reuse its UUID. Retry or reconcile via `UPLOADING`. A confirmed server commit enters `COMPLETED`. Explicit abandonment enters `CANCELLED` and uses the terminal protocol below. | Show a stable error and recovery action. Dismissal or draft expiry enters `CANCELLED`. Keep a retryable draft until its deadline. Release media acquisition and recorder resources immediately. A pending upload blocks replacement under the same ID. |

## Capture and save invariants

- Browser permission and app consent are separate. Acquire the microphone only from explicit consent or an explicit retake action within the same still-consented flow. Capture the displayed `notice_version` and UTC `accepted_at`. Upload this evidence only on Save. The tablet asserts consent and the server validates its shape and current notice policy. Keep any user-facing notice catalog approved and versioned.
- The camera owner lends its video track. Never stop that track during recording teardown. Continue people-counting inference during the countdown, recording, preview, and upload, subject to actual camera availability. On camera loss, counting surfaces its own degraded state and capture fails independently.
- P2-04 exposes a borrowed `videoTrack` and a frame subscription with the active video source, source dimensions, monotonic callback timestamp, and media time in seconds. Unsubscribe on teardown. Consume or copy required pixels before yielding. The video element advances while async work runs, and subsequent frames are skipped for a subscriber with unfinished work. Reset frame-dependent state on an interruption. See [camera ownership](../adr/0004-browser-camera-ownership.md).
- Check secure context, available media APIs and `MediaRecorder.isTypeSupported()` against policy. Handle construction/start failures and compare actual MIME and container support. Use monotonic time for capture and a separate final-data watchdog. Accept complete audio-video media only within the configured duration tolerance around 20 seconds. Chunk delivery is unsuitable as the duration clock. [MDN MediaRecorder](https://developer.mozilla.org/en-US/docs/Web/API/MediaRecorder)
- Keep drafts in browser memory with a size cap. Enforce configured upload size at browser, proxy and server and account for multipart overhead. Use one `recording_id` per immutable clip and consent metadata. Recover through status or retry with the same UUID. A `404` cannot confirm non-commit. After explicit discard of an uncertain save, show cancellation as confirmed only when the server persists `abandoned`. A commit won by the server remains saved and requires authorized deletion. Offline discard clears local bytes and leaves the server outcome unknown until reconciliation. Allocate a fresh UUID only for a new clip. Persist no discarded blobs. See [API](api.md#recordings) and [synchronization](synchronization.md#interrupted-recording-saves).
