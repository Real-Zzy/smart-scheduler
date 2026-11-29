import { test, expect } from "@playwright/test";

test("new event types need separate confirmation and update the full catalog count", async ({
  page,
}) => {
  test.setTimeout(120000);
  await page.goto("/");
  await expect(page.getByText("MOCK MODE", { exact: true })).toBeVisible();
  const view = page.getByRole("button", {
    name: "view 3 event types",
    exact: true,
  });
  await expect(view).toBeEnabled();
  const width = (await view.boundingBox())!.width;
  const summaryWidth = (await page
    .getByRole("button", { name: "Generate Daily Summary" })
    .boundingBox())!.width;
  expect(width).toBeGreaterThan(0);
  expect(Math.abs(width - summaryWidth)).toBeLessThan(1);
  await view.click();
  await page
    .getByRole("button", { name: "New event type", exact: true })
    .click();
  await expect(
    page.getByLabel("Description", { exact: true }),
  ).not.toBeVisible();
  await expect(
    page.getByRole("checkbox", { name: "Allow multiple durations" }),
  ).toHaveCount(0);
  await page
    .getByRole("textbox", { name: "Title", exact: true })
    .fill("Synthetic consultation");
  await expect(page.getByRole("textbox", { name: /Booking URL/ })).toHaveValue(
    "synthetic-consultation",
  );
  await page
    .getByRole("textbox", { name: /Booking URL/ })
    .fill("synthetic-consultation");
  await page.getByText("Advanced settings", { exact: true }).click();
  await page
    .getByRole("checkbox", { name: "Allow multiple durations" })
    .check();
  await page
    .getByRole("textbox", { name: "Description", exact: true })
    .fill("Synthetic creation only");
  await page.getByRole("spinbutton", { name: "Duration (minutes)" }).fill("60");
  await page
    .getByRole("textbox", { name: "Allowed durations (minutes)" })
    .fill("30, 60");
  await page
    .getByRole("button", { name: "Review new event type", exact: true })
    .click();
  const confirm = page.getByRole("button", {
    name: "Confirm creation",
    exact: true,
  });
  await expect(confirm).toBeEnabled();
  const preview = page.getByRole("region", { name: "New event type preview" });
  await expect(
    preview.getByText("synthetic-consultation", { exact: true }),
  ).toBeVisible();
  await expect(preview.getByText("60 minutes", { exact: true })).toBeVisible();
  await expect(
    preview.getByText("30, 60 minutes", { exact: true }),
  ).toBeVisible();
  const total = async () =>
    (await (await page.request.get("/api/v1/event-types/summary")).json())
      .total;
  expect(await total()).toBe(3);
  await page.reload();
  await expect(confirm).toBeEnabled();
  await page
    .getByRole("textbox", { name: "Message CalPilot" })
    .fill("yes, book that time");
  await page.getByRole("button", { name: "Send message" }).click();
  await expect(
    page
      .locator(".message.assistant")
      .last()
      .getByRole("button", { name: "Confirm creation" }),
  ).toBeEnabled();
  expect(await total()).toBe(3);
  await page.screenshot({
    path: "test-results/event-type-creation.png",
    fullPage: true,
  });
  await confirm.click();
  await expect(
    page.getByText("Event type created and verified.", { exact: false }),
  ).toBeVisible();
  await expect(confirm).toHaveCount(0);
  await expect(
    page.getByRole("button", { name: "view 4 event types", exact: true }),
  ).toBeEnabled();
  expect(await total()).toBe(4);
  await expect(page.locator(".booking-card")).toHaveCount(0);
  const sid = await page.evaluate(() =>
    localStorage.getItem("calpilot-session"),
  );
  const editable = await (
    await page.request.get(`/api/v1/event-types?session_id=${sid}`)
  ).json();
  expect(
    editable.find(
      (e: { title: string }) => e.title === "Synthetic consultation",
    ).durations,
  ).toEqual([30, 60]);
  await page
    .getByRole("button", { name: "view 4 event types", exact: true })
    .click();
  await page
    .getByRole("button", { name: "New event type", exact: true })
    .click();
  await page
    .getByRole("textbox", { name: "Title", exact: true })
    .fill("Rejected creation");
  await page
    .getByRole("spinbutton", { name: "Duration (minutes)", exact: true })
    .fill("45");
  await page
    .getByRole("button", { name: "Review new event type", exact: true })
    .click();
  await expect(confirm).toBeEnabled();
  const basicPreview = page
    .getByRole("region", { name: "New event type preview" })
    .last();
  await expect(
    basicPreview.getByText("45 minutes", { exact: true }),
  ).toHaveCount(2);
  await expect(basicPreview.getByText("None", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Reject", exact: true }).click();
  await expect(confirm).toHaveCount(0);
  expect(await total()).toBe(4);
});
