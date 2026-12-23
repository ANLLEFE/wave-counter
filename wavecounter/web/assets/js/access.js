import { accessMessages } from "./access-locales.js";
import { createCalibrationEditor } from "./calibration-editor.js";
import { createKioskCamera } from "./kiosk-camera.js";
import { getMessages } from "./locales.js";

const byId = (id) => document.getElementById(id);
const kiosk = window.location.pathname === "/kiosk";
const sessionPath = kiosk ? "/devices/me/session" : "/auth/session";
const uuid = /^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/;
const picker = byId("language");
const status = byId("access-status");
const content = document.querySelector(".access-content");
const camera = kiosk ? createKioskCamera(byId("camera-panel")) : null;
const calibration = createCalibrationEditor({ kiosk, camera, api, uuid });
const controls = [...content.querySelectorAll("input, button")];

let language = navigator.language.toLowerCase().startsWith("tr") ? "tr" : "en";
try {
  const saved = localStorage.getItem("wavecounter.locale");
  if (saved === "en" || saved === "tr") language = saved;
} catch {
  // The page can still change languages when storage is unavailable.
}

let session;
let confirmed = false;
let selected;
let issued;
let credentialTag;
let registrationId;
let expiryTimer;
let codeTimer;
let busy = false;
let feedback = "checking";
let isError = false;
let previousSession = false;

const messages = () => accessMessages[language];
const devicePath = (id) => "/devices/" + id;
const displayTime = (value) =>
  new Intl.DateTimeFormat(language, { dateStyle: "medium", timeStyle: "short" }).format(
    new Date(value),
  );

function setStatus(key, error = false) {
  feedback = key;
  isError = error;
  status.textContent = messages()[key] ?? "";
  status.toggleAttribute("data-error", error);
}

function render() {
  const copy = messages();
  const signedIn = confirmed && Boolean(session);
  const signedOut = confirmed && !session;
  const admin = signedIn && session.user?.role === "admin";
  byId("main").toggleAttribute("data-camera-workspace", kiosk && signedIn);
  const title = kiosk ? (signedIn ? "enrolled" : "kiosk") : signedIn ? "workspace" : "staff";
  byId("access-title").textContent = copy[title];
  byId("access-description").textContent = copy[title + "Intro"];
  document.title = copy[title] + " · WaveCounter";
  byId("login-form").hidden = kiosk || !signedOut;
  byId("enroll-form").hidden = !kiosk || !signedOut;
  byId("session-panel").hidden = !signedIn;
  byId("logout").hidden = kiosk || !signedIn;
  byId("device-admin").hidden = !admin;
  byId("retry-access").hidden = confirmed || busy;

  if (signedIn) {
    byId("principal-label").textContent = kiosk ? copy.deviceLabel : copy.username;
    byId("principal-name").textContent = kiosk ? session.device.label : session.user.username;
    byId("scope-label").textContent = kiosk ? copy.deviceId : copy.role;
    byId("principal-scope").textContent = kiosk
      ? session.device.device_id
      : copy.roles[session.user.role];
    byId("session-expiry").textContent = displayTime(session.expires_at);
  } else {
    for (const id of ["principal-name", "principal-scope", "session-expiry"])
      byId(id).textContent = "";
  }
  byId("selected-device").hidden = !admin || !selected;
  byId("selected-name").textContent = selected?.label ?? "";
  byId("selected-id").textContent = selected?.device_id ?? "";
  byId("revoked-state").hidden = !selected?.revoked_at;
  byId("device-actions").hidden = Boolean(selected?.revoked_at);
  byId("rotation-note").hidden = Boolean(selected?.revoked_at);
  byId("issued").hidden = !admin || !issued;
  byId("issued-code").textContent = issued?.code ?? "";
  byId("code-expiry").textContent = issued
    ? copy.expires + " · " + displayTime(issued.expires_at)
    : "";
  byId("issue-code").disabled = busy || !credentialTag;
  setStatus(feedback, isError);
}

function localize() {
  document.documentElement.lang = language;
  picker.value = language;
  const labels = { ...getMessages(language), ...messages() };
  for (const element of document.querySelectorAll("[data-i18n]")) {
    element.textContent = labels[element.dataset.i18n];
  }
  const link = byId("switch-access");
  link.textContent = messages()[kiosk ? "staff" : "kiosk"];
  link.href = kiosk ? "/login" : "/kiosk";
  link.hidden = false;
  camera?.localize(language);
  calibration.localize(language);
  render();
}

class RequestError extends Error {
  constructor(statusCode, etag) {
    super("WaveCounter request failed");
    this.status = statusCode;
    this.etag = etag;
  }
}

