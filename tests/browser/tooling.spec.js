import { fileURLToPath } from "node:url";
import { expect, test } from "@playwright/test";

test("Chromium loads a native browser module from the tooling fixture", async ({ page }) => {
  const fixturePath = (name) =>
    fileURLToPath(new URL(`../fixtures/tooling/${name}`, import.meta.url));

  await page.route("https://wavecounter.test/", (route) =>
    route.fulfill({ path: fixturePath("index.html"), contentType: "text/html" }),
  );
  await page.route("https://wavecounter.test/status.js", (route) =>
    route.fulfill({ path: fixturePath("status.js"), contentType: "text/javascript" }),
  );

  await page.goto("https://wavecounter.test/");
  await expect(page.getByRole("status")).toHaveText("ES module loaded");
});
