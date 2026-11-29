import {
  render,
  screen,
  fireEvent,
  waitFor,
  within,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, expect, it, vi } from "vitest";
import { EventTypeEditor } from "../src/features/event-types/EventTypeEditor";
import { ApprovalDetails } from "../src/features/chat/ApprovalDetails";
import { api } from "../src/services/api";
vi.mock("../src/services/api", () => ({ api: vi.fn() }));
const settings = {
  id: 1,
  title: "Synthetic meeting",
  description: "Original description",
  duration: 30,
  durations: [15, 30],
};
beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(api).mockResolvedValue([settings]);
});
function editor() {
  const review = vi.fn().mockResolvedValue(true),
    close = vi.fn();
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <EventTypeEditor
        sessionId="synthetic-session"
        mode="mock"
        busy={false}
        onClose={close}
        onReview={review}
      />
    </QueryClientProvider>,
  );
  return { review, close };
}
it("loads only the scoped catalog and prepares a review without saving", async () => {
  const { review, close } = editor();
  await userEvent.selectOptions(
    await screen.findByLabelText("Event type"),
    "1",
  );
  expect(review).not.toHaveBeenCalled();
  await userEvent.clear(screen.getByLabelText("Name"));
  await userEvent.type(
    screen.getByLabelText("Name"),
    "Updated synthetic meeting",
  );
  fireEvent.change(screen.getByLabelText("Default duration (minutes)"), {
    target: { value: "60" },
  });
  fireEvent.change(screen.getByLabelText("Allowed durations (minutes)"), {
    target: { value: "15, 30, 60" },
  });
  await userEvent.click(screen.getByRole("button", { name: "Review changes" }));
  expect(review).toHaveBeenCalledExactlyOnceWith({
    event_type_id: 1,
    title: "Updated synthetic meeting",
    description: "Original description",
    duration: 60,
    durations: [15, 30, 60],
  });
  expect(close).toHaveBeenCalledOnce();
  expect(vi.mocked(api).mock.calls).toEqual([
    ["/event-types?session_id=synthetic-session"],
  ]);
});
it("rejects invalid options before requesting a preview", async () => {
  const { review } = editor();
  await userEvent.selectOptions(
    await screen.findByLabelText("Event type"),
    "1",
  );
  fireEvent.change(screen.getByLabelText("Allowed durations (minutes)"), {
    target: { value: "15, 60" },
  });
  await userEvent.click(screen.getByRole("button", { name: "Review changes" }));
  expect(screen.getByRole("alert")).toHaveTextContent(
    "include the default duration",
  );
  expect(review).not.toHaveBeenCalled();
});
it("retains the editor after a failed preview and allows a safe close", async () => {
  const { review, close } = editor();
  review.mockResolvedValue(false);
  await userEvent.selectOptions(
    await screen.findByLabelText("Event type"),
    "1",
  );
  await userEvent.click(screen.getByRole("button", { name: "Review changes" }));
  await waitFor(() =>
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Check conversation history",
    ),
  );
  expect(close).not.toHaveBeenCalled();
  await userEvent.click(
    screen.getByRole("button", { name: "Close event types" }),
  );
  expect(close).toHaveBeenCalledOnce();
});
it("shows an explicit before-and-after comparison for all four settings", () => {
  render(
    <ApprovalDetails
      zone="UTC"
      preview={{
        operation: "edit_event_type",
        before: settings,
        after: {
          ...settings,
          title: "Updated meeting",
          description: "",
          duration: 60,
          durations: [30, 60],
        },
      }}
    />,
  );
  const table = screen.getByRole("table", { name: "Event type changes" });
  expect(
    within(table).getByRole("columnheader", { name: "Before" }),
  ).toBeVisible();
  expect(
    within(table).getByRole("columnheader", { name: "After" }),
  ).toBeVisible();
  expect(within(table).getAllByRole("rowheader")).toHaveLength(4);
  expect(within(table).getByText("Original description")).toBeVisible();
  expect(within(table).getByText("None")).toBeVisible();
  expect(within(table).getByText("60 minutes")).toBeVisible();
  expect(within(table).getByText("30, 60 minutes")).toBeVisible();
});

it("creates a complete advanced draft with an editable suggested booking URL", async () => {
  const { review } = editor();
  await screen.findByLabelText("Event type");
  await userEvent.click(screen.getByRole("button", { name: "New event type" }));
  await userEvent.type(
    screen.getByRole("textbox", { name: "Title" }),
    "Synthetic Consultation",
  );
  expect(screen.getByRole("textbox", { name: /Booking URL/ })).toHaveValue(
    "synthetic-consultation",
  );
  await userEvent.clear(screen.getByRole("textbox", { name: /Booking URL/ }));
  await userEvent.type(
    screen.getByRole("textbox", { name: /Booking URL/ }),
    "chosen-link",
  );
  await userEvent.type(
    screen.getByRole("textbox", { name: "Title" }),
    " updated",
  );
  expect(screen.getByRole("textbox", { name: /Booking URL/ })).toHaveValue(
    "chosen-link",
  );
  fireEvent.change(screen.getByRole("spinbutton"), { target: { value: "60" } });
  await userEvent.click(screen.getByText("Advanced settings"));
  await userEvent.type(
    screen.getByLabelText("Description"),
    "Synthetic description",
  );
  await userEvent.click(
    screen.getByRole("checkbox", { name: "Allow multiple durations" }),
  );
  expect(screen.getByLabelText("Allowed durations (minutes)")).toHaveValue(
    "60",
  );
  fireEvent.change(screen.getByLabelText("Allowed durations (minutes)"), {
    target: { value: "30, 60" },
  });
  await userEvent.click(
    screen.getByRole("button", { name: "Review new event type" }),
  );
  expect(review).toHaveBeenCalledExactlyOnceWith({
    title: "Synthetic Consultation updated",
    description: "Synthetic description",
    slug: "chosen-link",
    duration: 60,
    durations: [30, 60],
  });
});

