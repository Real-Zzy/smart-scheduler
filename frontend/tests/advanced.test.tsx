import { render, screen } from "@testing-library/react";
import { it, expect } from "vitest";
import { PlanCard, DailySummaryCard } from "../src/features/chat/AdvancedCards";
import type { TaskPlan, DailySummary } from "../src/types/api";
it("shows separate approval and blocked outcomes without granting action controls", () => {
  const plan = {
    plan_id: "p",
    session_id: "s",
    mode: "mock",
    originating_request_id: "r",
    status: "unknown",
    active_task_id: "a",
    aggregate_result: "One unknown, one blocked.",
    ordered_tasks: [
      {
        task_id: "a",
        description: "Cancel verified meeting",
        intent: "cancel",
        status: "unknown",
        requires_confirmation: true,
        dependencies: [],
        error: "Read-only reconciliation required.",
        result: null,
      },
      {
        task_id: "b",
        description: "Book at freed time",
        intent: "book",
        status: "blocked",
        requires_confirmation: true,
        dependencies: ["a"],
        error: null,
        result: null,
      },
    ],
  } satisfies TaskPlan;
  render(<PlanCard plan={plan} />);
  expect(
    screen.getByText("blocked · independent approval required"),
  ).toBeVisible();
  expect(screen.getByText("Depends on task 1")).toBeVisible();
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
});
it("renders actual durations and a persistent partial-data limitation", () => {
  const summary = {
    day: "2030-01-08",
    timezone: "UTC",
    complete: false,
    limitation: "page_limit",
    meeting_count: 2,
    upcoming_count: 2,
    completed_count: 0,
    pending_count: 1,
    scheduled_minutes: 120,
    occupied_minutes: 90,
    working_occupied_minutes: 90,
    working_start: "2030-01-08T09:00:00Z",
    working_end: "2030-01-08T17:00:00Z",
    unallocated: [],
    longest_unallocated_minutes: 300,
    overlaps: [{ start: "2030-01-08T10:00:00Z", end: "2030-01-08T10:30:00Z" }],
    earliest_start: null,
    latest_end: null,
    upcoming: [],
    notice:
      "Partial booking data; unallocated time is not verified availability.",
  } satisfies DailySummary;
  render(<DailySummaryCard summary={summary} />);
  expect(screen.getByText("120 min")).toBeVisible();
  expect(screen.getByText("90 min")).toBeVisible();
  expect(screen.getByText("Partial result")).toBeVisible();
  expect(screen.getByText(/not verified availability/)).toBeVisible();
  expect(screen.getByRole("meter")).toHaveAttribute("aria-valuenow", "19");
});
