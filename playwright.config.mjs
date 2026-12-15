import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/browser",
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  retries: 0,
  reporter: "list",
  outputDir: "artifacts/browser",
  use: {
    browserName: "chromium",
    baseURL: "http://localhost:8765",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  webServer: {
    command: "python -m http.server 8765 --bind localhost --directory docs",
    url: "http://localhost:8765",
    reuseExistingServer: false,
  },
});
