import { spawnSync } from "node:child_process";
import { randomBytes, randomUUID } from "node:crypto";
import { expect, test } from "@playwright/test";

test.use({
  permissions: ["camera"],
  launchOptions: {
    args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"],
  },
  trace: "off",
});

function python(database, program, data) {
  const result = spawnSync("uv", ["run", "--locked", "--no-sync", "python", "-c", program], {
    env: { ...process.env, WAVECOUNTER_DATABASE_PATH: database },
    input: JSON.stringify(data),
  });
  expect(result.status).toBe(0);
}

async function registerTablet(browser, testInfo) {
  const origin = testInfo.project.use.baseURL;
  const database = testInfo.config.metadata.testDatabase;
  const username = "camera-" + randomBytes(6).toString("hex");
  const password = randomBytes(24).toString("base64url");
  python(
    database,
    "import json,sys; from wavecounter.app import open_database; from wavecounter.auth import provision_user; from wavecounter.config import Settings; provision_user(open_database(Settings.from_env()), *json.load(sys.stdin), 'admin')",
    [username, password],
  );
  const admin = await browser.newContext({ baseURL: origin });
  const login = await admin.request.post("/api/v1/auth/login", {
    headers: { Origin: origin },
    data: { username, password },
  });
  expect(login.status()).toBe(200);
  const headers = { Origin: origin, "X-CSRF-Token": (await login.json()).csrf_token };
  const id = randomUUID();
  const device = "/api/v1/devices/" + id;
  expect(
    (await admin.request.put(device, { headers, data: { label: "Camera test tablet" } })).status(),
  ).toBe(201);
  const credential = await admin.request.get(device + "/credential");
  const issued = await admin.request.post(device + "/enrollment", {
    headers: { ...headers, "If-Match": credential.headers().etag },
  });
  expect(issued.status()).toBe(201);
  return {
    id,
    code: (await issued.json()).code,
    database,
    revoke: () => admin.request.delete(device, { headers }),
    close: () => admin.close(),
  };
}

async function observeCamera(page) {
  await page.addInitScript(() => {
    const media = navigator.mediaDevices;
    const acquire = media.getUserMedia.bind(media);
    const probe = { requests: [], tracks: [], deny: false };
    globalThis.cameraProbe = probe;
    media.getUserMedia = async (constraints) => {
      probe.requests.push(constraints);
      if (probe.deny) throw new DOMException("Fixture denial", "NotAllowedError");
      const stream = await acquire(constraints);
      probe.tracks.push(...stream.getTracks());
      return stream;
    };
  });
}

async function enroll(page, tablet) {
  await page.getByLabel("Tablet ID", { exact: true }).fill(tablet.id);
  await page.getByLabel("Enrollment code", { exact: true }).fill(tablet.code);
  await page.getByRole("button", { name: "Enroll tablet" }).click();
  await expect(page.getByRole("heading", { name: "Tablet enrolled" })).toBeVisible();
}

async function setHidden(page, hidden) {
  await page.locator("html").evaluate((html, hidden) => {
    const doc = html.ownerDocument;
    Object.defineProperty(doc, "hidden", { value: hidden, configurable: true });
    doc.dispatchEvent(new Event("visibilitychange"));
  }, hidden);
}

const cameraStatus = (page) => page.locator("#camera-status");
const start = (page) => page.getByRole("button", { name: "Start camera" });
const count = (page) => page.evaluate(() => globalThis.cameraProbe.requests.length);
const trackStates = (page) =>
  page.evaluate(() => globalThis.cameraProbe.tracks.map((track) => [track.kind, track.readyState]));

