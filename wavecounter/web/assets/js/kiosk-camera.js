import { CameraEngine } from "./camera.js";

const messages = {
  en: {
    heading: "Camera preview",
    resolution: "Resolution",
    frameRate: "Frame rate",
    start: "Start camera",
    stop: "Stop camera",
    retry: "Try again",
    idle: ["Camera off", "Start the camera to check the tablet’s view."],
    starting: ["Opening camera", "Allow camera access if Chrome asks."],
    live: ["Camera live", ""],
    paused: ["Camera paused", "The preview resumes after this kiosk is active and verified."],
    recovering: ["Reconnecting camera", "The preview will return if the camera is available."],
    permission: [
      "Camera access blocked",
      "Allow Camera access in Chrome’s site settings, then try again.",
    ],
    unavailable: ["Camera unavailable", "Connect or enable a camera, then try again."],
    inUse: [
      "Camera in use",
      "Close the other WaveCounter kiosk tab or stop its camera, then try again.",
    ],
    interrupted: ["Camera interrupted", "Check that the camera is available, then try again."],
    unsupported: [
      "Camera access unavailable",
      "Open the kiosk in Chrome through its trusted HTTPS address.",
    ],
    playback: ["Preview could not start", "Try opening the camera again."],
  },
  tr: {
    heading: "Kamera önizlemesi",
    resolution: "Çözünürlük",
    frameRate: "Kare hızı",
    start: "Kamerayı aç",
    stop: "Kamerayı kapat",
    retry: "Yeniden dene",
    idle: ["Kamera kapalı", "Tabletin görüş alanını kontrol etmek için kamerayı açın."],
    starting: ["Kamera açılıyor", "Chrome sorarsa kamera erişimine izin verin."],
    live: ["Kamera açık", ""],
    paused: [
      "Kamera duraklatıldı",
      "Kiosk yeniden etkinleşip doğrulandığında önizleme devam eder.",
    ],
    recovering: [
      "Kameraya yeniden bağlanılıyor",
      "Kamera kullanılabilir olduğunda önizleme geri gelir.",
    ],
    permission: [
      "Kamera erişimi engellendi",
      "Chrome site ayarlarından kameraya izin verip yeniden deneyin.",
    ],
    unavailable: [
      "Kamera kullanılamıyor",
      "Kamerayı bağlayın veya etkinleştirin ve yeniden deneyin.",
    ],
    inUse: [
      "Kamera kullanımda",
      "Diğer WaveCounter kiosk sekmesini veya kamerasını kapatıp yeniden deneyin.",
    ],
    interrupted: ["Kamera bağlantısı kesildi", "Kamerayı kontrol edip yeniden deneyin."],
    unsupported: [
      "Kamera erişimi kullanılamıyor",
      "Kiosku Chrome’da güvenilir HTTPS adresinden açın.",
    ],
    playback: ["Önizleme başlatılamadı", "Kamerayı yeniden açmayı deneyin."],
  },
};

export function createKioskCamera(panel) {
  const video = panel.querySelector("video");
  const engine = new CameraEngine(video);
  const status = panel.querySelector("#camera-status");
  const detail = panel.querySelector("#camera-detail");
  const resolution = panel.querySelector("#camera-resolution");
  const rate = panel.querySelector("#camera-rate");
  const control = panel.querySelector("#camera-control");
  let language = "en";
  let principal;
  let expiresAt = 0;

  const canStop = (state) => ["starting", "live", "paused", "recovering"].includes(state);

  function render({ status: state, width, height, fps } = engine.state) {
    const copy = messages[language];
    const [label, hint] = copy[state];
    panel.dataset.state = state;
    if (status.textContent !== label) status.textContent = label;
    if (detail.textContent !== hint) detail.textContent = hint;
    detail.hidden = !hint;
    resolution.textContent = width ? width + " × " + height : "—";
    rate.textContent = fps === null ? "—" : fps + (language === "tr" ? " kare/sn" : " FPS");
    control.textContent = canStop(state) ? copy.stop : state === "idle" ? copy.start : copy.retry;
    control.disabled = state === "unsupported";
  }

  engine.subscribe(render);
  control.addEventListener("click", () => {
    if (!principal || document.hidden || expiresAt <= Date.now()) return;
    if (canStop(engine.state.status)) engine.stop();
    else if (engine.state.status === "idle") engine.start();
    else engine.restart();
  });

  function clear() {
    principal = undefined;
    expiresAt = 0;
    engine.stop();
    panel.hidden = true;
  }

  return {
    isLive: () => engine.state.status === "live",
    subscribe: (listener) => engine.subscribe(listener),
    subscribeFrames: (listener) => engine.subscribeFrames(listener),
    authorize(session) {
      if (!session || Date.parse(session.expires_at) <= Date.now()) {
        clear();
        return;
      }
      if (principal && principal !== session.csrf_token) engine.stop();
      principal = session.csrf_token;
      expiresAt = Date.parse(session.expires_at);
      panel.hidden = false;
      if (!document.hidden && navigator.onLine) engine.resume();
    },
    suspend(reason, hide = false) {
      engine.suspend(reason);
      if (hide) panel.hidden = true;
    },
    clear,
    localize(locale) {
      language = locale;
      for (const element of panel.querySelectorAll("[data-camera-copy]")) {
        element.textContent = messages[locale][element.dataset.cameraCopy];
      }
      render();
    },
  };
}
