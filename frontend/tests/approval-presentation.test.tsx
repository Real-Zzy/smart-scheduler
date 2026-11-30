import { render, screen, within } from "@testing-library/react";
import { expect, it } from "vitest";
import { ApprovalDetails } from "../src/features/chat/ApprovalDetails";
import { timeZoneLabel } from "../src/lib/time";
const parameters = {
  start: "2030-01-08T18:00:00Z",
  duration: 30,
  attendee: {
    name: "Synthetic Attendee",
    email: "synthetic@example.com",
    timezone: "America/New_York",
  },
  fields: {},
  guests: [],
};
it("renders separate meeting fields and a single readable time zone", () => {
  render(
    <ApprovalDetails
      preview={{
        operation: "book",
        timezone: "America/New_York",
        expires_at: "2099-01-01",
        parameters,
      }}
      zone="UTC"
    />,
  );
  expect(screen.getAllByText("Time zone")).toHaveLength(1);
  expect(screen.getByText("America/New York")).toBeVisible();
  expect(screen.queryByText("Expires At")).not.toBeInTheDocument();
  expect(screen.getByText("30 minutes")).toBeVisible();
  expect(screen.getByText("Synthetic Attendee")).toBeVisible();
  expect(screen.getByText("synthetic@example.com")).toBeVisible();
  expect(screen.getByText("End time")).toBeVisible();
  expect(screen.queryByText("Fields")).not.toBeInTheDocument();
});
it("nests the original meeting and separates its replacement schedule", () => {
  render(
    <ApprovalDetails
      preview={{
        operation: "reschedule",
        timezone: "America/New_York",
        original: {
          ...parameters,
          title: "Original synthetic meeting",
          status: "accepted",
          attendees: [parameters.attendee],
        },
        parameters: { ...parameters, start: "2030-01-08T19:00:00Z" },
      }}
      zone="UTC"
    />,
  );
  expect(
    within(screen.getByRole("region", { name: "Original meeting" })).getByText(
      "Original synthetic meeting",
    ),
  ).toBeVisible();
  expect(
    within(screen.getByRole("region", { name: "New schedule" })).getByText(
      "30 minutes",
    ),
  ).toBeVisible();
});
it("retains a differing attendee time zone without changing the IANA identifier", () => {
  const zone = "America/Los_Angeles";
  render(
    <ApprovalDetails
      preview={{
        parameters: {
          ...parameters,
          attendee: { ...parameters.attendee, timezone: zone },
        },
        timezone: "America/New_York",
      }}
      zone="UTC"
    />,
  );
  expect(screen.getByText("Attendee time zone")).toBeVisible();
  expect(screen.getByText(timeZoneLabel(zone))).toHaveTextContent(
    "America/Los Angeles",
  );
  expect(zone).toBe("America/Los_Angeles");
});

it.each(["fields", "top-level"])(
  "shows the canonical start once when %s contains the same local start time",
  (source) => {
    const data = {
      ...parameters,
      ...(source === "fields"
        ? { fields: { start_time: "13:00", topic: "Synthetic topic" } }
        : { start_time: "13:00" }),
    };
    const before = JSON.stringify(data);
    render(
      <ApprovalDetails
        preview={{
          operation: "book",
          timezone: "America/New_York",
          parameters: data,
        }}
        zone="UTC"
      />,
    );
    expect(screen.getAllByText("Start time")).toHaveLength(1);
    expect(
      screen.queryByText("13:00", { exact: true }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByText("Additional field: Start time"),
    ).not.toBeInTheDocument();
    expect(screen.getByText(/Jan 8, 1:00 PM EST/)).toBeVisible();
    if (source === "fields")
      expect(screen.getByText("Synthetic topic")).toBeVisible();
    expect(JSON.stringify(data)).toBe(before);
  },
);
it("keeps a different additional start time visible for approval review", () => {
  render(
    <ApprovalDetails
      preview={{
        operation: "book",
        timezone: "America/New_York",
        parameters: { ...parameters, fields: { start_time: "14:00" } },
      }}
      zone="UTC"
    />,
  );
  expect(screen.getAllByText("Start time")).toHaveLength(1);
  expect(screen.getByText("Additional field: Start time")).toBeVisible();
  expect(screen.getByText("14:00", { exact: true })).toBeVisible();
});
it("deduplicates equivalent instants separately in original and rescheduled previews", () => {
  render(
    <ApprovalDetails
      preview={{
        operation: "reschedule",
        timezone: "America/New_York",
        original: {
          ...parameters,
          fields: { start_time: "2030-01-08T13:00:00-05:00" },
        },
        parameters: {
          ...parameters,
          start: "2030-01-08T19:00:00Z",
          fields: { start_time: "14:00" },
        },
      }}
      zone="UTC"
    />,
  );
  expect(
    within(
      screen.getByRole("region", { name: "Original meeting" }),
    ).getAllByText("Start time"),
  ).toHaveLength(1);
  expect(
    within(screen.getByRole("region", { name: "New schedule" })).getAllByText(
      "Start time",
    ),
  ).toHaveLength(1);
  expect(
    screen.queryByText("Additional field: Start time"),
  ).not.toBeInTheDocument();
});