async function api(path, { method = "GET", body, csrf, etag, ifNoneMatch } = {}) {
  const headers = { Accept: "application/json" };
  if (body) headers["Content-Type"] = "application/json";
  if (csrf) headers["X-CSRF-Token"] = csrf;
  if (etag) headers["If-Match"] = etag;
  if (ifNoneMatch) headers["If-None-Match"] = ifNoneMatch;
  const response = await fetch("/api/v1" + path, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
    mode: "same-origin",
    cache: "no-store",
    redirect: "error",
    signal: AbortSignal.timeout(8000),
  });
  const revision = response.headers.get("ETag");
  if (response.status === 304) return { unchanged: true, etag: revision };
  if (!response.ok) throw new RequestError(response.status, revision);
  return {
    data: response.status === 204 ? null : await response.json(),
    etag: revision,
  };
}

const errors = {
  400: "invalid",
  403: "forbidden",
  404: "notFound",
  409: "conflict",
  412: "refreshDevice",
  422: "invalid",
  428: "refreshDevice",
  429: "throttled",
};

function clearCode() {
  window.clearTimeout(codeTimer);
  issued = undefined;
  byId("issued-code").textContent = "";
}

function selectDevice(device, etag) {
  clearCode();
  selected = device;
  credentialTag = etag;
  byId("confirm-revoke").hidden = true;
  render();
}

function setSession(next) {
  window.clearTimeout(expiryTimer);
  const sessionChanged =
    session && (session.csrf_token !== next?.csrf_token || session.user?.role !== next?.user?.role);
  if (sessionChanged) {
    selectDevice(undefined, undefined);
    registrationId = undefined;
    for (const id of ["password", "enroll-code", "device-label", "find-id"]) byId(id).value = "";
  }
  session = next;
  confirmed = true;
  camera?.authorize(next);
  calibration.session(next);
  if (next) {
    previousSession = true;
    const remaining = Date.parse(next.expires_at) - Date.now();
    expiryTimer = window.setTimeout(
      () => {
        if (Date.parse(next.expires_at) <= Date.now()) {
          camera?.clear();
          calibration.session(null);
        }
        void checkSession();
      },
      Math.max(1000, Math.min(remaining, 2_147_000_000)),
    );
  }
  render();
}

async function readSession() {
  try {
    const { data } = await api(sessionPath);
    setSession(data);
    return true;
  } catch (error) {
    if (error.status !== 401) throw error;
    setSession(null);
    return false;
  }
}

function unconfirmed() {
  window.clearTimeout(expiryTimer);
  camera?.suspend("connectionLost", true);
  calibration.session(null);
  session = undefined;
  confirmed = false;
  selectDevice(undefined, undefined);
}

async function run(task, onError, announce = true) {
  if (busy) return;
  busy = true;
  content.setAttribute("aria-busy", "true");
  for (const control of controls) control.disabled = true;
  if (announce) setStatus("pending");
  try {
    await task();
  } catch (error) {
    onError(error);
  } finally {
    busy = false;
    content.setAttribute("aria-busy", "false");
    for (const control of controls) control.disabled = false;
    render();
  }
}

function checkSession() {
  return run(
    async () => {
      const active = await readSession();
      if (!active && previousSession) setStatus(kiosk ? "tabletEnded" : "expired", true);
      else if (feedback === "checking" || feedback === "offline") setStatus("");
    },
    () => {
      unconfirmed();
      setStatus("offline", true);
    },
    false,
  );
}

function onMutationError(error) {
  if (error.status === 401) {
    setSession(null);
    setStatus("expired", true);
  } else {
    setStatus(errors[error.status] ?? "offline", true);
  }
}

async function authenticate(path, body, rejected) {
  let result;
  try {
    result = await api(path, { method: "POST", body });
  } catch (error) {
    if (error.status === 401) {
      setStatus(rejected, true);
      return;
    }
    if (error instanceof RequestError && error.status < 500) throw error;
    // A failed response can follow a committed login or redemption.
    if (!(await readSession())) throw error;
  }
  if (result) setSession(result.data);
  setStatus("");
  byId("access-title").focus();
}

byId("login-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const username = byId("username").value.trim();
  const password = byId("password").value;
  byId("password").value = "";
  void run(
    () => authenticate("/auth/login", { username, password }, "invalidLogin"),
    onMutationError,
  );
});

byId("enroll-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const id = byId("device-id").value.trim();
  const code = byId("enroll-code").value.trim();
  byId("enroll-code").value = "";
  if (!uuid.test(id)) {
    setStatus("invalid", true);
    byId("device-id").focus();
    return;
  }
  void run(
    () => authenticate(devicePath(id) + "/enroll", { code }, "invalidCode"),
    onMutationError,
  );
});

