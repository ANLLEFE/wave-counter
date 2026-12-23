# WaveCounter architecture

The approved deployment is a Raspberry Pi 5 with Debian 13 ARM64 and 2 GB RAM, accessed by Chrome on an Android tablet over a trusted HTTPS origin. Nginx serves the web assets and proxies `/api/v1` to a local Uvicorn listener. A systemd unit runs one unprivileged FastAPI service with SQLite WAL and private media storage. The tablet performs all inference and video encoding. See [requirements](REQUIREMENTS.md) and the [Phase 2 dependency plan](TASKS.md#phase-2--implementation).

```mermaid
flowchart LR
    Tablet[Android Chrome] -->|HTTPS REST and assets| Ingress[Nginx]
    Ingress --> App[FastAPI and Uvicorn]
    App --> DB[(SQLite WAL)]
    App --> Media[Private staging and media]
    Ingress --> Models[Versioned local model assets]
    Tablet --> Queue[(IndexedDB count queue)]
```

## Ownership and failure boundaries

| Component | Owns |
| --- | --- |
| Browser camera and lifecycle | One front camera owner, frame timestamps, camera loss/recovery, visibility/suspension and supported screen wake lock. Detect track end and stale frames. Pause and show gap on unusable capture. On resume reprobe device/config/track, clear partial state, report the gap, and resume. Wake lock is best effort and never guarantees continuous background capture. |
| Browser inference and counting | Single bounded inference scheduler. No overlapping inference jobs. Prefer current frames and adapt scheduling within configured limits. Person detection benchmarks determine the model. Track using accepted technique(s) and monotonic time, calibrate by published revision, and emit anonymous UUIDs for complete crossings only. |
| Browser gesture and media | Evaluate MediaPipe Hand Landmarker first. Pause hand inference for the active consent/recording/save flow, clear stale candidates, and resume after the configured cooldown. Gesture opens consent. Recorder borrows video and owns the mic, with local-only previews and explicit Save. |
| Browser synchronization | IndexedDB for immutable count and interruption records, configuration cache and bounded receipt references. Browser reload resumes the valid session from its secure cookie and reconciles through REST. Recording bytes stay in memory. |
| API and data | Scope each action to administrator, operator, viewer or device session. Publish immutable calibration revisions. Provide idempotent counts, interruption reporting and upload state. Derive analytics and CSV from raw counts and separately audited adjustments. No stored duplicate totals. |
| Pi operations | Bounded WAL transactions, explicit upload recovery, storage guard and disk alerts, backups and restore, monitored systemd restart, and least-privilege access. Nginx exposes no private media paths and serves same-origin model assets and translations. |

## Configurable optimization baseline

| Parameter | Initial proposed value or band | Application |
| --- | --- | --- |
| Camera request | 30 FPS | Measure delivered frame rate and framing. |
| Person detection | 8–12 FPS | Adapt cadence and keep one inference job at a time. |
| Tracking update | 15–30 FPS where justified | Record fresh observations separately from motion-prediction updates. An estimated step alone cannot confirm a crossing. |
| Hand detection | 5–10 FPS | Disable while a recording workflow is active. |
| Recording | 720p and 24–30 FPS where supported | Use negotiated browser capabilities. |
| Media bitrates | Video 1.5 Mbps, audio 96 kbps | Target encoder settings. Inspect actual output. |
| Polling and heartbeat | Dashboard 3 s, heartbeat 30 s | Foreground, bounded polling with backoff and no overlapping requests. |

The [performance protocol](docs/validation/performance-budget.md) separates these settings from QA targets and observations. Person detection remains model-agnostic until physical tablet benchmarks. Evaluate IoU, centroid matching, Hungarian assignment and motion prediction as appropriate. Host approved assets on the same HTTPS origin. Use visibility and wake-lock events to detect lifecycle changes and reacquire when visible. [MDN Page Visibility](https://developer.mozilla.org/en-US/docs/Web/API/Page_Visibility_API) · [MDN Screen Wake Lock](https://developer.mozilla.org/en-US/docs/Web/API/Screen_Wake_Lock_API)

## Contracts and decision boundaries

- [API](docs/contracts/api.md), [database](docs/contracts/database.md), [events](docs/contracts/events.md) and [synchronization](docs/contracts/synchronization.md) govern persistence and recovery. [Calibration](docs/contracts/calibration.md) and [recording](docs/contracts/recording.md) govern capture and browser state.
- [ADR 0002](docs/adr/0002-device-enrollment-and-consent.md) defines managed Chrome enrollment, revoked session handling and the consent trust boundary. [ADR 0003](docs/adr/0003-upload-recovery-and-retention.md) defines the upload terminal states and configurable retention.
- [Phase 2 extension contracts](docs/contracts/mvp-extensions.md) define profile management, corrections/CSV, interruption telemetry, localization, model hosting and operational configuration. Optional PWA and kiosk work stays deferred.
- [ADR 0004](docs/adr/0004-browser-camera-ownership.md) defines camera ownership, frame delivery, foreground recovery, and the kiosk authorization boundary.
- [ADR 0005](docs/adr/0005-calibration-device-boundary.md) defines tablet-local live calibration and the staff diagram workflow.
