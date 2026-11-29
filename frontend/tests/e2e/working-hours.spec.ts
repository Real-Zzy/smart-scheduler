import { test, expect } from "@playwright/test";

test("working hours are read only and available before starting a conversation", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByText("MOCK MODE", { exact: true })).toBeVisible();
  const requests: string[] = [];
  page.on("request", (request) => {
    if (request.url().includes("/api/v1/"))
      requests.push(`${request.method()} ${new URL(request.url()).pathname}`);
  });
  const before = await (await page.request.get("/api/v1/sessions")).json();
  await page.getByRole("button", { name: "View working hours" }).click();
  const dialog = page.getByRole("dialog", {
    name: "Working hours",
    exact: true,
  });
  await expect(
    dialog.getByRole("table", { name: "Weekly working hours" }),
  ).toBeVisible();
  for (const day of ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]) {
    await expect(
      dialog.getByRole("row", { name: `${day} 9:00 AM – 5:00 PM` }),
    ).toBeVisible();
  }
  await expect(
    dialog.getByRole("row", { name: "Saturday Unavailable" }),
  ).toBeVisible();
  await expect(
    dialog.getByRole("row", { name: "Sunday Unavailable" }),
  ).toBeVisible();
  await expect(
    dialog.getByText("Time zone: UTC", { exact: true }),
  ).toBeVisible();
  await expect(dialog.getByRole("textbox")).toHaveCount(0);
  await expect(
    dialog.getByRole("button", { name: /confirm|save/i }),
  ).toHaveCount(0);
  await dialog.getByRole("button", { name: "Refresh working hours" }).click();
  await expect(dialog.getByRole("table")).toBeVisible();
  await page.screenshot({ path: "test-results/working-hours.png" });
  await dialog.getByRole("button", { name: "Close working hours" }).click();
  await expect(dialog).toHaveCount(0);
  expect(await (await page.request.get("/api/v1/sessions")).json()).toEqual(
    before,
  );
  expect(requests).toContain("GET /api/v1/working-hours");
  expect(requests.every((request) => request.startsWith("GET "))).toBeTruthy();
});
