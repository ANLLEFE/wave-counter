import { expect, test } from "vitest";
import {
  DEFAULT_SPEC,
  geometryError,
  moveVertex,
  previewTransform,
  rotatePoint,
  rotateSpec,
} from "../../../wavecounter/web/assets/js/calibration-geometry.js";

test("mirrored letterboxing converts screen coordinates back to normalized oriented coordinates", () => {
  const orientation = { clockwise_degrees: 0, mirror_preview: true };
  const preview = previewTransform(800, 600, 1280, 720, orientation);
  expect(preview.y).toBe(75);
  expect(preview.fromScreen([200, 60])).toBeNull();
  expect(preview.toScreen([0.25, 0.4])).toEqual([600, 255]);
  expect(preview.fromScreen([600, 255])).toEqual([0.25, 0.4]);
  const smaller = previewTransform(800, 600, 640, 360, orientation);
  expect(smaller.toScreen([0.25, 0.4])).toEqual([600, 255]);
});

test("portrait rotation swaps dimensions and preserves the physical anchors", () => {
  const rotated = rotateSpec(DEFAULT_SPEC, 90);
  expect(rotated.lines.a).toEqual([
    [0.9, 0.4],
    [0.1, 0.4],
  ]);
  expect(rotateSpec(rotated, 0)).toEqual(DEFAULT_SPEC);
  expect(rotatePoint([0.2, 0.7], 270)).toEqual([0.7, 0.8]);
  const preview = previewTransform(600, 800, 1280, 720, rotated.orientation);
  expect([preview.x, preview.sourceWidth, preview.width]).toEqual([75, 800, 450]);
  expect(preview.fromScreen([50, 100])).toBeNull();
  expect(preview.fromScreen(preview.toScreen([0.65, 0.25]))).toEqual([0.65, 0.25]);
});

test("line handles snap to the boundary and actual intersections and invalid polygons are flagged", () => {
  const spec = structuredClone(DEFAULT_SPEC);
  moveVertex(spec, "a", 0, [0.32, 0.14]);
  expect(spec.lines.a[0]).toEqual([0.32, 0.1]);
  expect(geometryError(spec)).toBe("");
  moveVertex(spec, "b", 0, [0.2, 0.14]);
  expect(geometryError(spec)).toBe("crossingLines");
  spec.gesture_roi = [
    [0, 0],
    [1, 1],
    [1, 0],
    [0, 1],
  ];
  expect(geometryError(spec)).toBe("invalidGesture");
});
