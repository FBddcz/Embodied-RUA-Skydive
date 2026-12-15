import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests-cockpit",
  outputDir: "./playwright-results/cockpit",
  timeout: 30000,
  expect: { timeout: 15000 },
  workers: 1,
  use: {
    baseURL: process.env.COCKPIT_TEST_URL || "http://127.0.0.1:8091",
    browserName: "chromium",
    channel: process.env.RUA_TEST_CHANNEL,
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
  },
});
