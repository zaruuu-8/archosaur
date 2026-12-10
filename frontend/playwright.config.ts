import { defineConfig } from "@playwright/test";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

// End-to-end tests run against a production build on separate ports (studio 3001, API 8011)
// with a throwaway runs folder, so they never touch results/api_runs/.
const runsDir = process.env.E2E_RUNS_DIR ?? mkdtempSync(join(tmpdir(), "archosaur-e2e-"));

export default defineConfig({
  testDir: "tests",
  timeout: 90_000,
  workers: 1,
  reporter: [["list"], ["json", { outputFile: "../results/milestone4/e2e_results.json" }]],
  use: { baseURL: "http://127.0.0.1:3001", channel: "chrome", viewport: { width: 1440, height: 900 } },
  webServer: [
    {
      command: "uv run --project .. --extra api uvicorn archosaur.api.app:app --host 127.0.0.1 --port 8011",
      url: "http://127.0.0.1:8011/api/health",
      env: { ARCHOSAUR_RUNS_DIR: runsDir },
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      command: "npx next build && npx next start -H 127.0.0.1 -p 3001",
      url: "http://127.0.0.1:3001/",
      env: { ARCHOSAUR_API: "http://127.0.0.1:8011", NEXT_DIST_DIR: ".next-e2e" },
      reuseExistingServer: false,
      timeout: 240_000,
    },
  ],
});
