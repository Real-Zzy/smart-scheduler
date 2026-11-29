import { test, expect } from "@playwright/test";

test("owned ordinary event types require a reviewed explicit save and survive reload", async ({
  page,
}) => {
  test.setTimeout(120000);
  await page.goto("/");
  await expect(page.getByText("MOCK MODE", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: /^view \d+ event types?$/ }).click();
  await page
    .getByRole("combobox", { name: "Event type", exact: true })
    .selectOption("2");
  await page
    .getByRole("textbox", { name: "Name", exact: true })
    .fill("Flexible consultation");
  await page
    .getByRole("textbox", { name: "Description", exact: true })
    .fill("Synthetic reviewed event settings");
  await page
    .getByRole("spinbutton", {
      name: "Default duration (minutes)",
      exact: true,
    })
    .fill("30");
  await page
    .getByRole("textbox", { name: "Allowed durations (minutes)", exact: true })
    .fill("15, 30, 60");
  await page
    .getByRole("button", { name: "Review changes", exact: true })
    .click();
  const confirm = page.getByRole("button", {
    name: "Confirm event type changes",
    exact: true,
  });
  await expect(confirm).toBeEnabled();
  const sid = await page.evaluate(() =>
    localStorage.getItem("calpilot-session"),
  );
  const catalog = async () =>
    (await page.request.get(`/api/v1/event-types?session_id=${sid}`)).json();
  const original = (await catalog()).find((e: { id: number }) => e.id === 2);
  expect(original.title).toBe("Brief introduction");
  const table = page.getByRole("table", { name: "Event type changes" });
  await expect(
    table.getByRole("columnheader", { name: "Before" }),
  ).toBeVisible();
  await expect(table.getByText("Flexible consultation")).toBeVisible();
  await expect(table.getByText("15, 30, 60 minutes")).toBeVisible();
  await page.reload();
  await expect(confirm).toBeEnabled();
  await expect(page.locator("details.confirmation-card[open]")).toHaveCount(1);
  await page
    .getByRole("textbox", { name: "Message CalPilot" })
    .fill('"Confirm"');
  await page.getByRole("button", { name: "Send message" }).click();
  await expect(
    page
      .locator(".message.assistant")
      .last()
      .getByRole("button", { name: "Confirm event type changes" }),
  ).toBeEnabled();
  expect((await catalog()).find((e: { id: number }) => e.id === 2)).toEqual(
    original,
  );
  await page.screenshot({
    path: "test-results/event-type-comparison.png",
    fullPage: true,
  });
  await confirm.click();
  await expect(
    page.getByText("Event type changes saved and verified.", { exact: false }),
  ).toBeVisible();
  await expect(confirm).toHaveCount(0);
  const saved = (await catalog()).find((e: { id: number }) => e.id === 2);
  expect(saved).toEqual({
    id: 2,
    title: "Flexible consultation",
    description: "Synthetic reviewed event settings",
    duration: 30,
    durations: [15, 30, 60],
  });
  await page.getByRole("button", { name: /^view \d+ event types?$/ }).click();
  await page
    .getByRole("combobox", { name: "Event type", exact: true })
    .selectOption("2");
  await page
    .getByRole("textbox", { name: "Description", exact: true })
    .fill("Rejected synthetic change");
  await page
    .getByRole("button", { name: "Review changes", exact: true })
    .click();
  await expect(confirm).toBeEnabled();
  await page.getByRole("button", { name: "Reject", exact: true }).click();
  await expect(confirm).toHaveCount(0);
  expect((await catalog()).find((e: { id: number }) => e.id === 2)).toEqual(
    saved,
  );
});
