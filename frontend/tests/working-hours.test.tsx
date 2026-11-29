import { render, screen, within, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, expect, it, vi } from "vitest";
import { WorkingHours } from "../src/features/working-hours/WorkingHours";
import type { WorkingHours as Hours } from "../src/types/api";
import { api } from "../src/services/api";

vi.mock("../src/services/api", () => ({ api: vi.fn() }));
const hours: Hours = {
  name: "Working hours",
  timezone: "America/New_York",
  days: [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
  ].map((day, i) => ({
    day,
    periods: i < 5 ? [{ start: "09:00", end: "17:00" }] : [],
  })),
  overrides: [],
};
beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(api).mockResolvedValue(hours);
});
function panel() {
  const close = vi.fn();
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <WorkingHours mode="mock" onClose={close} />
    </QueryClientProvider>,
  );
  return close;
}
it("shows all seven weekdays with actual hours, closed weekends and readable schedule timezone", async () => {
  const close = panel();
  const table = await screen.findByRole("table", {
    name: "Weekly working hours",
  });
  expect(within(table).getAllByRole("row")).toHaveLength(8);
  for (const day of ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]) {
    expect(
      screen.getByRole("row", { name: `${day} 9:00 AM – 5:00 PM` }),
    ).toBeVisible();
  }
  expect(
    screen.getByRole("row", { name: "Saturday Unavailable" }),
  ).toBeVisible();
  expect(screen.getByRole("row", { name: "Sunday Unavailable" })).toBeVisible();
  expect(screen.getByText("Time zone: America/New York")).toBeVisible();
  expect(
    screen.getByText(/These hours do not guarantee an available slot/),
  ).toBeVisible();
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  expect(vi.mocked(api).mock.calls).toEqual([["/working-hours"]]);
  await userEvent.click(
    screen.getByRole("button", { name: "Close working hours" }),
  );
  expect(close).toHaveBeenCalledOnce();
});
it("shows multiple daily periods and date-specific open and closed overrides", async () => {
  vi.mocked(api).mockResolvedValue({
    ...hours,
    days: [
      {
        day: "Monday",
        periods: [
          { start: "08:30", end: "12:00" },
          { start: "13:30", end: "18:00" },
        ],
      },
    ],
    overrides: [
      { date: "2030-01-01", periods: [] },
      { date: "2030-01-02", periods: [{ start: "10:00", end: "14:00" }] },
    ],
  });
  panel();
  expect(
    await screen.findByRole("row", {
      name: "Monday 8:30 AM – 12:00 PM, 1:30 PM – 6:00 PM",
    }),
  ).toBeVisible();
  expect(
    screen.getByRole("row", { name: "2030-01-01 Unavailable" }),
  ).toBeVisible();
  expect(
    screen.getByRole("row", { name: "2030-01-02 10:00 AM – 2:00 PM" }),
  ).toBeVisible();
});
it("shows a missing schedule without inventing nine-to-five hours", async () => {
  vi.mocked(api).mockResolvedValue(null);
  panel();
  expect(
    await screen.findByText(/No default working hours schedule/),
  ).toBeVisible();
  expect(screen.queryByRole("table")).not.toBeInTheDocument();
});
it("retries failed reads and suppresses old hours when a refresh fails", async () => {
  vi.mocked(api).mockRejectedValueOnce(new Error("unavailable"));
  panel();
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "could not be loaded",
  );
  expect(screen.queryByRole("table")).not.toBeInTheDocument();
  await userEvent.click(
    screen.getByRole("button", { name: "Refresh working hours" }),
  );
  await screen.findByRole("table");
  vi.mocked(api).mockRejectedValueOnce(new Error("unavailable"));
  await userEvent.click(
    screen.getByRole("button", { name: "Refresh working hours" }),
  );
  await screen.findByRole("alert");
  expect(screen.queryByRole("table")).not.toBeInTheDocument();
  await waitFor(() => expect(vi.mocked(api)).toHaveBeenCalledTimes(3));
});
it("shows loading while the provider read is pending", async () => {
  vi.mocked(api).mockImplementation(() => new Promise(() => {}));
  panel();
  expect(await screen.findByRole("status")).toHaveTextContent(
    "Loading working hours",
  );
  expect(screen.queryByRole("table")).not.toBeInTheDocument();
  expect(
    screen.getByRole("button", { name: "Refresh working hours" }),
  ).toBeDisabled();
});
