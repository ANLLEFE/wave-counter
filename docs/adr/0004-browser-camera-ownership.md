# ADR 0004 — Browser camera ownership and kiosk lifecycle

**Status.** Accepted for P2-04. Target Android reliability and performance remain to be measured.

## Decision

An enrolled kiosk opens the camera after an explicit Start action. One browser owner requests a front-facing video track at 1280 × 720 and 30 FPS where supported. An overconstrained request gets a relaxed front-camera request. Chromium's origin-wide Web Lock protects the camera across kiosk tabs. The owner serializes requests within its own document on browsers that lack Web Locks. Only the owner stops the shared track.

Use one muted, inline video element as the processing source and preview. Independent consumers can subscribe to fresh frames and borrow the video track for later recording. The owner publishes source dimensions and the observed frame rate. It prefers `requestVideoFrameCallback`. Fallback sampling uses advancing video frame counters or media time and can miss frames. [MediaDevices.getUserMedia](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia) · [Video frame callbacks](https://developer.mozilla.org/en-US/docs/Web/API/HTMLVideoElement/requestVideoFrameCallback)

Release the stream when the page becomes hidden, unverified, or disconnected. A foreground kiosk verifies the device session before automatically resuming a previously requested preview. While visible, it checks device authorization every 10 seconds and releases the camera on a rejected session or local expiry. A pending browser permission prompt cannot be cancelled by the app. The owner discards late results and retains the acquisition lease until the prompt settles. Screen wake lock follows usable foreground capture when supported. [Screen Wake Lock](https://developer.mozilla.org/en-US/docs/Web/API/Screen_Wake_Lock_API)

## Recovery and evidence boundary

End-of-track or four seconds without a usable frame starts recovery at 500 ms and 1.5 s. A failed retry budget requires explicit operator action. Emit one in-memory interruption interval per gap and close it on the first fresh frame or an explicit stop. Durable delivery and dashboard reporting depend on the event synchronization work. [MVP extension contracts](../contracts/mvp-extensions.md)

Chromium fixtures can verify state, resource ownership, and cleanup. Check actual front lens selection, orientation, wake policy, sustained throughput, thermal behavior, and permission recovery on the target tablet before production.
