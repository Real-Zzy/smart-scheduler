import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, afterEach, expect, it, vi } from "vitest";
import App from "../src/App";
import { api } from "../src/services/api";
import { postStream } from "../src/services/stream";
import { Agenda } from "../src/features/agenda/Agenda";
import { ResponseCards } from "../src/features/chat/Cards";
import type {
  AgentResponse,
  Message,
  Pending,
  Session,
} from "../src/types/api";
vi.mock("../src/services/api", () => ({ api: vi.fn(), setCsrf: vi.fn() }));
vi.mock("../src/services/stream", () => ({ postStream: vi.fn() }));
const pending: Pending = {
  action_id: "action",
  session_id: "session",
  mode: "mock",
  kind: "book",
  payload_hash: "a".repeat(64),
  expires_at: "2099-01-01T00:00:00Z",
};
const response: AgentResponse = {
  approval_action_id: "action",
  text: "Review this operation",
  status: "confirmation_required",
  questions: [],
  bookings: [],
  slots: [],
  preview: { operation: "book", parameters: { duration: 30 } },
  action_state: null,
  booking_status: null,
  event: null,
  display_timezone: "UTC",
  recovery_info: null,
  tool_results: [],
};
let mode = "mock",
  messages: Message[],
  session: Session;
beforeEach(() => {
  vi.resetAllMocks();
  Element.prototype.scrollIntoView = vi.fn();
  localStorage.clear();
  mode = "mock";
  messages = [];
  session = {
    id: "session",
    title: "New conversation",
    mode: "mock",
    timezone: "UTC",
    updated_at: "2030-01-01",
  };
  vi.mocked(api).mockImplementation(async (path, options) => {
    if (path === "/config")
      return {
        mode,
        timezone: "UTC",
        model: "configured-model",
        csrf: "synthetic",
        cal_configured: false,
        model_configured: false,
        provider: "simulated",
      };
    if (path === "/account") return { status: "connected" };
    if (path.startsWith("/agenda")) return { bookings: [], complete: true };
    if (path === "/sessions") return options?.method === "POST" ? session : [];
    if (path.endsWith("/messages")) return messages;
    if (path.startsWith("/actions/"))
      return { pending, state: "PENDING", response };
    return session;
  });
  vi.mocked(postStream).mockResolvedValue();
});
afterEach(() => vi.useRealTimers());
function app() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      <App />
    </QueryClientProvider>,
  );
  return client;
}
it("lazily creates one session and sends the homepage draft once", async () => {
  app();
  const input = screen.getByRole("textbox");
  await waitFor(() => expect(input).toBeEnabled());
  await userEvent.type(input, "List tomorrow");
  await userEvent.click(screen.getByRole("button", { name: "Send message" }));
  await waitFor(() => expect(postStream).toHaveBeenCalledOnce());
  expect(vi.mocked(postStream).mock.calls[0][1]).toMatchObject({
    session_id: "session",
    text: "List tomorrow",
  });
  expect(
    vi
      .mocked(api)
      .mock.calls.filter(([p, o]) => p === "/sessions" && o?.method === "POST"),
  ).toHaveLength(1);
  await waitFor(() => expect(input).toHaveValue(""));
});
it("preserves a failed first draft after session creation", async () => {
  vi.mocked(postStream).mockRejectedValue(new Error("Connection unavailable"));
  app();
  const input = screen.getByRole("textbox");
  await waitFor(() => expect(input).toBeEnabled());
  await userEvent.type(input, "Keep draft");
  await userEvent.click(screen.getByRole("button", { name: "Send message" }));
  await screen.findByText("Connection unavailable");
  expect(input).toHaveValue("Keep draft");
});
it("shows one approval using its durable identity", async () => {
  session.pending = pending;
  localStorage.setItem("calpilot-session", "session");
  messages = [
    {
      id: "message",
      sequence: 1,
      role: "assistant",
      content: response.text,
      response,
    },
  ];
  app();
  await screen.findByRole("button", { name: "Confirm booking" });
  expect(screen.getAllByText("Review book")).toHaveLength(1);
});
it("hides successful connectivity labels in Live Mode but retains its warning", async () => {
  mode = "live";
  app();
  await screen.findByText("LIVE MODE");
  expect(screen.queryByText("Backend connected")).not.toBeInTheDocument();
  expect(screen.queryByText("Provider connected")).not.toBeInTheDocument();
  expect(screen.getByText(/Confirmed operations modify real/)).toBeVisible();
});
it("refreshes history visibly and clears the old transport error", async () => {
  localStorage.setItem("calpilot-session", "session");
  vi.mocked(postStream).mockRejectedValue(new Error("Stale approval"));
  app();
  const input = screen.getByRole("textbox");
  await waitFor(() => expect(input).toBeEnabled());
  await userEvent.type(input, "List tomorrow");
  await userEvent.click(screen.getByRole("button", { name: "Send message" }));
  await screen.findByText("Stale approval");
  await userEvent.click(
    screen.getByRole("button", { name: "Refresh durable history" }),
  );
  await screen.findByText(/Conversation refreshed/);
  expect(screen.queryByText("Stale approval")).not.toBeInTheDocument();
});
it("does not display restoration during background history refresh", async () => {
  localStorage.setItem("calpilot-session", "session");
  const client = app();
  await screen.findByText("What can I help you plan?");
  await act(async () => {
    await client.refetchQueries({ queryKey: ["messages", "session"] });
  });
  expect(screen.queryByText("Restoring conversation…")).not.toBeInTheDocument();
});
it("accepts an arbitrary agenda date", () => {
  const select = vi.fn();
  render(
    <Agenda
      day="2030-01-08"
      onDayChange={select}
      zone="UTC"
      loading={false}
      error={false}
      refresh={() => {}}
      data={{ bookings: [], complete: true, limitation: null }}
    />,
  );
  fireEvent.change(screen.getByLabelText("Agenda date"), {
    target: { value: "2031-07-15" },
  });
  expect(select).toHaveBeenCalledWith("2031-07-15");
});
it("expires approval while idle without executing on fresh-preview request", () => {
  vi.useFakeTimers();
  const onAction = vi.fn(),
    refresh = vi.fn();
  const p = {
    ...pending,
    expires_at: new Date(Date.now() + 1000).toISOString(),
  };
  render(
    <ResponseCards
      response={response}
      pending={p}
      active
      busy={false}
      onAction={onAction}
      onSelect={() => {}}
      onReconcile={() => {}}
      onRefreshPreview={refresh}
      zone="UTC"
    />,
  );
  expect(screen.getByRole("button", { name: "Confirm booking" })).toBeEnabled();
  act(() => vi.advanceTimersByTime(1002));
  expect(
    screen.getByRole("button", { name: "Confirm booking" }),
  ).toBeDisabled();
  fireEvent.click(
    screen.getByRole("button", { name: "Prepare fresh preview" }),
  );
  expect(refresh).toHaveBeenCalledOnce();
  expect(onAction).not.toHaveBeenCalled();
});

