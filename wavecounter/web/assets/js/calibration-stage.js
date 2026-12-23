import { midpoint, previewTransform } from "./calibration-geometry.js";

const namespace = "http://www.w3.org/2000/svg";
const shapes = ["roi", "a", "b", "gesture_roi"];
const pointsOf = (spec, shape) => spec.lines[shape] ?? spec[shape];

function element(name, attrs, text) {
  const node = document.createElementNS(namespace, name);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  if (text) node.textContent = text;
  return node;
}

// The overlay owns layout only. The kiosk camera owner retains the video source and track.
export function createStage(container, { video, move, select }) {
  const svg = container.querySelector("svg");
  let state = {};
  let transform;
  let dragging;
  function paint() {
    const { spec, edit, show, shape, vertex, label } = state;
    const { clientWidth: width, clientHeight: height } = container;
    if (!width || !height) return;
    if (!spec) {
      svg.replaceChildren();
      if (video) video.removeAttribute("style");
      return;
    }
    const frameWidth = video ? video.videoWidth : 1280;
    const frameHeight = video ? video.videoHeight : 720;
    if (!frameWidth || !frameHeight) return;
    transform = previewTransform(width, height, frameWidth, frameHeight, spec.orientation);
    if (video) {
      const scaleX = spec.orientation.mirror_preview ? -1 : 1;
      video.style.width = transform.sourceWidth + "px";
      video.style.height = transform.sourceHeight + "px";
      video.style.transform =
        "translate(-50%, -50%) scaleX(" +
        scaleX +
        ") rotate(" +
        spec.orientation.clockwise_degrees +
        "deg)";
      video.style.left = video.style.top = "50%";
    }
    svg.setAttribute("viewBox", "0 0 " + width + " " + height);
    if (!show) {
      svg.replaceChildren();
      return;
    }
    const focused = svg.contains(document.activeElement)
      ? document.activeElement.dataset.index
      : undefined;
    const marks = [];
    for (const key of shapes) {
      if (!edit && !spec.debug_overlays[key === "a" || key === "b" ? "lines" : key]) continue;
      const points = pointsOf(spec, key).map(transform.toScreen);
      const polygon = points.length > 2;
      marks.push(
        element(polygon ? "polygon" : "polyline", {
          points: points.map((p) => p.join(",")).join(" "),
          class: "calibration-mark " + key,
        }),
      );
      if (!polygon) {
        const [x, y] = midpoint(...points);
        marks.push(
          element("text", { x, y: y - 8, class: "calibration-line-label" }, key.toUpperCase()),
        );
      }
      if (!edit || key !== shape) continue;
      for (const [index, [x, y]] of points.entries()) {
        const group = element("g", {
          class: "calibration-handle " + key + (index === vertex ? " selected" : ""),
          tabindex: "0",
          role: "button",
          "data-index": index,
          "aria-label": label + " " + (index + 1),
        });
        group.append(
          element("circle", { cx: x, cy: y, r: 22, class: "calibration-hit" }),
          element("circle", { cx: x, cy: y, r: 6, class: "calibration-dot" }),
        );
        marks.push(group);
      }
    }
    svg.replaceChildren(...marks);
    if (focused !== undefined) svg.querySelector('[data-index="' + focused + '"]')?.focus();
  }

  svg.addEventListener("pointerdown", (event) => {
    const handle = event.target.closest("[data-index]");
    if (!handle || !state.edit || !event.isPrimary || event.button !== 0) return;
    event.preventDefault();
    dragging = {
      pointer: event.pointerId,
      shape: state.shape,
      index: Number(handle.dataset.index),
    };
    svg.setPointerCapture(event.pointerId);
    select(dragging.index);
  });
  svg.addEventListener("pointermove", (event) => {
    if (!dragging || dragging.pointer !== event.pointerId || !state.edit) return;
    const rect = svg.getBoundingClientRect();
    const point = transform.fromScreen([event.clientX - rect.left, event.clientY - rect.top]);
    if (point) move(dragging.shape, dragging.index, point);
  });
  svg.addEventListener("lostpointercapture", () => {
    dragging = undefined;
  });
  svg.addEventListener("keydown", (event) => {
    const index = Number(event.target.dataset.index);
    const offsets = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
    const delta = offsets[event.key];
    if (!state.edit || !Number.isInteger(index) || !delta) return;
    event.preventDefault();
    const original = pointsOf(state.spec, state.shape)[index];
    const [x, y] = transform.toScreen(original);
    const step = event.shiftKey ? 10 : 2;
    const point = transform.fromScreen([
      Math.max(transform.x, Math.min(transform.x + transform.width, x + delta[0] * step)),
      Math.max(transform.y, Math.min(transform.y + transform.height, y + delta[1] * step)),
    ]);
    if (point) move(state.shape, index, point);
  });
  new ResizeObserver(paint).observe(container);
  video?.addEventListener("resize", paint);
  return {
    render(next) {
      state = next;
      paint();
    },
  };
}
