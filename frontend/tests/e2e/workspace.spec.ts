import { test, expect, type Page } from "@playwright/test";
import { prove } from "./fixtures";
import { calendarDate, shiftDay } from "../../src/lib/time";
import type { Booking, Message, Session } from "../../src/types/api";
async function start(page: Page) {
  await page.goto("/");
  await expect(page.getByText("MOCK MODE", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Start a conversation" }).click();
  await expect(
    page.getByRole("textbox", { name: "Message CalPilot" }),
  ).toBeEnabled();
}
async function say(page: Page, text: string) {
  const box = page.getByRole("textbox", { name: "Message CalPilot" });
  await expect(
    page.getByRole("button", { name: "Send message" }),
  ).toBeDisabled();
  await box.fill(text);
  await page.getByRole("button", { name: "Send message" }).click();
  await expect(box).toHaveValue("");
  await expect(
    page.getByRole("status").filter({ hasText: "Working on your request" }),
  ).toHaveCount(0);
}
async function approve(page: Page, label: string) {
  const button = page.getByRole("button", { name: label, exact: true });
  if (label === "Confirm booking") await button.dblclick();
  else await button.click();
  await expect(button).toHaveCount(0, { timeout: 30000 });
  await expect(page.getByText(/Operation verified/).last()).toBeVisible();
}
async function currentSession(page: Page): Promise<Session> {
  const sid = await page.evaluate(() =>
    localStorage.getItem("calpilot-session"),
  );
  expect(sid).toBeTruthy();
  const response = await page.request.get(`/api/v1/sessions/${sid}`);
  expect(response.ok()).toBeTruthy();
  return response.json();
}
async function lastAssistantMessage(page: Page): Promise<Message | undefined> {
  const sid = await page.evaluate(() =>
    localStorage.getItem("calpilot-session"),
  );
  expect(sid).toBeTruthy();
  const response = await page.request.get(`/api/v1/sessions/${sid}/messages`);
  expect(response.ok()).toBeTruthy();
  const messages: Message[] = await response.json();
  return messages.filter((message) => message.role === "assistant").at(-1);
}
async function verifiedCreatedBooking(page: Page): Promise<Booking> {
  const message = await lastAssistantMessage(page);
  expect(message?.response?.action_state).toBe("SUCCEEDED");
  expect(message?.response?.bookings).toHaveLength(1);
  const booking = message!.response!.bookings[0].booking;
  expect(booking.status).toBe("accepted");
  expect(booking.uid).toBeTruthy();
  return booking;
}
async function listAndVerifyBooking(page: Page, booking: Booking) {
  const previous = await lastAssistantMessage(page);
  const before = await page.locator(".message.assistant").count();
  const day = new Date(booking.start).toISOString().slice(0, 10);
  await say(page, `List my meetings on ${day} in UTC`);
  await expect
    .poll(async () => {
      const latest = await lastAssistantMessage(page);
      if (!latest || latest.id === previous?.id) return null;
      return latest.response?.bookings.map(({ booking: b }) => ({
        uid: b.uid,
        start: b.start,
        end: b.end,
        status: b.status,
      }));
    })
    .toEqual([
      {
        uid: booking.uid,
        start: booking.start,
        end: booking.end,
        status: booking.status,
      },
    ]);
  await expect(page.locator(".message.assistant")).toHaveCount(before + 1);
  const cards = page
    .locator(".message.assistant")
    .last()
    .locator(".booking-card");
  await expect(cards).toHaveCount(1);
  await expect(cards.getByText(booking.title, { exact: true })).toBeVisible();
}
test("complete scheduling lifecycle through React, Nginx and shared Agent", async ({
  page,
}) => {
  test.setTimeout(120000);
  await page.goto("/");
  await expect(page.getByText("MOCK MODE", { exact: true })).toBeVisible();
  await expect(
    page.getByRole("textbox", { name: "Message CalPilot" }),
  ).toBeEnabled();
  await say(page, "Book a 30 minute meeting next Monday afternoon in UTC");
  await expect(
    page.getByText(/Please provide attendee name, attendee email/),
  ).toBeVisible();
  await say(page, "name is Synthetic Founder, founder@example.com");
  await expect(
    page
      .getByRole("group", { name: "Available slots" })
      .or(page.getByLabel("Available slots")),
  ).toBeVisible();
  await expect(
    page.getByText(/type another start time and time zone/),
  ).toBeVisible();
  await page.screenshot({ path: "test-results/slots.png", fullPage: true });
  await page.getByLabel("Available slots").getByRole("button").first().click();
  await expect(
    page.getByRole("button", { name: "Confirm booking", exact: true }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Confirm booking", exact: true })
    .scrollIntoViewIfNeeded();
  await page.screenshot({
    path: "test-results/confirmation.png",
    fullPage: true,
  });
  await expect(page.locator("details.confirmation-card[open]")).toHaveCount(1);
  await prove(page, "pending");
  await approve(page, "Confirm booking");
  const created = await verifiedCreatedBooking(page);
  await say(
    page,
    "please check if the meeting I just booked exists in the calendar",
  );
  await expect(
    page.getByText(/referenced Cal.com booking exists/),
  ).toBeVisible();
  const session = await currentSession(page);
  const day = calendarDate(session.timezone, new Date(created.start));
  await page.getByLabel("Agenda date").fill(day);
  await expect(
    page.locator(".agenda-panel").getByText("Synthetic test meeting"),
  ).toBeVisible();
  await page.getByLabel("Agenda date").fill(shiftDay(day, 2));
  await expect(
    page.locator(".agenda-panel").getByText("No bookings on this date"),
  ).toBeVisible();
  await page.getByLabel("Agenda date").fill(day);
  await expect(
    page.locator(".agenda-panel").getByText("Synthetic test meeting"),
  ).toBeVisible();
  await listAndVerifyBooking(page, created);
  await page.screenshot({
    path: "test-results/booking-list.png",
    fullPage: true,
  });
  await say(page, "Move it one hour later");
  await expect(
    page.getByRole("button", { name: "Confirm reschedule" }),
  ).toBeVisible();
  await expect(
    page.getByRole("region", { name: "Original meeting" }).last(),
  ).toBeVisible();
  await expect(
    page.getByRole("region", { name: "New schedule" }).last(),
  ).toBeVisible();
  await approve(page, "Confirm reschedule");
  await expect(page.getByText(/Previous time:/).last()).toBeVisible();
  await expect(page.getByText(/New time:/).last()).toBeVisible();
  await say(page, "Actually, cancel it");
  await expect(
    page.getByRole("button", { name: "Confirm cancellation" }),
  ).toBeVisible();
  await expect(page.locator("details.confirmation-card[open]")).toHaveCount(1);
  await say(page, '"confirm cancel"');
  await expect(page.locator("details.confirmation-card[open]")).toHaveCount(1);
  await expect(
    page.getByRole("region", { name: "Meeting to cancel" }).last(),
  ).toBeVisible();
  await expect(
    page
      .locator(".message.assistant")
      .last()
      .getByRole("button", { name: "Confirm cancellation" }),
  ).toBeVisible();
  await approve(page, "Confirm cancellation");
  await expect(page.getByText("Operation verified · cancelled")).toBeVisible();
  await prove(page, "lifecycle");
  await page.screenshot({
    path: "test-results/successful-result.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "Toggle developer panel" }).click();
  await expect(page.getByLabel("Developer events")).toBeVisible();
  await page.screenshot({
    path: "test-results/developer-result.png",
    fullPage: true,
  });
});
test("reload restores exact pending preview without dispatch and stale preview cannot execute", async ({
  page,
}) => {
  await start(page);
  await say(
    page,
    "Book a 30 minute meeting next Monday at 1 PM with Synthetic Founder, founder@example.com in UTC",
  );
  await expect(
    page.getByRole("button", { name: "Confirm booking" }),
  ).toBeVisible();
  await page.reload();
  await expect(
    page.getByRole("button", { name: "Confirm booking" }),
  ).toBeVisible();
  await say(page, "Actually, make it 4 PM instead");
  await expect(
    page.getByRole("button", { name: "Confirm booking" }),
  ).toHaveCount(1);
  await page
    .getByText("Previous approval preview", { exact: true })
    .first()
    .click();
  await expect(page.getByText(/Historical preview/).first()).toBeVisible();
  await approve(page, "Confirm booking");
  const created = await verifiedCreatedBooking(page);
  await page
    .getByRole("button", { name: "New conversation", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "New conversation", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("textbox", { name: "Message CalPilot" }),
  ).toBeEnabled();
  await listAndVerifyBooking(page, created);
});
test("empty workspace and mobile layout remain usable", async ({ page }) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Make room for what matters." }),
  ).toBeVisible();
  await page.screenshot({
    path: "test-results/empty-workspace.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 900, height: 900 });
  await expect
    .poll(() =>
      page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    )
    .toBe(true);
  await page.screenshot({ path: "test-results/tablet.png", fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("button", { name: "Start a conversation" }).click();
  await expect(
    page.getByRole("textbox", { name: "Message CalPilot" }),
  ).toBeEnabled();
  await expect
    .poll(() =>
      page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    )
    .toBe(true);
  await page.getByRole("button", { name: "Toggle conversations" }).click();
  await page
    .getByRole("button", { name: "Close conversations", exact: true })
    .click();
  await page.getByRole("button", { name: "Toggle agenda" }).click();
  await page.getByRole("button", { name: "Close agenda", exact: true }).click();
  await expect(
    page.getByRole("textbox", { name: "Message CalPilot" }),
  ).toBeEnabled();
  await page.screenshot({ path: "test-results/mobile.png", fullPage: true });
});

test("genuine execution frames arrive before completion through Nginx and security rejects invalid requests", async ({
  page,
}) => {
  await start(page);
  const result = await page.evaluate(async () => {
    const config = await fetch("/api/v1/config").then((r) => r.json());
    const sid = localStorage.getItem("calpilot-session");
    const response = await fetch("/api/v1/chat/stream", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": config.csrf,
      },
      body: JSON.stringify({
        session_id: sid,
        request_id: crypto.randomUUID(),
        text: "List my meetings next week",
      }),
    });
    const reader = response.body!.getReader(),
      decoder = new TextDecoder();
    const chunks: string[] = [];
    while (true) {
      const part = await reader.read();
      if (part.done) break;
      chunks.push(decoder.decode(part.value, { stream: true }));
    }
    const rejected = await fetch("/api/v1/sessions", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": "invalid",
      },
      body: "{}",
    });
    return { chunks, rejected: rejected.status };
  });
  expect(result.chunks.length).toBeGreaterThan(1);
  expect(result.chunks[0]).not.toContain('"type": "done"');
  expect(result.chunks.join("")).toContain("tool_start");
  expect(result.chunks.join("")).toContain('"type": "done"');
  expect(result.rejected).toBe(403);
});

test("switching conversations detaches a delayed old stream without copying its response", async ({
  page,
}) => {
  await start(page);
  await page.evaluate(async () => {
    const c = await fetch("/api/v1/config").then((r) => r.json()),
      sid = localStorage.getItem("calpilot-session");
    const headers = {
      "Content-Type": "application/json",
      "X-CSRF-Token": c.csrf,
    };
    await fetch("/api/v1/sessions/" + sid, {
      method: "PATCH",
      headers,
      body: JSON.stringify({ title: "Stream source" }),
    });
    const other = await fetch("/api/v1/sessions", {
      method: "POST",
      headers,
      body: JSON.stringify({ timezone: "UTC" }),
    }).then((r) => r.json());
    await fetch("/api/v1/sessions/" + other.id, {
      method: "PATCH",
      headers,
      body: JSON.stringify({ title: "Other conversation" }),
    });
  });
  await page.reload();
  await expect(
    page.getByRole("button", { name: "Other conversation", exact: true }),
  ).toBeVisible();
  let release!: () => void, intercept!: () => void;
  const gate = new Promise<void>((resolve) => {
      release = resolve;
    }),
    received = new Promise<void>((resolve) => {
      intercept = resolve;
    });
  await page.route("**/api/v1/chat/stream", async (route) => {
    const response = await route.fetch();
    intercept();
    await gate;
    try {
      await route.fulfill({ response });
    } catch {
      /* The old transport is intentionally aborted on session switch. */
    }
  });
  await page
    .getByRole("textbox", { name: "Message CalPilot" })
    .fill("List my meetings next week");
  await page.getByRole("button", { name: "Send message" }).click();
  await received;
  await page
    .getByRole("button", { name: "Other conversation", exact: true })
    .click();
  release();
  await expect(
    page.getByRole("heading", { name: "Other conversation", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("textbox", { name: "Message CalPilot" }),
  ).toHaveValue("");
  await expect(
    page.getByText("Cal.com bookings are listed below."),
  ).toHaveCount(0);
  await page.unroute("**/api/v1/chat/stream");
});