it("defaults to three basic fields and derives the sole allowed duration", async () => {
  const { review } = editor();
  await screen.findByLabelText("Event type");
  await userEvent.click(screen.getByRole("button", { name: "New event type" }));
  expect(screen.getByLabelText("Description")).not.toBeVisible();
  expect(
    screen.queryByLabelText("Allowed durations (minutes)"),
  ).not.toBeInTheDocument();
  await userEvent.type(screen.getByLabelText("Title"), "Quick chat");
  fireEvent.change(screen.getByLabelText("Duration (minutes)"), {
    target: { value: "45" },
  });
  expect(review).not.toHaveBeenCalled();
  await userEvent.click(
    screen.getByRole("button", { name: "Review new event type" }),
  );
  expect(review).toHaveBeenCalledExactlyOnceWith({
    title: "Quick chat",
    slug: "quick-chat",
    description: "",
    duration: 45,
    durations: [45],
  });
  expect(vi.mocked(api).mock.calls).toEqual([
    ["/event-types?session_id=synthetic-session"],
  ]);
});

it("validates multiple durations and ignores disabled advanced choices", async () => {
  const { review } = editor();
  await screen.findByLabelText("Event type");
  await userEvent.click(screen.getByRole("button", { name: "New event type" }));
  await userEvent.type(screen.getByLabelText("Title"), "Quick chat");
  await userEvent.click(screen.getByText("Advanced settings"));
  await userEvent.click(
    screen.getByRole("checkbox", { name: "Allow multiple durations" }),
  );
  fireEvent.change(screen.getByLabelText("Allowed durations (minutes)"), {
    target: { value: "15, 60" },
  });
  await userEvent.click(
    screen.getByRole("button", { name: "Review new event type" }),
  );
  expect(review).not.toHaveBeenCalled();
  expect(screen.getByRole("alert")).toHaveTextContent(
    "include the default duration",
  );
  await userEvent.click(
    screen.getByRole("checkbox", { name: "Allow multiple durations" }),
  );
  fireEvent.change(screen.getByLabelText("Duration (minutes)"), {
    target: { value: "60" },
  });
  await userEvent.click(
    screen.getByRole("button", { name: "Review new event type" }),
  );
  expect(review).toHaveBeenCalledExactlyOnceWith({
    title: "Quick chat",
    slug: "quick-chat",
    description: "",
    duration: 60,
    durations: [60],
  });
});

it("preserves advanced values when collapsed and resets a fresh creation form", async () => {
  const { review } = editor();
  await screen.findByLabelText("Event type");
  await userEvent.click(screen.getByRole("button", { name: "New event type" }));
  await userEvent.type(screen.getByLabelText("Title"), "Quick chat");
  await userEvent.click(screen.getByText("Advanced settings"));
  await userEvent.type(
    screen.getByLabelText("Description"),
    "Optional description",
  );
  await userEvent.click(
    screen.getByRole("checkbox", { name: "Allow multiple durations" }),
  );
  fireEvent.change(screen.getByLabelText("Allowed durations (minutes)"), {
    target: { value: "15, 30" },
  });
  await userEvent.click(screen.getByText("Advanced settings"));
  await userEvent.click(
    screen.getByRole("button", { name: "Review new event type" }),
  );
  expect(review).toHaveBeenCalledExactlyOnceWith({
    title: "Quick chat",
    slug: "quick-chat",
    description: "Optional description",
    duration: 30,
    durations: [15, 30],
  });
  await userEvent.click(screen.getByRole("button", { name: "New event type" }));
  expect(screen.getByLabelText("Title")).toHaveValue("");
  await userEvent.click(screen.getByText("Advanced settings"));
  expect(screen.getByLabelText("Description")).toHaveValue("");
  expect(screen.getByRole("checkbox")).not.toBeChecked();
});

it("shows every creation field without enabling a save from the preview alone", () => {
  render(
    <ApprovalDetails
      zone="UTC"
      preview={{
        operation: "create_event_type",
        parameters: {
          title: "Synthetic meeting",
          description: "",
          slug: "synthetic-meeting",
          duration: 60,
          durations: [30, 60],
        },
      }}
    />,
  );
  const preview = screen.getByRole("region", {
    name: "New event type preview",
  });
  for (const text of [
    "Synthetic meeting",
    "None",
    "synthetic-meeting",
    "60 minutes",
    "30, 60 minutes",
  ])
    expect(within(preview).getByText(text)).toBeVisible();
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
});
