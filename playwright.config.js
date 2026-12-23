import { mkdtempSync, rmSync, rmdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { defineConfig } from "@playwright/test";

const databaseDirectory = mkdtempSync(join(tmpdir(), "wavecounter-playwright-"));
const databasePath = join(databaseDirectory, "wavecounter.sqlite3");
process.once("exit", () => {
  for (const suffix of ["", "-wal", "-shm", "-journal"]) {
    rmSync(databasePath + suffix, { force: true });
  }
  rmdirSync(databaseDirectory);
});

export default defineConfig({
  testDir: "./tests/browser",
  outputDir: "artifacts/playwright/results",
  forbidOnly: Boolean(process.env.CI),
  reporter: "list",
  // The shared test server only admits two concurrent password verifications.
  workers: 2,
  metadata: { testDatabase: databasePath },
  use: { browserName: "chromium", baseURL: "http://127.0.0.1:8765", trace: "retain-on-failure" },
  webServer: {
    command:
      "uv run --locked --no-sync uvicorn wavecounter.app:create_app --factory --host 127.0.0.1 --port 8765 --no-access-log",
    url: "http://127.0.0.1:8765/api/v1/health/live",
    env: {
      WAVECOUNTER_DATABASE_PATH: databasePath,
      WAVECOUNTER_AUTH_ORIGIN: "http://127.0.0.1:8765",
    },
  },
});
