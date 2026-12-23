---
name: wavecounter-media
description: Manage WaveCounter camera sharing, permissions, and the MediaRecorder countdown, recording, preview, and upload lifecycle.
---

# WaveCounter media

## Purpose

Capture a consented 20-second audio-video resume while the same camera continues feeding people counting.

## Activation conditions

Use for camera or microphone access, recorder compatibility, recording UI states, preview, or upload recovery.

## Mandatory engineering rules

- Keep one shared front-facing camera stream. The camera owner manages acquisition and recovery. The recorder borrows its video track and owns the microphone track acquired after explicit consent.
- Check the secure context, media APIs, and `MediaRecorder.isTypeSupported()` against server-approved formats. Handle constructor and start failures and validate the recorder's actual output MIME type before upload. The server validates the payload independently.
- Start a three-second countdown after permissions and recorder readiness. Measure the 20-second recording from actual recorder start with a monotonic clock. Wait for final data and the stop event before exposing the preview.
- Keep recording local until Save. Retake discards the current draft and starts a fresh countdown. Cancel and terminal failures release recording resources and restore a usable UI.
- Report upload progress and retain the draft after retryable failures. Reuse the same upload identity for a retry and distinguish bytes transferred from server confirmation.

## Implementation workflow

1. Model consent, permission, countdown, recording, preview, uploading, and completion transitions. Gate commands by state and serialize concurrent starts and stops.
2. Build the recording stream from the borrowed video track and the recording microphone track. Keep vision consumers active throughout recording and upload.
3. Stop the microphone when recording ends or is aborted. Release event handlers, timers, preview URLs, and discarded blobs. Stop the shared video track only through the camera owner when its consumers have released it.
4. Resolve the saved state only after the server confirms storage. Offer retry for transient failures and actionable feedback for rejected media.

## Edge cases

- Handle permission denial or revocation, device loss, unsupported or empty output, and interrupted capture. Never silently save a partial clip as complete.
- Handle tab suspension and delayed stop callbacks. Verify elapsed and actual clip duration on the target tablet and define acceptable tolerance.
- Handle an upload that commits before the response is lost. Recover the original result on retry.

## Validation checklist

- [ ] Verify consent, countdown, duration, audio and video, preview, retake, cancel, and save on the Android tablet.
- [ ] Verify upload progress and retry, microphone release, and uninterrupted camera ownership and counting.

## Anti-patterns

- Opening a second video stream for recording or stopping every recorder track during cleanup.
- Auto-uploading on recorder stop, trusting a file extension, or retrying with a new upload identity.