byId("logout").addEventListener("click", () => {
  void run(async () => {
    try {
      await api("/auth/logout", { method: "POST", csrf: session.csrf_token });
      setSession(null);
    } catch (error) {
      if (error instanceof RequestError && error.status < 500) throw error;
      if (await readSession()) throw error;
    }
    previousSession = false;
    setStatus("signedOut");
    byId("access-title").focus();
  }, onMutationError);
});

async function loadDevice(id) {
  const [{ data }, { etag }] = await Promise.all([
    api(devicePath(id)),
    api(devicePath(id) + "/credential"),
  ]);
  selectDevice(data, etag);
}

byId("register-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const label = byId("device-label").value.trim();
  void run(async () => {
    registrationId ??= crypto.randomUUID();
    byId("find-id").value = registrationId;
    await api(devicePath(registrationId), {
      method: "PUT",
      body: { label },
      csrf: session.csrf_token,
    });
    await loadDevice(registrationId);
    registrationId = undefined;
    byId("device-label").value = "";
    setStatus("registered");
  }, onMutationError);
});

byId("find-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const id = byId("find-id").value.trim();
  if (!uuid.test(id)) {
    setStatus("invalid", true);
    return;
  }
  selectDevice(undefined, undefined);
  void run(async () => {
    await loadDevice(id);
    if (registrationId === id) registrationId = undefined;
    setStatus("");
  }, onMutationError);
});

byId("calibrate-selected").addEventListener("click", () => {
  if (selected && !selected.revoked_at) void calibration.open(selected.device_id, true);
});

byId("issue-code").addEventListener("click", () => {
  clearCode();
  void run(
    async () => {
      const { data, etag } = await api(devicePath(selected.device_id) + "/enrollment", {
        method: "POST",
        csrf: session.csrf_token,
        etag: credentialTag,
      });
      credentialTag = etag;
      issued = data;
      codeTimer = window.setTimeout(
        () => {
          clearCode();
          render();
        },
        Math.max(0, Date.parse(data.expires_at) - Date.now()),
      );
      setStatus("");
    },
    (error) => {
      credentialTag = undefined;
      if (!error.status || error.status >= 500) setStatus("unknownCode", true);
      else onMutationError(error);
    },
  );
});

byId("hide-code").addEventListener("click", () => {
  clearCode();
  render();
  byId("issue-code").focus();
});

async function copyEnrollmentValue(value, feedbackKey) {
  if (!value) return;
  try {
    await navigator.clipboard.writeText(value);
    setStatus(feedbackKey);
  } catch {
    setStatus("copyFailed", true);
  }
}

byId("copy-device-id").addEventListener("click", () => {
  void copyEnrollmentValue(selected?.device_id, "idCopied");
});
byId("copy-enroll-code").addEventListener("click", () => {
  void copyEnrollmentValue(issued?.code, "codeCopied");
});
byId("begin-revoke").addEventListener("click", () => {
  byId("confirm-revoke").hidden = false;
  byId("cancel-revoke").focus();
});
byId("cancel-revoke").addEventListener("click", () => {
  byId("confirm-revoke").hidden = true;
  byId("begin-revoke").focus();
});
byId("revoke-device").addEventListener("click", () => {
  void run(async () => {
    const id = selected.device_id;
    await api(devicePath(id), { method: "DELETE", csrf: session.csrf_token });
    await loadDevice(id);
    setStatus("revoked");
  }, onMutationError);
});

byId("retry-access").addEventListener("click", checkSession);
picker.addEventListener("change", () => {
  language = picker.value === "tr" ? "tr" : "en";
  try {
    localStorage.setItem("wavecounter.locale", language);
  } catch {
    // Locale still works during this visit.
  }
  localize();
});
window.addEventListener("pagehide", () => {
  clearCode();
  camera?.suspend("pageHidden");
});
window.addEventListener("pageshow", (event) => {
  if (event.persisted) void checkSession();
});
window.addEventListener("online", checkSession);
window.addEventListener("offline", () => camera?.suspend("connectionLost"));
document.addEventListener("visibilitychange", () => {
  if (document.hidden) camera?.suspend("pageHidden");
  else void checkSession();
});
document.addEventListener("freeze", () => camera?.suspend("pageHidden"));
document.addEventListener("resume", () => {
  if (!document.hidden) void checkSession();
});
window.setInterval(
  () => {
    if (!document.hidden && session) void checkSession();
  },
  kiosk ? 10000 : 30000,
);
localize();
void checkSession();
