export const DEFAULT_SPEC = {
  schema_version: 1,
  orientation: { clockwise_degrees: 0, mirror_preview: false },
  roi: [
    [0.1, 0.1],
    [0.9, 0.1],
    [0.9, 0.9],
    [0.1, 0.9],
  ],
  lines: {
    a: [
      [0.4, 0.1],
      [0.4, 0.9],
    ],
    b: [
      [0.6, 0.1],
      [0.6, 0.9],
    ],
  },
  entry_order: "a_then_b",
  tracking_anchor: "bottom_center",
  detection_confidence: 0.5,
  tracking_timeout_ms: 800,
  crossing_timeout_ms: 4000,
  line_hysteresis: 0.01,
  gesture_roi: [
    [0.65, 0.2],
    [0.85, 0.2],
    [0.85, 0.6],
    [0.65, 0.6],
  ],
  debug_overlays: { roi: true, lines: true, anchors: false, gesture_roi: true },
};

const epsilon = 1e-6;
const distance = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const edges = (polygon) => polygon.map((p, i) => [p, polygon[(i + 1) % polygon.length]]);
const precision = (value) => Math.round(value * 1e6) / 1e6;
const normalize = (point) => point.map((value) => precision(Math.max(0, Math.min(1, value))));
export const midpoint = (a, b) => a.map((value, i) => (value + b[i]) / 2);

export function rotatePoint([x, y], degrees) {
  switch (degrees) {
    case 90:
      return [1 - y, x];
    case 180:
      return [1 - x, 1 - y];
    case 270:
      return [y, 1 - x];
    default:
      return [x, y];
  }
}

export function previewTransform(width, height, frameWidth, frameHeight, orientation) {
  const { clockwise_degrees: rotation, mirror_preview: mirror } = orientation;
  const swap = rotation === 90 || rotation === 270;
  const [orientedWidth, orientedHeight] = swap
    ? [frameHeight, frameWidth]
    : [frameWidth, frameHeight];
  const scale = Math.min(width / orientedWidth, height / orientedHeight);
  const w = orientedWidth * scale;
  const h = orientedHeight * scale;
  const x = (width - w) / 2;
  const y = (height - h) / 2;
  return {
    x,
    y,
    width: w,
    height: h,
    sourceWidth: frameWidth * scale,
    sourceHeight: frameHeight * scale,
    toScreen: ([u, v]) => [x + (mirror ? 1 - u : u) * w, y + v * h],
    fromScreen([sx, sy]) {
      if (w <= 0 || h <= 0 || sx < x || sy < y || sx > x + w || sy > y + h) return null;
      const u = (sx - x) / w;
      return normalize([mirror ? 1 - u : u, (sy - y) / h]);
    },
  };
}

function projection(p, a, b) {
  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  const squared = dx * dx + dy * dy;
  if (squared === 0) return a;
  const t = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / squared));
  return [a[0] + t * dx, a[1] + t * dy];
}

const segmentDistance = (p, a, b) => distance(p, projection(p, a, b));

function side(a, b, p) {
  const cross = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]);
  return Math.abs(cross) > epsilon * distance(a, b) ? Math.sign(cross) : 0;
}

function intersects(a, b, c, d) {
  return (
    (side(a, b, c) * side(a, b, d) < 0 && side(c, d, a) * side(c, d, b) < 0) ||
    [
      [a, c, d],
      [b, c, d],
      [c, a, b],
      [d, a, b],
    ].some(([p, x, y]) => segmentDistance(p, x, y) <= epsilon)
  );
}

function simple(polygon) {
  if (polygon.some((p, i) => polygon.slice(0, i).some((q) => distance(p, q) <= epsilon)))
    return false;
  const sides = edges(polygon);
  const area = sides.reduce((sum, [a, b]) => sum + a[0] * b[1] - b[0] * a[1], 0);
  if (Math.abs(area) <= 2 * epsilon) return false;
  return sides.every(([a, b], i) => {
    const c = sides[(i + 1) % sides.length][1];
    if (segmentDistance(a, b, c) <= epsilon || segmentDistance(c, a, b) <= epsilon) return false;
    return sides.every(
      ([p, q], j) => j <= i + 1 || (i === 0 && j === sides.length - 1) || !intersects(a, b, p, q),
    );
  });
}

function interior(p, polygon) {
  if (edges(polygon).some(([a, b]) => segmentDistance(p, a, b) <= epsilon)) return false;
  return (
    edges(polygon).filter(
      ([a, b]) =>
        a[1] > p[1] !== b[1] > p[1] &&
        p[0] < a[0] + ((p[1] - a[1]) * (b[0] - a[0])) / (b[1] - a[1]),
    ).length %
      2 ===
    1
  );
}

export function snapToBoundary(point, polygon) {
  const candidates = edges(polygon).map(([a, b]) => projection(point, a, b));
  return normalize(
    candidates.reduce((nearest, next) =>
      distance(point, next) < distance(point, nearest) ? next : nearest,
    ),
  );
}

export function geometryError(spec) {
  if (!simple(spec.roi)) return "invalidRoi";
  if (!simple(spec.gesture_roi)) return "invalidGesture";
  const { a, b } = spec.lines;
  const roiEdges = edges(spec.roi);
  for (const [p, q] of [a, b]) {
    if (distance(p, q) <= epsilon || !interior(midpoint(p, q), spec.roi)) return "invalidLines";
    if ([p, q].some((point) => !roiEdges.some(([x, y]) => segmentDistance(point, x, y) <= epsilon)))
      return "invalidLines";
    if (
      roiEdges.some(([x, y]) => {
        if (!intersects(p, q, x, y)) return false;
        const contacts = [p, q].filter((z) => segmentDistance(z, x, y) <= epsilon).length;
        return (
          contacts !== 1 ||
          [x, y].some(
            (z) =>
              distance(z, p) > epsilon &&
              distance(z, q) > epsilon &&
              segmentDistance(z, p, q) <= epsilon,
          )
        );
      })
    )
      return "invalidLines";
  }
  if (intersects(...a, ...b)) return "crossingLines";
  if (
    Math.min(
      ...a.map((p) => segmentDistance(p, ...b)),
      ...b.map((p) => segmentDistance(p, ...a)),
    ) <=
    2 * spec.line_hysteresis + epsilon
  )
    return "lineBands";
  return "";
}

export function rotateSpec(spec, rotation) {
  const change = (rotation - spec.orientation.clockwise_degrees + 360) % 360;
  const turn = (points) => points.map((p) => normalize(rotatePoint(p, change)));
  return {
    ...spec,
    orientation: { ...spec.orientation, clockwise_degrees: rotation },
    roi: turn(spec.roi),
    gesture_roi: turn(spec.gesture_roi),
    lines: { a: turn(spec.lines.a), b: turn(spec.lines.b) },
  };
}

export function moveVertex(spec, shape, index, point) {
  if (shape === "a" || shape === "b") spec.lines[shape][index] = snapToBoundary(point, spec.roi);
  else {
    spec[shape][index] = normalize(point);
    if (shape === "roi") {
      for (const line of ["a", "b"])
        spec.lines[line] = spec.lines[line].map((p) => snapToBoundary(p, spec.roi));
    }
  }
}
