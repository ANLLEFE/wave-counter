import { expect, test } from "@playwright/test";

test("serves the real shell and health endpoint with localized recovery controls", async ({
  page,
}) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Workspace overview");
  await expect(page.getByRole("status")).toContainText("Connected");
  await expect(page.getByText("Unavailable", { exact: true })).toHaveCount(2);
  const retry = page.waitForResponse("**/api/v1/health/live");
  await page.getByRole("button", { name: "Check connection" }).click();
  const response = await retry;
  expect(await response.json()).toEqual({ status: "live" });
  expect(response.headers()["x-request-id"]).toMatch(/^[0-9a-f-]{36}$/);
  await page.getByLabel("Language").selectOption("tr");
  await expect(page.locator("html")).toHaveAttribute("lang", "tr");
  await expect(page.getByRole("status")).toContainText("Bağlı");
  await page.reload();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Çalışma alanı");
  await page.getByLabel("Dil").selectOption("en");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Workspace overview");
  expect(errors).toEqual([]);
});

test("shows pending and unavailable states and recovers after an invalid response", async ({
  page,
}) => {
  let release;
  const pending = new Promise((resolve) => {
    release = resolve;
  });
  const route = "**/api/v1/health/live";
  await page.route(route, async (request) => {
    await pending;
    await request.fulfill({ status: 503 });
  });
  await page.goto("/");
  await expect(page.getByRole("status")).toContainText("Checking connection");
  await expect(page.getByRole("button")).toBeDisabled();
  release();
  await expect(page.getByRole("status")).toContainText("Service unavailable");
  await page.unroute(route);
  await page.route(route, (request) =>
    request.fulfill({ status: 200, json: { status: "unknown" } }),
  );
  await page.getByRole("button", { name: "Check connection" }).click();
  await expect(page.getByRole("status")).toContainText("Could not verify connection");
  await page.unroute(route);
  await page.getByRole("button", { name: "Check connection" }).click();
  await expect(page.getByRole("status")).toContainText("Connected");
});

test("reflects browser offline state and checks again when online", async ({ context, page }) => {
  await page.goto("/");
  await expect(page.getByRole("status")).toContainText("Connected");
  await context.setOffline(true);
  await expect(page.getByRole("status")).toContainText("Offline");
  await context.setOffline(false);
  await expect(page.getByRole("status")).toContainText("Connected");
});

for (const width of [390, 768, 1440]) {
  test(`keeps the shell and controls usable at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");
    await expect(page.getByRole("status")).toContainText("Connected");
    await page.keyboard.press("Tab");
    await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(page.getByRole("main")).toBeFocused();
    await page.getByLabel("Language").selectOption("tr");
    await expect(page.getByRole("button", { name: "Bağlantıyı kontrol et" })).toBeInViewport();
    expect(await page.locator("html").evaluate((element) => element.scrollWidth)).toBe(width);
  });
}
