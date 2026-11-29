import { prove } from "./fixtures";
import { test, expect, type Page } from "@playwright/test";
async function start(page: Page) {
  await page.goto("/");
  await expect(page.getByText("MOCK MODE", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Start a conversation" }).click();
  await expect(
    page.getByRole("textbox", { name: "Message CalPilot" }),
  ).toBeEnabled();
}
async function send(page: Page, text: string) {
  const input = page.getByRole("textbox", { name: "Message CalPilot" });
  await expect(input).toBeEnabled();
  await input.fill(text);
  await page.getByRole("button", { name: "Send message" }).click();
  await expect(input).toHaveValue("");
  await expect(input).toBeEnabled();
}
async function confirm(page: Page, label: string) {
  await page.getByRole("button", { name: label, exact: true }).click();
  await expect(
    page.getByRole("textbox", { name: "Message CalPilot" }),
  ).toBeEnabled();
  await expect(
    page.getByRole("button", { name: label, exact: true }),
  ).toHaveCount(0);
}
const seed =
  "Book a 30 minute meeting next Monday at 1 PM with Alex, alex@example.com in UTC";
const dependent =
  "Cancel my meeting with Alex and book a 30 minute meeting with Sarah, sarah@example.com at the freed-up time";
test("dependent cancellation and replacement booking require independent approvals", async ({
  page,
}) => {
  await start(page);
  await send(page, seed);
  await confirm(page, "Confirm booking");
  await send(page, dependent);
  await expect(page.getByLabel("Task plan").last()).toContainText(
    "waiting approval",
  );
  await expect(
    page.getByRole("button", { name: "Confirm booking", exact: true }),
  ).toHaveCount(0);
  await confirm(page, "Confirm cancellation");
  await expect(
    page.getByRole("button", { name: "Confirm booking", exact: true }),
  ).toBeVisible();
  await expect(page.getByLabel("Task plan").last()).toContainText("succeeded");
  await page.reload();
  await expect(
    page.getByRole("button", { name: "Confirm booking", exact: true }),
  ).toBeVisible();
  await confirm(page, "Confirm booking");
  await expect(page.getByLabel("Task plan").last()).toContainText("completed");
  await expect(page.getByLabel("Task plan").last()).toContainText(
    "2 succeeded",
  );
  await prove(page, "dependent");
  await page.screenshot({
    path: "test-results/advanced-plan.png",
    fullPage: true,
  });
});
test("rejected prerequisite preserves a completed read and restores blocked plan after reload", async ({
  page,
}) => {
  await start(page);
  await send(page, seed);
  await confirm(page, "Confirm booking");
  await send(page, "List my meetings next week and " + dependent);
  await page.getByRole("button", { name: "Reject", exact: true }).click();
  await expect(
    page.getByRole("textbox", { name: "Message CalPilot" }),
  ).toBeEnabled();
  await expect(page.getByLabel("Task plan").last()).toContainText(
    "partial failure",
  );
  await expect(page.getByLabel("Task plan").last()).toContainText(
    "1 succeeded",
  );
  await expect(page.getByLabel("Task plan").last()).toContainText("blocked");
  await page.reload();
  await expect(page.getByLabel("Task plan").last()).toContainText(
    "partial failure",
  );
  await expect(
    page.getByRole("button", { name: "Confirm booking", exact: true }),
  ).toHaveCount(0);
  await prove(page, "partial");
});
test("daily facts and actual recommended slots remain separate from booking approval", async ({
  page,
}) => {
  await start(page);
  await send(page, seed);
  await confirm(page, "Confirm booking");
  await send(page, "Summarize my schedule next Monday in UTC");
  const summary = page.getByLabel("Daily schedule summary").last();
  await expect(summary).toContainText("30 min");
  await expect(summary).toContainText("1 upcoming");
  await expect(summary).toContainText(
    "not verified external calendar availability",
  );
  await page.screenshot({
    path: "test-results/daily-summary.png",
    fullPage: true,
  });
  await send(
    page,
    "Book a 30 minute meeting next Monday with Sarah, sarah@example.com preferably morning in UTC",
  );
  await expect(
    page.getByText("Recommended", { exact: true }).last(),
  ).toBeVisible();
  await expect(page.getByLabel("Available slots").last()).toContainText(
    "flexible morning preference",
  );
  await page.screenshot({
    path: "test-results/recommendations.png",
    fullPage: true,
  });
  await page
    .getByLabel("Available slots")
    .last()
    .getByRole("button")
    .first()
    .click();
  await expect(
    page.getByRole("button", { name: "Confirm booking", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("textbox", { name: "Message CalPilot" }),
  ).toBeEnabled();
  await prove(page, "recommendations");
});
