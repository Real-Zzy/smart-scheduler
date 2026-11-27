import { render, screen } from "@testing-library/react";
import { it, expect } from "vitest";
import { DeveloperPanel } from "../src/features/developer/DeveloperPanel";
import type { StreamEvent } from "../src/types/api";
it("shows observed usage and workflow duration without rendering raw event bodies", () => {
  const event = {
    event_id: "e",
    session_id: "s",
    request_id: "r",
    type: "workflow_metrics",
    timestamp: "2030-01-07T08:00:00Z",
    data: {
      duration_ms: 123,
      input_tokens: 100,
      output_tokens: 20,
      status: "completed",
      response: { text: "Private raw body" },
    },
  } as StreamEvent;
  render(<DeveloperPanel events={[event]} />);
  expect(screen.getByText("100 input tokens")).toBeVisible();
  expect(screen.getByText("20 output tokens")).toBeVisible();
  expect(screen.getByText("123.0 ms")).toBeVisible();
  expect(screen.queryByText("Private raw body")).not.toBeInTheDocument();
});
it("does not invent token counts when the Mock provider has no usage", () => {
  render(<DeveloperPanel events={[]} />);
  expect(screen.queryByText(/input tokens/)).not.toBeInTheDocument();
});
