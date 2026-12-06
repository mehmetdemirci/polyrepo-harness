import { defineConfig, devices } from "@playwright/test";

/**
 * BASE_URL: the web server — SPA, GET /api/me/overview and the /api proxy (docker compose: :8080).
 * API_URL:  the KrakenD api-gateway (docker compose publishes it on :8000).
 */
export const BASE_URL = process.env.BASE_URL ?? "http://localhost:8080";
export const API_URL = process.env.API_URL ?? "http://localhost:8000";

export default defineConfig({
  testDir: "./tests",
  // Serial on purpose: the rate-limit test must not starve the others of POST /api/bookings.
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  timeout: 30_000,
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    baseURL: BASE_URL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
