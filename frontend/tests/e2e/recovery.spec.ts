import { readFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { test, expect } from "@playwright/test";
import { prove } from "./fixtures";
test("UNKNOWN stays visible and read-only reconciliation never retries a mutation", async ({
  page,
  context,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Start a conversation" }).click();
  await expect(
    page.getByRole("textbox", { name: "Message CalPilot" }),
  ).toBeEnabled();
  const sid = await page.evaluate(() =>
    localStorage.getItem("calpilot-session"),
  );
  const cookie = (await context.cookies()).find(
    (c) => c.name === "calpilot_browser",
  );
  expect(cookie).toBeDefined();
  const code = readFileSync(
    new URL("./seed_recovery.py", import.meta.url),
    "utf8",
  );
  const env = {
    ...process.env,
    POSTGRES_PASSWORD: "isolated-stack-only",
    APP_MODE: "mock",
    APP_ENV: "test",
    CAL_API_KEY: "",
    OPENAI_API_KEY: "",
  };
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
      sid!,
      cookie!.value,
    ],
    {
      cwd: new URL("../../../", import.meta.url),
      env,
      timeout: 30000,
      stdio: "pipe",
    },
  );
  await page.reload();
  await expect(page.getByText(/outcome is unverified/)).toBeVisible();
  await expect(
    page.getByRole("button", { name: /Retry mutation/ }),
  ).toHaveCount(0);
  await page.getByRole("button", { name: "Check status (read only)" }).click();
  await expect(page.getByText("Recovery · inconclusive")).toBeVisible();
  await prove(page, "unknown");
  await page.screenshot({ path: "test-results/recovery.png", fullPage: true });
});
