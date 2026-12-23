# Camera calibration contract

**Status.** Phase 1.6 implementation contract. See the [canonical requirements](../../REQUIREMENTS.md), [architecture](../../ARCHITECTURE.md), and [traceability matrix](../validation/traceability-matrix.md). Values marked provisional require confirmation.

## Schema

[`CameraSpec`](api.md#shared-schemas) is a closed object. All shown fields are required. This example illustrates format and geometry. Thresholds are examples pending calibration, with no performance claim.

```json
{
  "schema_version": 1,
  "orientation": {"clockwise_degrees": 0, "mirror_preview": true},
  "roi": [[0.1, 0.1], [0.9, 0.1], [0.9, 0.9], [0.1, 0.9]],
  "lines": {
    "a": [[0.4, 0.1], [0.4, 0.9]],
    "b": [[0.6, 0.1], [0.6, 0.9]]
  },
  "entry_order": "a_then_b",
  "tracking_anchor": "bottom_center",
  "detection_confidence": 0.5,
  "tracking_timeout_ms": 800,
  "crossing_timeout_ms": 4000,
  "line_hysteresis": 0.01,
  "gesture_roi": [[0.65, 0.2], [0.85, 0.2], [0.85, 0.6], [0.65, 0.6]],
  "debug_overlays": {"roi": true, "lines": true, "anchors": false, "gesture_roi": true}
}
```

| Field | Validation and meaning |
| --- | --- |
| `schema_version` | Integer `1`. Schema evolution is independent of per-device `config_version`. |
| `orientation` | Rotation in `0,90,180,270` clockwise on source frames as delivered by the video pipeline. `mirror_preview` is a presentation boolean. |
| `roi`, `gesture_roi` | Independent, simple polygons with 3–32 distinct vertices and nonzero area. Last vertex is implicitly joined to first. Reject self-intersections, self-touching, zero-length edges, and repeated vertices. Gesture polygon can lie outside counting ROI. |
| `lines.a`, `lines.b` | Each has two distinct normalized endpoints snapped to the ROI boundary by the editor. Server checks endpoints and requires open segment interior strictly inside the ROI. Reject overlap, intersection, shared endpoints, or boundary following. Lines must partition the ROI into three connected regions. The shared region must touch both segments and each outer region exactly one. |
| `entry_order` | `a_then_b` or `b_then_a`. The reverse order maps to exit. Validate the preview shows distinct origin and destination zones. |
| `tracking_anchor` | `bottom_center` in v1. Use the bottom midpoint of the detected person box in oriented frame coordinates. |
| `detection_confidence` | Finite number in `(0,1]`. Model-specific calibration after selection. |
| timeout fields | Positive integer milliseconds. `tracking_timeout_ms < crossing_timeout_ms`. Tracking timeout bounds recovery since last reliable observation. Crossing timeout starts at the first confirmed line crossing. |
| `line_hysteresis` | Positive normalized distance in `(0,0.5)`. Require segment distance greater than twice the band width and verify nonempty zones outside the bands. Use the normalized coordinate metric consistently. |
| `debug_overlays` | Closed object with the four boolean fields shown. Live, authorized operator view only. No upload, persistence of images, or identity overlays. |

Points are finite `[x,y]` pairs in `[0,1]²`, origin top-left, x rightward and y downward. Apply shared numeric tolerance for orientation tests, endpoint snapping and geometric degeneracy. Cap numeric precision and reject geometry that falls inside tolerance. Choose the precision and minimum zone separation during integrator review and hardware calibration.

P2-05 uses six decimal places and a normalized distance tolerance of 0.000001. The server verifies the two chord partitions and requires an explicit separation witness for each outer zone. A witness is a boundary vertex or an edge midpoint strictly beyond both bands. This conservative rule may reject a borderline layout. Widen the outer zone or reduce the band where appropriate. Physical camera movement, model calibration and production tolerances require tablet measurements.

## Coordinate conversion and crossing

1. Map detections from the model tensor to the decoded camera frame by undoing model letterboxing, scaling, and crop. Normalize by the frame dimensions. The persisted coordinate space applies the explicit rotation to this normalized source. Normalized clockwise rotation maps `(x,y)` to `(1-y,x)` at 90°, `(1-x,1-y)` at 180° and `(y,1-x)` at 270°.
2. For rendering, scale by oriented frame dimensions and apply preview mirroring and the actual CSS viewport transform, including crop or letterboxing. Convert operator edits with the inverse preview transform and reject points outside visible image content. Never store CSS pixels. Mirror display only.
3. Classify anchors within the ROI into the two outer zones or the middle zone using the actual finite segments and ROI partition. Confirm stable observations outside the hysteresis bands. Count only outer-to-middle-to-opposite-outer with observed ordered crossings and stable destination confirmation. Reset timed-out, reversed or ambiguous passages. A jump from outer to outer without confirmed evidence earns no count. After a completed pass a track may begin a new pass from its confirmed outer zone.

Same physical framing and aspect ratio can change resolution without changing saved coordinates. Recompute transforms and clear active tracks when incoming geometry changes. Pause counting and gesture detection if crop, aspect ratio, camera movement, rotation, or source semantics invalidate calibration. Ask the operator to verify the overlay and publish a new revision as needed. A pixel resolution check alone cannot detect physical camera movement.

## Operator and revision workflow

From the web editor, position the camera, draw both polygons and lines, confirm direction labels and run sample passes in both directions. Show preview crop/rotation, geometry errors and diff from the current revision. Publish with `If-Match` using the current ETag. Server validation is authoritative. A stale editor fetches and reconciles before resubmitting. Undo publishes a new revision with earlier content.

The tablet validates and atomically applies the published revision at a frame boundary. It clears partial crossing and gesture states and uses the applied revision for new counts. Queued UUIDs and revisions remain immutable. An in-progress clip keeps its recording state and shared camera borrow. The calibration change does not restart the stream unless a camera change itself requires recovery. See [offline synchronization](synchronization.md#configurations-and-time).

Live editing uses the enrolled tablet's kiosk and a separate authorized staff session in the same browser. The staff workspace on another computer uses a layout diagram. It can publish device-specific geometry for tablet verification. The contract has no remote tablet image transfer path. See [ADR 0005](../adr/0005-calibration-device-boundary.md).