it("offers only fresh preparation for an expired server approval", async () => {
  session.expired_pending = pending;
  localStorage.setItem("calpilot-session", "session");
  app();
  await userEvent.click(
    await screen.findByRole("button", { name: "Prepare fresh preview" }),
  );
  await waitFor(() => expect(postStream).toHaveBeenCalledOnce());
  expect(vi.mocked(postStream).mock.calls[0][0]).toBe("/chat/stream");
  expect(vi.mocked(postStream).mock.calls[0][1]).toMatchObject({
    text: "Refresh preview",
  });
  expect(
    screen.queryByRole("button", { name: "Confirm booking" }),
  ).not.toBeInTheDocument();
});

it("preserves a plan alongside the single identity-bound approval after action refresh", async () => {
  session.pending = pending;
  localStorage.setItem("calpilot-session", "session");
  const withPlan: AgentResponse = {
    ...response,
    plan: {
      plan_id: "plan",
      session_id: "session",
      mode: "mock",
      originating_request_id: "request",
      status: "waiting_approval",
      active_task_id: null,
      aggregate_result: null,
      ordered_tasks: [],
    },
  };
  messages = [
    {
      id: "message",
      sequence: 1,
      role: "assistant",
      content: response.text,
      response: withPlan,
    },
  ];
  app();
  await screen.findByRole("button", { name: "Confirm booking" });
  await waitFor(() =>
    expect(
      vi.mocked(api).mock.calls.some(([path]) => path.startsWith("/actions/")),
    ).toBe(true),
  );
  expect(screen.getByLabelText("Task plan")).toHaveTextContent(
    "waiting approval",
  );
  expect(screen.getAllByText("Review book")).toHaveLength(1);
});

it("moves approval controls to the latest redisplay with the same identity", async () => {
  session.pending = pending;
  localStorage.setItem("calpilot-session", "session");
  messages = ["Original preview", "Latest preview"].map((text, i) => ({
    id: `message-${i}`,
    sequence: i + 1,
    role: "assistant",
    content: text,
    response: { ...response, text },
  }));
  app();
  const button = await screen.findByRole("button", { name: "Confirm booking" });
  expect(
    screen.getAllByRole("button", { name: "Confirm booking" }),
  ).toHaveLength(1);
  expect(button.closest("article")).toHaveTextContent("Latest preview");
  expect(
    screen.getByRole("button", { name: "Generate Daily Summary" }),
  ).toBeVisible();
});

it.each([0, 1, 4])(
  "shows the actual catalog total %i with correct plurality",
  async (total) => {
    const original = vi.mocked(api).getMockImplementation()!;
    vi.mocked(api).mockImplementation((path, options) =>
      path === "/event-types/summary"
        ? Promise.resolve({ total })
        : original(path, options),
    );
    app();
    expect(
      await screen.findByRole("button", {
        name: `view ${total} event type${total === 1 ? "" : "s"}`,
      }),
    ).toBeEnabled();
  },
);
