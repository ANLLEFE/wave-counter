# Vision validation plan

Verify bidirectional counting against [calibration](../contracts/calibration.md) and [crossing events](../contracts/events.md). All targets are provisional. Use deterministic frame/anchor sequences for algorithm regressions and approved, staged video or live sessions on the target Android tablet for end-to-end measurements. Freeze the model/runtime build, camera revision and matching rules before evaluation. Keep tuning clips outside the scored corpus.

## Ground truth and scoring

1. Label each clip with resolution, frame timestamps, camera revision, lighting, view, walking speed band, occlusion, and recording state. In the oriented source frame, record the actual boundary and order of both lines. For each eligible passage, annotate an ephemeral clip-scoped trajectory label, direction, and the first stable frame beyond the second line. Label partial traversals, reversals and loitering as negatives. The trajectory label stays in the restricted QA annotations and never enters production payloads.
2. Have two reviewers label independently and adjudicate disagreements before viewing predictions. Keep recoverable occlusion labeled when the ground truth is clear. Predeclare truly unscorable intervals and report exclusions and reasons. Never remove hard clips after looking at results. Use engineered controls or a separate observer when the tested camera cannot resolve true motion.
3. Align ground truth and outputs using capture-relative timestamps and 1-to-1 matching within a predeclared ±1.0 s window on the same passage. Resolve simultaneous candidates with trajectory annotations or a QA-only ephemeral anchor trace and minimize absolute time error across candidates. Match independently of direction. Flag unresolved association as an evidence gap and report counts and exclusions. Use emitted event time rather than receipt time. Publish no private images, tracks or landmarks in CI artifacts.
4. For each direction `d`, report `TP_d` (matched with correct direction), `FN_d` (missed ground truth or match with wrong direction), and `FP_d` (unmatched predictions and predictions mislabeled as `d`). A wrong direction contributes one FN for the expected direction and one FP for the emitted direction. Extra events attributable to an already matched crossing are duplicate FPs. Report missed crossings, unassociated false crossings, direction errors and duplicates as disjoint error categories as well. Assign an output one primary category.

| Measure | Calculation and provisional release target |
| --- | --- |
| Counting accuracy | For each direction, report precision `TP/(TP+FP)` and recall `TP/(TP+FN)`. Use the lower as the direction-specific counting score. Both entry and exit scores ≥95%. Also publish expected and observed volumes and absolute count error per direction. |
| Direction accuracy | Correctly directed matches divided by all one-to-one matched ground-truth passes, ≥95%. Report both the combined score and direction-specific confusion counts. Zero denominator is unevaluable. |
| Duplicate crossing rate | Extra emitted events attributable to a previously matched physical crossing divided by all emitted count events, ≤1%. Report separately the server delivery replay rate and any duplicate persisted UUIDs. |

Use at least 400 scored completed passes, with at least 200 per direction across at least three independent sessions. Include at least 20 passes per direction per positive condition below where applicable. Conditions may overlap and report each stratum's numerator and denominator. Use at least 20 separate trials per negative scenario. Include distinct participants, balance directions and test near/far paths. Report sample intervals and results for supported geometry and conditions. The thresholds apply to the combined supported envelope and both directions. Publish per-condition failures even if aggregate targets pass. Exact expectations below apply to deterministic fixtures.

## Scenarios

| Case | Stimulus | Expected result |
| --- | --- | --- |
| V01 | One centered crossing in each direction | Exactly one event per passage, with correct order, type, UTC occurrence and revision. |
| V02 | Simultaneous same-direction crossings, side by side and staggered | One event per complete passage. Detections stay associated through overlap. |
| V03 | Two people cross in opposite directions at the same time | One event in each direction with no identity mix-up. |
| V04 | Line touches, partial crossings, U-turn before confirmation, and reversal after full confirmation | Incomplete trips yield zero. A full return counts only after re-arming and completing the opposite passage. |
| V05 | Person stops between lines, jitters near a line or first appears in the middle | No event without a valid outer-zone origin and stable destination. Expired partial state clears. |
| V06 | Short recoverable occlusion and long or ambiguous tracking loss | Preserve state for unambiguous recovery within timeout. Ambiguous/lost partial state emits zero. Score recoverable and ambiguous cases separately. |
| V07 | Same participant re-enters after leaving and after stream reset | Each unambiguous completed trip counts once. No permanent identity or inherited partial state. |
| V08 | Slow, typical and brisk walking at measured speeds | Score entry and exit independently by speed band. Hysteresis and long-frame gaps never fabricate extra passes. Declare speed bands before the run. |
| V09 | Diffuse light, low light and backlight within the supported envelope | Record approximate illumination at the entrance and exposures. Report scores by condition and list unsupported conditions separately. |
| V10 | Front/oblique and near/far placements at measured heights and angles | Operator recalibrates for each supported placement. Report false or missed crossings by geometry. |
| V11 | Valid and invalid ROIs/lines, mirrored and rotated preview, same-framing resolution change, stale edit, and calibration publish mid-passage | Reject malformed/nonfinite/out-of-range input, self-touching ROI and intersecting or non-partitioning lines. Round-trip known points across crop, rotation and mirroring. Old partial state clears. Future captures use the new revision, and queued events retain old revisions. |
| V12 | Dropped frames, jitter and suspension | No inference backlog or invented jump across both lines. Resume on fresh frames. Report frame gaps and missed crossings. |
| V13 | Concurrent wave processing, countdown, recording, preview, upload and retry | Camera stays shared and counting remains active. Score concurrently against the same thresholds, with at least 50 completed passes per direction during recording. Report concurrent throughput separately. |

Retain a redacted result table with clip IDs, QA timestamps, per-direction confusion counts, configuration and runtime identifiers, event IDs, and sample exclusions. Hardware measurements require [performance workload](performance-budget.md) evidence.
