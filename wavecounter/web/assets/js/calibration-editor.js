import {
  DEFAULT_SPEC,
  geometryError,
  midpoint,
  moveVertex,
  rotateSpec,
} from "./calibration-geometry.js";
import { calibrationCopy } from "./calibration-locales.js";
import { createStage } from "./calibration-stage.js";

const byId = (id) => document.getElementById(id);
const duplicate = structuredClone;
const canEdit = (actor) => ["admin", "operator"].includes(actor?.user?.role);
const base = (id) => "/devices/" + id;
const configPath = (id) => base(id) + "/camera-config";
const profilesPath = (id) => base(id) + "/camera-profiles";

export function createCalibrationEditor({ kiosk, camera, api, uuid }) {
  const panel = byId("calibration-panel");
  const tabletEditor = kiosk && new URLSearchParams(location.search).get("calibrate") === "1";
  panel.toggleAttribute("data-on-tablet", tabletEditor);
  let language = "en";
  let staff;
  let deviceId;
  let epoch = 0;
  let reading = false;
  let target;
  let active;
  let activeTag;
  let pendingConfig;
  let published;
  let etag;
  let draft;
  let profiles = [];
  let shape = "roi";
  let vertex = 0;
  let preview = false;
  let feedback = "";
  let busy = false;
  let conflict = false;

  const strings = () => calibrationCopy[language];
  const dirty = () =>
    draft && JSON.stringify(draft) !== JSON.stringify(published?.config ?? DEFAULT_SPEC);
  const currentProfile = () =>
    profiles.find((profile) => profile.profile_id === byId("calibration-profiles").value);
  const polygonSelected = () => shape === "roi" || shape === "gesture_roi";

  function move(key, index, point) {
    if (busy || !staff || !draft) return;
    vertex = index;
    moveVertex(draft, key, index, point);
    render();
  }

  const chooseVertex = (index) => {
    vertex = index;
    render();
  };
  const diagram = createStage(byId("calibration-diagram"), { move, select: chooseVertex });
  const cameraStage = camera
    ? createStage(byId("camera-panel").querySelector(".camera-view"), {
        video: byId("camera-panel").querySelector("video"),
        move,
        select: chooseVertex,
      })
    : null;

  function invalid() {
    if (!draft) return "";
    if (
      !(draft.detection_confidence > 0 && draft.detection_confidence <= 1) ||
      ![draft.tracking_timeout_ms, draft.crossing_timeout_ms].every(Number.isSafeInteger) ||
      draft.tracking_timeout_ms <= 0 ||
      draft.tracking_timeout_ms >= draft.crossing_timeout_ms ||
      !(draft.line_hysteresis > 0 && draft.line_hysteresis < 0.5)
    )
      return "invalidSettings";
    return geometryError(draft);
  }

  function render() {
    const copy = strings();
    const edits = Boolean(staff && draft);
    panel.hidden = kiosk ? !tabletEditor || !deviceId : !staff;
    byId("calibration-tablet-link").hidden = kiosk || !staff;
    byId("calibration-device-form").hidden = kiosk || !staff;
    byId("calibration-current").hidden = !deviceId || !active;
    byId("calibration-current-version").textContent = active?.config_version ?? "";
    byId("calibration-workspace").hidden = !edits;
    byId("camera-calibration-shape-label").hidden = !tabletEditor || !edits || !camera.isLive();
    byId("calibration-feedback").hidden = !feedback;
    byId("calibration-feedback").textContent = copy[feedback] ?? "";
    const scene = {
      spec: draft,
      edit: !preview && !busy,
      show: edits,
      shape,
      vertex,
      label: copy[shape],
    };
    diagram.render(scene);
    cameraStage?.render(edits && tabletEditor ? scene : { spec: active?.config });
    if (!edits) return;
    const error = invalid();
    byId("calibration-version").textContent = published?.config_version ?? copy.unpublished;
    const fields = published?.config ?? DEFAULT_SPEC;
    const changes = [
      [["roi"], "roi"],
      [["lines"], "crossingLinesChanged"],
      [["gesture_roi"], "gesture_roi"],
      [["entry_order"], "direction"],
      [["orientation"], "orientation"],
      [
        [
          "detection_confidence",
          "tracking_timeout_ms",
          "crossing_timeout_ms",
          "line_hysteresis",
          "debug_overlays",
        ],
        "settings",
      ],
    ]
      .filter(([keys]) =>
        keys.some((key) => JSON.stringify(fields[key]) !== JSON.stringify(draft[key])),
      )
      .map(([, key]) => copy[key]);
    const summary = byId("calibration-dirty");
    summary.hidden = !changes.length;
    summary.textContent = changes.length
      ? copy.draft + " · " + new Intl.ListFormat(language).format(changes)
      : "";
    byId("calibration-guide").textContent = tabletEditor
      ? copy[camera.isLive() ? "tabletGuide" : "local"]
      : copy.remote;
    const entersAB = draft.entry_order === "a_then_b";
    byId("calibration-directions").textContent =
      copy.entry +
      " " +
      copy[entersAB ? "ab" : "ba"] +
      " / " +
      copy.exit +
      " " +
      copy[entersAB ? "ba" : "ab"];
    byId("calibration-preview").textContent = copy[preview ? "edit" : "preview"];
    byId("calibration-error").textContent = copy[error] ?? "";
    byId("calibration-error").hidden = !error;
    byId("calibration-shape").value = shape;
    byId("camera-calibration-shape").value = shape;
    byId("calibration-order").value = draft.entry_order;
    byId("calibration-rotation").value = draft.orientation.clockwise_degrees;
    byId("calibration-mirror").checked = draft.orientation.mirror_preview;
    for (const input of panel.querySelectorAll("[data-spec]")) {
      if (document.activeElement !== input) input.value = draft[input.dataset.spec];
    }
    for (const input of panel.querySelectorAll("[data-overlay]"))
      input.checked = draft.debug_overlays[input.dataset.overlay];
    byId("calibration-add").disabled =
      busy || preview || !polygonSelected() || draft[shape].length >= 32;
    byId("calibration-remove").disabled =
      busy || preview || !polygonSelected() || draft[shape].length <= 3;
    byId("calibration-publish").disabled = busy || Boolean(error) || conflict;
    byId("calibration-create-preset").disabled = busy || Boolean(error);
    byId("calibration-update-preset").disabled = busy || Boolean(error) || !currentProfile();
    byId("calibration-load-preset").disabled = busy || !currentProfile();
    byId("calibration-delete-preset").disabled = busy || !currentProfile();
    byId("calibration-refresh").disabled = busy;
  }

  function refreshProfileOptions(selected = "") {
    const select = byId("calibration-profiles");
    select.replaceChildren(
      new Option(strings().choose, ""),
      ...profiles.map((profile) => new Option(profile.name, profile.profile_id)),
    );
    select.value = selected;
    byId("calibration-profile-name").value = currentProfile()?.name ?? "";
  }

  function clearEditor() {
    target = published = draft = etag = undefined;
    profiles = [];
    refreshProfileOptions();
    conflict = preview = false;
    feedback = "";
    shape = "roi";
    vertex = 0;
  }

  function setStaff(next) {
    next = canEdit(next) ? next : undefined;
    if (staff?.csrf_token !== next?.csrf_token) {
      epoch += 1;
      clearEditor();
    }
    staff = next;
  }

  async function readConfig(id, tag) {
    try {
      return await api(configPath(id), { ifNoneMatch: tag });
    } catch (error) {
      if (error.status === 404 && error.etag === '"camera-0"')
        return { data: null, etag: error.etag };
      throw error;
    }
  }

  function applyConfig(config) {
    pendingConfig = undefined;
    active = config;
    render();
  }

  camera?.subscribeFrames(() => {
    if (pendingConfig !== undefined) applyConfig(pendingConfig);
  });
  let cameraState;
  camera?.subscribe(({ status }) => {
    if (status !== cameraState) {
      cameraState = status;
      render();
    }
  });

  async function refreshKiosk() {
    if (reading || !deviceId) return;
    reading = true;
    const id = deviceId;
    try {
      const result = await readConfig(id, activeTag).catch(() => null);
      if (id !== deviceId) return;
      const appliedVersion = pendingConfig?.config_version ?? active?.config_version ?? 0;
      if (result && !result.unchanged && (result.data?.config_version ?? 0) >= appliedVersion) {
        activeTag = result.etag;
        if (camera.isLive()) pendingConfig = result.data;
        else applyConfig(result.data);
      }
      if (tabletEditor) {
        const actor = await api("/auth/session").catch(() => null);
        if (id !== deviceId) return;
        setStaff(actor?.data);
        if (staff && !target) await open(id);
        else if (!staff) feedback = "access";
      }
    } finally {
      reading = false;
      render();
      if (deviceId && id !== deviceId) void refreshKiosk();
    }
  }

  async function operation(work, failure = "failed") {
    if (busy || !staff) return;
    busy = true;
    const generation = epoch;
    const csrf = staff.csrf_token;
    const current = () => generation === epoch;
    render();
    try {
      await work(csrf, current);
    } catch (error) {
      if (current()) {
        if (error.status === 401 || error.status === 403) {
          setStaff(undefined);
          feedback = "access";
        } else if (error.status === 412 && failure === "failed") {
          conflict = true;
          feedback = "conflict";
        } else {
          feedback = error.status === 422 ? "invalid" : failure;
        }
      }
    } finally {
      busy = false;
      render();
    }
  }

  function open(id, focus = false) {
    if (!uuid.test(id)) {
      feedback = "badId";
      render();
      return;
    }
    if (dirty() && !window.confirm(strings().discardPrompt)) return;
    feedback = "loading";
    return operation(async (_, current) => {
      const [config, named] = await Promise.all([readConfig(id), api(profilesPath(id))]);
      if (!current()) return;
      target = id;
      published = config.data;
      etag = config.etag;
      draft = duplicate(published?.config ?? DEFAULT_SPEC);
      profiles = named.data;
      refreshProfileOptions();
      preview = conflict = false;
      vertex = 0;
      feedback = "";
    }, "unavailable")?.then(() => {
      if (focus && target === id) byId("calibration-title").focus();
    });
  }

  byId("calibration-device-form").addEventListener("submit", (event) => {
    event.preventDefault();
    void open(byId("calibration-device").value.trim(), true);
  });
  function selectShape(event) {
    shape = event.target.value;
    vertex = 0;
    preview = false;
    render();
  }
  byId("calibration-shape").addEventListener("change", selectShape);
  byId("camera-calibration-shape").addEventListener("change", selectShape);
  byId("calibration-order").addEventListener("change", (event) => {
    draft.entry_order = event.target.value;
    render();
  });
  byId("calibration-rotation").addEventListener("change", (event) => {
    draft = rotateSpec(draft, Number(event.target.value));
    render();
  });
  byId("calibration-mirror").addEventListener("change", (event) => {
    draft.orientation.mirror_preview = event.target.checked;
    render();
  });
  for (const input of panel.querySelectorAll("[data-spec], [data-overlay]")) {
    input.addEventListener("change", () => {
      if (input.dataset.spec) draft[input.dataset.spec] = input.valueAsNumber;
      else draft.debug_overlays[input.dataset.overlay] = input.checked;
      render();
    });
  }
  byId("calibration-add").addEventListener("click", () => {
    const points = draft[shape];
    const point = midpoint(points[vertex], points[(vertex + 1) % points.length]).map(
      (coordinate) => Math.round(coordinate * 1e6) / 1e6,
    );
    points.splice(++vertex, 0, point);
    render();
  });
  byId("calibration-remove").addEventListener("click", () => {
    const points = draft[shape];
    points.splice(vertex, 1);
    vertex = Math.min(vertex, points.length - 1);
    if (shape === "roi")
      for (const line of ["a", "b"])
        draft.lines[line].forEach((p, i) => moveVertex(draft, line, i, p));
    render();
  });
  for (const [id, action] of [
    [
      "preview",
      () => {
        preview = !preview;
      },
    ],
    [
      "reset",
      () => {
        draft = duplicate(DEFAULT_SPEC);
        vertex = 0;
      },
    ],
    [
      "discard",
      () => {
        draft = duplicate(published?.config ?? DEFAULT_SPEC);
        vertex = 0;
      },
    ],
  ])
    byId("calibration-" + id).addEventListener("click", () => {
      action();
      render();
    });
  byId("calibration-refresh").addEventListener("click", () => {
    void open(target);
  });
  byId("calibration-publish").addEventListener("click", () => {
    void operation(async (csrf, current) => {
      const saved = await api(configPath(target), { method: "PUT", body: draft, csrf, etag });
      if (!current()) return;
      published = saved.data;
      etag = saved.etag;
      draft = duplicate(published.config);
      if (tabletEditor) {
        activeTag = saved.etag;
        if (camera.isLive()) pendingConfig = published;
        else applyConfig(published);
      }
      feedback = "saved";
    });
  });
  byId("calibration-profiles").addEventListener("change", () => {
    byId("calibration-profile-name").value = currentProfile()?.name ?? "";
    render();
  });
  byId("calibration-load-preset").addEventListener("click", () => {
    if (dirty() && !window.confirm(strings().discardPrompt)) return;
    draft = duplicate(currentProfile().config);
    vertex = 0;
    render();
  });
  for (const [id, method] of [
    ["create", "POST"],
    ["update", "PUT"],
    ["delete", "DELETE"],
  ]) {
    byId("calibration-" + id + "-preset").addEventListener("click", () => {
      if (method === "DELETE" && !window.confirm(strings().deletePrompt)) return;
      void operation(async (csrf, current) => {
        const profile = method === "POST" ? undefined : currentProfile();
        const path = profilesPath(target) + (profile ? "/" + profile.profile_id : "");
        const body =
          method === "DELETE"
            ? undefined
            : { name: byId("calibration-profile-name").value.trim(), config: draft };
        const rev = profile && '"profile-' + profile.profile_version + '"';
        const saved = await api(path, { method, body, csrf, etag: rev });
        const named = await api(profilesPath(target));
        if (!current()) return;
        profiles = named.data;
        refreshProfileOptions(saved.data?.profile_id);
        feedback = method === "DELETE" ? "profileDeleted" : "profileSaved";
      }, "profileConflict");
    });
  }

  return {
    open,
    localize(locale) {
      language = locale;
      for (const node of document.querySelectorAll("[data-calibration-copy]")) {
        node.textContent = strings()[node.dataset.calibrationCopy];
      }
      byId("calibration-diagram")
        .querySelector("svg")
        .setAttribute("aria-label", strings().diagram);
      refreshProfileOptions(byId("calibration-profiles").value);
      render();
    },
    session(session) {
      if (!kiosk) {
        setStaff(session);
        render();
        return;
      }
      const next = session?.device.device_id;
      if (next !== deviceId) {
        deviceId = next;
        active = activeTag = pendingConfig = undefined;
        setStaff(undefined);
      }
      render();
      if (deviceId) void refreshKiosk();
    },
  };
}
