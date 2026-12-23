# Gesture validation plan

Verify that an intentional in-zone hand wave opens the [recording consent flow](../contracts/recording.md) once. Exercise temporal state transitions with synthetic landmarks and controlled monotonic time, then confirm performance on the real Android tablet. Use the actual [gesture region and transforms](../contracts/calibration.md) and document preselected constants for debounce, cooldown, movement and confidence.

## Matrix

| Case | Method | Expected result |
| --- | --- | --- |
| G01 | Deliberate waves across speed, height, distance and appearance variations | One consent UI open per eligible wave. No microphone request or recorder start before consent. |
| G02 | Balance left and right hands and repeat with preview mirroring | Both hands trigger using the mapped source coordinates. Report each hand independently. |
| G03 | Walking arm swings, stationary raised hand, reach, waving at a companion and short incomplete motions | No consent UI for negative trials. Record all unintended UI openings as false activations. |
| G04 | Multiple people, crossing arms, changing candidate hands and landmark loss | Track one hand's temporal sequence. No trigger from combined hand observations. At most one active consent flow. |
| G05 | Wave outside region, on region boundary and entering/exiting mid-motion | Apply consistent boundary policy. Require complete evidence within the configured zone. Reset on sustained exit and on orientation changes. |
| G06 | Repeated waves, continuous motion, noisy reversals, sparse frames and cooldown boundary cases | One trigger per qualified sequence. Re-arm only after dismissal, cooldown and a fresh candidate. Measure from elapsed time. |
| G07 | Dismiss or decline consent, simulate permission grant arriving late | Zero recording start and upload. Release late microphone resources. A later valid wave opens a fresh flow. |
| G08 | Wave during consent, countdown, capture, preview, upload and recovery | No hand inference jobs run during the active flow. No new flow or overlapping recorder. Existing counting remains active. |
| G09 | Tablet foreground restart, stream interruption and calibration change during a candidate | Clear stale hand state. Recover with a fresh valid sequence. Show an actionable error if model initialization cannot recover. |

## Samples and measurements

- Score at least 200 eligible waves from at least 20 participants over three sessions, with at least 100 per hand. Include lighting and geometry within the vision envelope and a recorded stress stratum with two or more people. Prelabel intentional gestures and the completion frame of the qualifying movement with synchronized markers. For each eligible wave, count a success only when exactly one consent view opens. Provisional success ≥95% overall and for each hand. A missed or multiple trigger counts as a failure.
- Measure monotonic time from the camera capture timestamp of the qualifying movement's completion frame to the first visible consent UI. Require ≤1.0 s for each successful scored trigger. Report P50, P95, maximum and misses as separate results. Report timing precision and timestamp alignment. Apply the same measurement under the concurrent workload.
- Observe at least ten full hours with the trigger armed and no intentional in-zone waves. Use ten or more predeclared one-hour blocks that include quiet, ordinary foot traffic, out-of-zone waves and multi-person periods. Require ≤1 false consent opening in each armed hour and ≤1 per armed hour in aggregate. Pause the armed-time clock during deliberate disabled intervals. Report total calendar time, armed time, false openings and downtime. Also run at least 20 targeted trials per negative, debounce and consent case.
- Record anonymized trial IDs, case, hand, expected decision, UI and recorder transitions, reason code, device/browser versions, gesture configuration and evidence timing. A blocked camera or microphone test is a coverage gap. Never publish raw gesture footage or person IDs.
