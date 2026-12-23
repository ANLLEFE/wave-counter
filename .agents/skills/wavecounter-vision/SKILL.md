---
name: wavecounter-vision
description: Implement and calibrate browser person detection, anonymous tracking, and bidirectional double-line people counting in WaveCounter.
---

# WaveCounter vision

## Purpose

Count completed crossings in both directions from the shared camera stream.

## Activation conditions

Use for person detection, tracker association, counting geometry, camera calibration, or inference scheduling.

## Mandatory engineering rules

- Track people with temporary session-scoped IDs. Prohibit facial recognition and biometric identification. Keep track IDs and frames out of counting event payloads.
- Configure the region of interest (ROI), two ordered lines, and the direction labels. Calibrate in source-frame coordinates with a stable ground-contact anchor and account for perspective, cropping, rotation, and preview mirroring.
- Use a per-track state machine and a stable side test with hysteresis. Require an ordered transition across both lines and confirmation outside the second line before emitting a count. Derive direction from line order.
- Cancel incomplete passages after a reversal or timeout. Require re-arming from a confirmed outer zone before counting a subsequent passage. Allocate one event UUID per completed passage and reuse it on delivery retries.
- Bound occlusion recovery by time, motion, and geometry. Preserve crossing state only when reassociation is unambiguous. Discard ambiguous or stale partial crossings.
- Adapt inference cadence to measured frame latency and device load. Skip stale work, use elapsed time in the tracker, and cap sampling gaps against the fastest expected passage.

## Implementation workflow

1. Benchmark model and runtime alternatives on the target tablet with representative footage. Compare directional count error, tracking recovery, latency, memory, and sustained throughput during recording.
2. Calibrate the ROI and lines against near and far paths. Set anchor, hysteresis, reacquisition, and timeout parameters from footage.
3. Feed timestamped detections through association and the crossing state machine. Send completed events with stable UUIDs for retry.

## Edge cases

- A person first observed between lines must establish an outer-zone origin. A single jump across both lines without enough evidence remains uncounted.
- Cover side-by-side people, opposite-direction overlap, stopped tracks, line jitter, camera movement, and U-turns before and after confirmation.

## Validation checklist

- [ ] Verify both directions, one count per passage, valid re-entry, occlusion recovery, and ambiguous-track rejection.
- [ ] Record calibration and benchmark results before selecting a model or production thresholds.

## Anti-patterns

- Counting detections, counting line touches, or restoring state solely because a numeric tracker ID matches.
- Picking a model from published metrics alone or allowing unbounded inference backlog.
