import { spawnSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { expect, test } from "@playwright/test";

test.use({
  trace: "off",
  launchOptions: { args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"] },
});

async function signIn(page, username, password) {
  await page.goto("/login");
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Staff workspace" })).toBeVisible();
}

test("staff publishes from a touch diagram and the enrolled tablet verifies the active layout on one stream", async ({
  browser,
}, testInfo) => {
  test.setTimeout(45000);
  const username = "calibration-" + randomBytes(6).toString("hex");
  const password = randomBytes(24).toString("base64url");
  const provision = spawnSync(
    "uv",
    [
      "run",
      "--locked",
      "--no-sync",
      "python",
      "-c",
      "import json,sys; from wavecounter.app import open_database; from wavecounter.auth import provision_user; from wavecounter.config import Settings; provision_user(open_database(Settings.from_env()), *json.load(sys.stdin), 'admin')",
    ],
    {
      env: { ...process.env, WAVECOUNTER_DATABASE_PATH: testInfo.config.metadata.testDatabase },
      input: JSON.stringify([username, password]),
    },
  );
  expect(provision.status).toBe(0);

  const origin = testInfo.project.use.baseURL;
  const staff = await browser.newContext({
    baseURL: origin,
    locale: "en-US",
    hasTouch: true,
    viewport: { width: 390, height: 850 },
  });
  const tablet = await browser.newContext({
    baseURL: origin,
    locale: "en-US",
    permissions: ["camera"],
  });
  try {
    const remote = await staff.newPage();
    const kiosk = await tablet.newPage();
    const errors = [];
    for (const page of [remote, kiosk]) {
      page.on("pageerror", (error) => errors.push(error.message));
      await page.addInitScript(() => {
        const native = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
        globalThis.calibrationAcquisitions = 0;
        navigator.mediaDevices.getUserMedia = (...args) => {
          globalThis.calibrationAcquisitions += 1;
          return native(...args);
        };
      });
    }

    await signIn(remote, username, password);
    await remote.getByLabel("Tablet name", { exact: true }).fill("North entry");
    await remote.getByRole("button", { name: "Register tablet" }).click();
    await expect(remote.getByRole("heading", { name: "North entry" })).toBeVisible();
    const id = await remote.locator("#selected-id").textContent();
    await remote.getByRole("button", { name: "Issue enrollment code" }).click();
    await expect(remote.locator("#issued-code")).toBeVisible();
    const code = await remote.locator("#issued-code").textContent();
    await remote.locator("#calibrate-selected").click();
    await expect(remote.locator("#calibration-version")).toHaveText("Unpublished");
    for (const width of [390, 768, 1440]) {
      await remote.setViewportSize({ width, height: 900 });
      expect(await remote.locator("html").evaluate((html) => html.scrollWidth)).toBe(width);
    }
    await remote.setViewportSize({ width: 390, height: 850 });
    await remote.locator("#calibration-shape").selectOption("a");
    const handle = remote.locator("#calibration-diagram [data-index='0'] .calibration-dot");
    await handle.scrollIntoViewIfNeeded();
    const box = await handle.boundingBox();
    const x = box.x + box.width / 2;
    const y = box.y + box.height / 2;
    const session = await staff.newCDPSession(remote);
    await session.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [{ x, y }] });
    await session.send("Input.dispatchTouchEvent", {
      type: "touchMove",
      touchPoints: [{ x: x + 24, y }],
    });
    await session.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
    await expect(remote.locator("#calibration-dirty")).toBeVisible();
    await remote.getByLabel("Entry direction").selectOption("b_then_a");
    await remote.getByLabel("Mirror preview").check();
    await remote.getByRole("button", { name: "Preview draft" }).click();
    await expect(remote.locator("#calibration-diagram [data-index]")).toHaveCount(0);
    await remote.getByRole("button", { name: "Publish calibration" }).click();
    await expect(remote.locator("#calibration-version")).toHaveText("1");
    expect(await remote.evaluate(() => globalThis.calibrationAcquisitions)).toBe(0);
    const configPath = "/api/v1/devices/" + id + "/camera-config";
    const current = await staff.request.get(configPath);
    const published = (await current.json()).config;
    expect(published.lines.a[0][0]).toBeGreaterThan(0.4);
    expect(published.entry_order).toBe("b_then_a");

    await remote.getByText("Named presets", { exact: true }).click();
    await remote.getByLabel("Preset name").fill("Evening");
    await remote.getByRole("button", { name: "Create preset" }).click();
    await expect(remote.locator("#calibration-feedback")).toHaveText("Preset saved.");
    await remote.getByRole("button", { name: "Reset layout" }).click();
    remote.once("dialog", (dialog) => dialog.accept());
    await remote.getByRole("button", { name: "Load preset" }).click();
    await expect(remote.getByLabel("Mirror preview")).toBeChecked();
    const auth = await staff.request.get("/api/v1/auth/session");
    const changed = await staff.request.put(configPath, {
      data: { ...published, entry_order: "a_then_b" },
      headers: {
        Origin: origin,
        "If-Match": '"camera-1"',
        "X-CSRF-Token": (await auth.json()).csrf_token,
      },
    });
    expect(changed.status()).toBe(200);
    await remote.getByRole("button", { name: "Publish calibration" }).click();
    await expect(remote.locator("#calibration-feedback")).toContainText("Another editor");
    await remote.getByRole("button", { name: "Load latest revision" }).click();
    await expect(remote.locator("#calibration-version")).toHaveText("2");
    if (process.env.WAVECOUNTER_CALIBRATION_SCREENSHOTS === "1") {
      await remote.setViewportSize({ width: 1440, height: 950 });
      await remote.locator("#calibration-panel").scrollIntoViewIfNeeded();
      await remote.screenshot({ path: ".tooling/p2-05-staff.png" });
    }

    await kiosk.goto("/kiosk");
    await kiosk.getByLabel("Tablet ID", { exact: true }).fill(id);
    await kiosk.getByLabel("Enrollment code", { exact: true }).fill(code);
    await kiosk.getByRole("button", { name: "Enroll tablet" }).click();
    await expect(kiosk.locator("#calibration-current-version")).toHaveText("2");
    await expect(kiosk.locator("#calibration-panel")).toBeHidden();
    await signIn(kiosk, username, password);
    await kiosk.getByRole("link", { name: "Calibrate on this tablet" }).click();
    await expect(kiosk.locator("#calibration-version")).toHaveText("2");
    await kiosk.getByRole("button", { name: "Start camera" }).click();
    await expect(kiosk.locator("#camera-status")).toHaveText("Camera live");
    await expect(kiosk.locator("#camera-calibration-overlay [data-index]")).toHaveCount(4);
    const mouseHandle = kiosk.locator(
      "#camera-calibration-overlay [data-index='0'] .calibration-dot",
    );
    await mouseHandle.scrollIntoViewIfNeeded();
    const point = await mouseHandle.boundingBox();
    await kiosk.mouse.move(point.x + point.width / 2, point.y + point.height / 2);
    await kiosk.mouse.down();
    await kiosk.mouse.move(point.x + point.width / 2 + 18, point.y + point.height / 2 + 10);
    await kiosk.mouse.up();
    await expect(kiosk.locator("#calibration-dirty")).toBeVisible();
    await kiosk.getByRole("button", { name: "Discard changes" }).click();
    await kiosk.getByLabel("Rotation").selectOption("90");
    await kiosk.getByRole("button", { name: "Publish calibration" }).click();
    await expect(kiosk.locator("#calibration-current-version")).toHaveText("3");
    await expect(kiosk.locator("#camera-status")).toHaveText("Camera live");
    expect(await kiosk.evaluate(() => globalThis.calibrationAcquisitions)).toBe(1);
    await kiosk.getByLabel("Language").selectOption("tr");
    await expect(kiosk.getByRole("heading", { name: "Kamera kalibrasyonu" })).toBeVisible();
    if (process.env.WAVECOUNTER_CALIBRATION_SCREENSHOTS === "1") {
      await kiosk.locator("#camera-panel").scrollIntoViewIfNeeded();
      await kiosk.screenshot({ path: ".tooling/p2-05-tablet.png" });
    }
    expect(errors).toEqual([]);
  } finally {
    await staff.close();
    await tablet.close();
  }
});