test("authenticated kiosk plays one native fake feed, recovers, and releases it after revocation", async ({
  page,
  browser,
}, testInfo) => {
  const tablet = await registerTablet(browser, testInfo);
  try {
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    const writes = [];
    page.on("request", (request) => {
      if (request.method() !== "GET") writes.push(request.method());
    });
    await observeCamera(page);
    await page.goto("/kiosk");
    await expect(page.getByRole("heading", { name: "Tablet enrollment" })).toBeVisible();
    await expect(start(page)).toBeHidden();
    expect(await count(page)).toBe(0);
    await enroll(page, tablet);
    expect(await count(page)).toBe(0);
    writes.length = 0;
    await start(page).click();
    await expect(cameraStatus(page)).toHaveText("Camera live");
    await expect(page.locator("#camera-resolution")).toHaveText("1280 × 720");
    await expect(page.locator("#camera-rate")).toHaveText(/^[1-9][0-9]* FPS$/);
    expect(await count(page)).toBe(1);
    expect(await trackStates(page)).toEqual([["video", "live"]]);
    expect(await page.evaluate(() => globalThis.cameraProbe.requests[0])).toMatchObject({
      audio: false,
      video: { facingMode: { ideal: "user" } },
    });

    for (const width of [390, 768, 1440]) {
      await page.setViewportSize({ width, height: 850 });
      await page.locator("html").evaluate((html) => {
        html.scrollTop = 0;
      });
      expect(await page.locator("html").evaluate((html) => html.scrollWidth)).toBe(width);
      await expect(page.getByRole("button", { name: "Stop camera" })).toBeInViewport();
      if (process.env.WAVECOUNTER_CAMERA_SCREENSHOTS === "1") {
        await page.screenshot({ path: ".tooling/p2-04-camera-" + width + ".png" });
      }
    }
    await page.getByLabel("Language").selectOption("tr");
    await expect(cameraStatus(page)).toHaveText("Kamera açık");
    await page.getByRole("button", { name: "Kamerayı kapat" }).click();
    await expect(cameraStatus(page)).toHaveText("Kamera kapalı");
    expect(await trackStates(page)).toEqual([["video", "ended"]]);
    await page.getByRole("button", { name: "Kamerayı aç" }).click();
    await expect(cameraStatus(page)).toHaveText("Kamera açık");

    await setHidden(page, true);
    await expect(cameraStatus(page)).toHaveText("Kamera duraklatıldı");
    expect(await trackStates(page)).toEqual([
      ["video", "ended"],
      ["video", "ended"],
    ]);
    await setHidden(page, false);
    await expect(cameraStatus(page)).toHaveText("Kamera açık");

    await page.evaluate(() => {
      const track = globalThis.cameraProbe.tracks.at(-1);
      track.stop();
      track.dispatchEvent(new Event("ended"));
    });
    await expect(cameraStatus(page)).toHaveText("Kamera açık");
    expect(await count(page)).toBe(4);
    expect((await tablet.revoke()).status()).toBe(204);
    await expect(page.getByRole("heading", { name: "Tablet kaydı" })).toBeVisible({
      timeout: 15000,
    });
    expect((await trackStates(page)).every(([, state]) => state === "ended")).toBe(true);
    expect(
      await page.locator("#camera-panel video").evaluate((video) => video.srcObject),
    ).toBeNull();
    expect(writes).toEqual([]);
    expect(errors).toEqual([]);
  } finally {
    await tablet.close();
  }
});

test("permission denial can be retried and an expired device session releases the camera", async ({
  page,
  browser,
}, testInfo) => {
  const tablet = await registerTablet(browser, testInfo);
  try {
    await observeCamera(page);
    await page.goto("/kiosk");
    await enroll(page, tablet);
    await page.evaluate(() => {
      globalThis.cameraProbe.deny = true;
    });
    await start(page).click();
    await expect(cameraStatus(page)).toHaveText("Camera access blocked");
    expect(await count(page)).toBe(1);
    expect(await trackStates(page)).toEqual([]);
    await page.evaluate(() => {
      globalThis.cameraProbe.deny = false;
    });
    await page.getByRole("button", { name: "Try again" }).click();
    await expect(cameraStatus(page)).toHaveText("Camera live");

    python(
      tablet.database,
      [
        "import json, sys",
        "from wavecounter.app import open_database",
        "from wavecounter.config import Settings",
        "with open_database(Settings.from_env()).transaction() as connection:",
        "    connection.execute('UPDATE auth_sessions SET created_at=?, expires_at=? WHERE device_id=?', ('2000-01-01T00:00:00.000Z','2000-01-02T00:00:00.000Z',json.load(sys.stdin)))",
      ].join("\n"),
      tablet.id,
    );
    const sessionCheck = page.waitForResponse("**/api/v1/devices/me/session");
    await setHidden(page, false);
    expect((await sessionCheck).status()).toBe(401);
    await expect(page.getByRole("heading", { name: "Tablet enrollment" })).toBeVisible();
    expect(await trackStates(page)).toEqual([["video", "ended"]]);
    expect(
      await page.locator("#camera-panel video").evaluate((video) => video.srcObject),
    ).toBeNull();
  } finally {
    await tablet.close();
  }
});
