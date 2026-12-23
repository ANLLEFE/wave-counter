import { spawnSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { expect, test } from "@playwright/test";

// Authentication tests keep session credentials out of retained trace artifacts.
test.use({ trace: "off" });

test("staff and tablet access stay separate through enrollment, revocation and logout", async ({
  browser,
  page,
}, testInfo) => {
  const username = "ui-" + randomBytes(6).toString("hex");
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
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/admin");
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Staff workspace" })).toBeVisible();
  await expect(page.getByText("Administrator", { exact: true })).toBeVisible();
  await page.getByLabel("Tablet name").fill("<Tablet>");
  await page.getByRole("button", { name: "Register tablet" }).click();
  await expect(page.getByRole("heading", { name: "<Tablet>" })).toBeVisible();
  const id = await page.locator("#selected-id").textContent();
  await page.getByRole("button", { name: "Issue enrollment code" }).click();
  await expect(page.locator("#issued-code")).toBeVisible();
  const code = await page.locator("#issued-code").textContent();
  await page.context().grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.getByRole("button", { name: "Copy tablet ID" }).click();
  await expect(page.getByRole("status")).toHaveText("Tablet ID copied.");
  expect((await page.evaluate(() => navigator.clipboard.readText())) === id).toBe(true);
  await page.getByRole("button", { name: "Copy enrollment code" }).click();
  await expect(page.getByRole("status")).toHaveText("Enrollment code copied.");
  expect((await page.evaluate(() => navigator.clipboard.readText())) === code).toBe(true);

  const kioskContext = await browser.newContext({ baseURL: testInfo.project.use.baseURL });
  try {
    const kiosk = await kioskContext.newPage();
    kiosk.on("pageerror", (error) => errors.push(error.message));
    await kiosk.setViewportSize({ width: 390, height: 844 });
    await kiosk.goto("/kiosk");
    await kiosk.getByLabel("Language").selectOption("tr");
    await kiosk.getByLabel("Tablet kimliği", { exact: true }).fill(id);
    await kiosk.getByLabel("Kayıt kodu").fill(code);
    const recheck = kiosk.waitForResponse("**/api/v1/devices/me/session");
    await kiosk
      .locator("html")
      .evaluate((html) => html.ownerDocument.dispatchEvent(new Event("visibilitychange")));
    expect((await recheck).status()).toBe(401);
    await expect(kiosk.getByRole("button", { name: "Tableti kaydet" })).toBeEnabled();
    expect((await kiosk.getByLabel("Kayıt kodu").inputValue()) === code).toBe(true);
    await kiosk.getByRole("button", { name: "Tableti kaydet" }).click();
    await expect(kiosk.getByRole("heading", { name: "Tablet kaydedildi" })).toBeVisible();
    await kiosk.reload();
    await expect(kiosk.getByRole("heading", { name: "Tablet kaydedildi" })).toBeVisible();
    expect(await kiosk.locator("html").evaluate((html) => html.scrollWidth)).toBe(390);
    expect((await kioskContext.request.get("/api/v1/auth/session")).status()).toBe(401);
    expect((await page.request.get("/api/v1/devices/me/session")).status()).toBe(401);
    expect((await kioskContext.request.get("/api/v1/devices/" + id)).status()).toBe(401);
    await page.getByRole("button", { name: "Revoke tablet" }).click();
    await page.getByRole("button", { name: "Confirm revocation" }).click();
    await expect(page.getByText("Tablet revoked", { exact: true }).first()).toBeVisible();
    await kiosk.reload();
    await expect(kiosk.getByRole("heading", { name: "Tablet kaydı" })).toBeVisible();
    await page.getByRole("button", { name: "Sign out" }).click();
    await expect(page.getByRole("heading", { name: "Staff sign-in" })).toBeVisible();
    expect((await page.request.get("/api/v1/auth/session")).status()).toBe(401);
    expect(errors).toEqual([]);
  } finally {
    await kioskContext.close();
  }
});
