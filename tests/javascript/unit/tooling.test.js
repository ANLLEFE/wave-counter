import { expect, test } from "vitest";
import { toolingStatus } from "../../fixtures/tooling/status.js";

test("loads the tooling fixture as a native ES module", () => {
  expect(toolingStatus).toBe("ES module loaded");
});
