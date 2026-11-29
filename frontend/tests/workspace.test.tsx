import { describe, it, expect, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Composer } from "../src/features/chat/Composer";
import { ResponseCards, BookingCard } from "../src/features/chat/Cards";
import { Agenda } from "../src/features/agenda/Agenda";
import { SessionList } from "../src/features/sessions/SessionList";
import type { AgentResponse, Pending, Booking } from "../src/types/api";
const booking: Booking = {
  uid: "synthetic_uid",
  title: "Founder meeting",
  start: "2030-01-08T13:00:00Z",
  end: "2030-01-08T13:30:00Z",
  status: "accepted",
  attendees: [{ name: "Synthetic Attendee", email: "synthetic@example.com" }],
};
const base: AgentResponse = {
  text: "Actual provider facts",
  status: "ready",
  questions: [],
  bookings: [],
  slots: [],
  preview: null,
  action_state: null,
  booking_status: null,
  event: null,
  display_timezone: "UTC",
  recovery_info: null,
  tool_results: [],
};
const pending: Pending = {
  action_id: "synthetic",
  session_id: "synthetic-session",
  mode: "mock",
  kind: "book",
  payload_hash: "a".repeat(64),
  expires_at: "2099-01-01T00:00:00Z",
};
function cards(
  response: Partial<AgentResponse>,
  active = true,
  p: Pending | null = pending,
) {
  const onAction = vi.fn(),
    onSelect = vi.fn(),
    onReconcile = vi.fn();
  render(
    <ResponseCards
      response={{ ...base, ...response }}
      active={active}
      pending={p}
      busy={false}
      onAction={onAction}
      onSelect={onSelect}
      onReconcile={onReconcile}
      zone="UTC"
    />,
  );
  return { onAction, onSelect, onReconcile };
}
describe("workspace interactions", () => {
  it("sends Enter, preserves Shift+Enter and ignores empty input", async () => {
    const send = vi.fn().mockResolvedValue(true),
      u = userEvent.setup();
    render(<Composer busy={false} onSend={send} />);
    const input = screen.getByRole("textbox");
    await u.type(input, "Plan a meeting{Shift>}{Enter}{/Shift}tomorrow");
    expect(send).not.toHaveBeenCalled();
    await u.keyboard("{Enter}");
    await waitFor(() => expect(send).toHaveBeenCalledOnce());
    expect(send).toHaveBeenCalledWith("Plan a meeting\ntomorrow");
    await waitFor(() => expect(input).toHaveValue(""));
    expect(screen.getByRole("button", { name: "Send message" })).toBeDisabled();
  });
  it("retains draft on connection failure and disables processing submission", async () => {
    const send = vi.fn().mockResolvedValue(false),
      u = userEvent.setup();
    const { rerender } = render(<Composer busy={false} onSend={send} />);
    await u.type(screen.getByRole("textbox"), "Keep my draft");
    await u.click(screen.getByRole("button"));
    expect(screen.getByRole("textbox")).toHaveValue("Keep my draft");
    rerender(<Composer busy onSend={send} />);
    expect(screen.getByRole("button")).toBeDisabled();
    expect(screen.getByRole("textbox")).toBeDisabled();
  });
  it("renders verified booking times, duration and attendee", () => {
    render(<BookingCard booking={booking} zone="America/New_York" />);
    expect(screen.getByText("Founder meeting")).toBeVisible();
    expect(screen.getByText(/30 min · Synthetic Attendee/)).toBeVisible();
    expect(screen.getByText(/8:00 AM/)).toBeVisible();
  });
  it("selects actual slot identities without approving", async () => {
    const { onSelect, onAction } = cards({
      slots: [
        {
          candidate_id: "2",
          ordinal: 2,
          start: booking.start,
          end: booking.end,
          timezone: "UTC",
        },
      ],
    });
    await userEvent.click(screen.getByRole("button"));
    expect(onSelect).toHaveBeenCalledWith("2", "2");
    expect(onAction).not.toHaveBeenCalled();
  });
  it("binds Confirm and Reject to the exact durable preview", async () => {
    const { onAction } = cards({
      preview: { operation: "book", parameters: { duration: 30 } },
    });
    await userEvent.click(
      screen.getByRole("button", { name: "Confirm booking" }),
    );
    expect(onAction).toHaveBeenCalledWith("confirm", pending);
    await userEvent.click(screen.getByRole("button", { name: "Reject" }));
    expect(onAction).toHaveBeenCalledWith("reject", pending);
  });
  it("makes historical previews non-actionable even after expanding them", async () => {
    cards({ preview: { operation: "book" } }, false);
    expect(
      screen.queryByRole("button", { name: "Confirm booking" }),
    ).not.toBeInTheDocument();
    await userEvent.click(screen.getByText("Previous approval preview"));
    expect(screen.getByText(/Historical preview/)).toBeVisible();
    expect(
      screen.queryByRole("button", { name: "Confirm booking" }),
    ).not.toBeInTheDocument();
  });
  it("disables expired approval", () => {
    cards({ preview: { operation: "book" } }, true, {
      ...pending,
      expires_at: "2000-01-01T00:00:00Z",
    });
    expect(
      screen.getByRole("button", { name: "Confirm booking" }),
    ).toBeDisabled();
  });
  it("shows explicit uncertainty and only read-only recovery", async () => {
    const { onReconcile } = cards({
      action_state: "UNKNOWN",
      recovery_info: {
        status: "inconclusive",
        safe_next_actions: ["reconcile"],
        new_confirmation_required: false,
        retryable_read: false,
        causal_proof: false,
      },
    });
    expect(screen.getByText(/outcome is unverified/)).toBeVisible();
    expect(
      screen.queryByRole("button", { name: /retry/i }),
    ).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Check status/ }));
    expect(onReconcile).toHaveBeenCalledOnce();
  });
  it("marks incomplete booking results explicitly", () => {
    cards({
      tool_results: [
        {
          name: "list_bookings",
          complete: false,
          count: 0,
          limitation: "page_limit",
        },
      ],
    });
    expect(screen.getByText(/Partial results/)).toBeVisible();
  });
  it("switches conversation by persisted identity", async () => {
    const select = vi.fn();
    render(
      <SessionList
        sessions={[
          {
            id: "saved",
            title: "Planning",
            mode: "mock",
            timezone: "UTC",
            updated_at: "",
          },
        ]}
        selected={null}
        onSelect={select}
        onCreate={() => {}}
        onRename={() => {}}
        onArchive={() => {}}
        busy={false}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Planning" }));
    expect(select).toHaveBeenCalledWith("saved");
  });
  it("offers a read refresh for agenda errors and accurate empty presentation", async () => {
    const refresh = vi.fn();
    const { rerender } = render(
      <Agenda
        day="2030-01-08"
        onDayChange={() => {}}
        loading={false}
        error
        zone="UTC"
        refresh={refresh}
      />,
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Try this read again" }),
    );
    expect(refresh).toHaveBeenCalled();
    rerender(
      <Agenda
        day="2030-01-08"
        onDayChange={() => {}}
        data={{ bookings: [], complete: false, limitation: "page_limit" }}
        loading={false}
        error={false}
        zone="UTC"
        refresh={refresh}
      />,
    );
    expect(screen.getByText("No bookings in these results")).toBeVisible();
  });
});
