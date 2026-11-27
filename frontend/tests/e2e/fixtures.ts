import { readFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import type { Page } from "@playwright/test";
export async function prove(
  page: Page,
  scenario:
    | "lifecycle"
    | "unknown"
    | "pending"
    | "dependent"
    | "partial"
    | "recommendations",
) {
  const sid = await page.evaluate(() =>
    localStorage.getItem("calpilot-session"),
  );
  const cookie = (await page.context().cookies()).find(
    (c) => c.name === "calpilot_browser",
  );
  if (!sid || !cookie) throw new Error("Synthetic workspace context missing");
  const code = readFileSync(
    new URL("./prove_records.py", import.meta.url),
    "utf8",
  );
  execFileSync(
    "docker",
    [
      "compose",
      "--env-file",
      "/dev/null",
      "-p",
      "calpilot-phase5-acceptance",
      "-f",
      "compose.yml",
      "exec",
      "-T",
      "backend",
      "python",
      "-c",
      code,
      sid,
      cookie.value,
      scenario,
    ],
    {
      cwd: new URL("../../../", import.meta.url),
      env: {
        ...process.env,
        POSTGRES_PASSWORD: "isolated-stack-only",
        APP_MODE: "mock",
        APP_ENV: "test",
        CAL_API_KEY: "",
        OPENAI_API_KEY: "",
      },
      timeout: 30000,
      stdio: "pipe",
    },
  );
}
