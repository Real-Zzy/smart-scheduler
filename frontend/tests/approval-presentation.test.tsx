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
