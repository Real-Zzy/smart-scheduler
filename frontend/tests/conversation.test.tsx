import { act, renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { beforeEach, it, expect, vi } from "vitest";
import { useConversation } from "../src/hooks/useConversation";
import { postStream } from "../src/services/stream";
import type { StreamEvent, AgentResponse } from "../src/types/api";
vi.mock("../src/services/stream", () => ({ postStream: vi.fn() }));
beforeEach(() => vi.clearAllMocks());
function setup(sid = "one") {
  const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    }),
    invalidate = vi.spyOn(client, "invalidateQueries");
  const hook = renderHook(({ id }) => useConversation(id), {
    initialProps: { id: sid },
    wrapper: ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    ),
  });
  return { ...hook, invalidate };
}
function event(sid: string, state: string): StreamEvent {
  return {
    event_id: "event",
    session_id: sid,
    request_id: "request",
    type: "action_result",
    timestamp: "2030-01-01",
    data: { response: { action_state: state } as AgentResponse },
  };
}
it("invalidates agenda only after an observed verified operation result", async () => {
  const receive = vi.mocked(postStream);
  receive.mockImplementation(async (_path, _body, _signal, onEvent) =>
    onEvent(event("one", "UNKNOWN")),
  );
  const { result, invalidate } = setup();
  await act(async () => {
    await result.current.send("reconcile");
  });
  expect(
    invalidate.mock.calls.some(([arg]) => arg?.queryKey?.[0] === "agenda"),
  ).toBe(false);
  receive.mockImplementation(async (_path, _body, _signal, onEvent) =>
    onEvent(event("one", "SUCCEEDED")),
  );
  await act(async () => {
    await result.current.send("Confirm");
  });
  expect(
    invalidate.mock.calls.some(([arg]) => arg?.queryKey?.[0] === "agenda"),
  ).toBe(true);
});
it("aborts old transport and ignores late events after switching sessions", async () => {
  let publish!: (e: StreamEvent) => void, finish!: () => void;
  vi.mocked(postStream).mockImplementation(
    (_p, _b, signal, onEvent) =>
      new Promise<void>((resolve) => {
        publish = onEvent;
        finish = resolve;
        expect(signal.aborted).toBe(false);
      }),
  );
  const { result, rerender } = setup();
  let sent!: Promise<boolean>;
  act(() => {
    sent = result.current.send("List meetings");
  });
  await waitFor(() => expect(result.current.busy).toBe(true));
  rerender({ id: "two" });
  act(() => publish(event("one", "SUCCEEDED")));
  expect(result.current.events).toEqual([]);
  expect(result.current.busy).toBe(false);
  await act(async () => {
    finish();
    await sent;
  });
});
it("suppresses concurrent duplicate submissions and retains request identity after failure", async () => {
  const mock = vi.mocked(postStream);
  let fail!: (error: Error) => void;
  mock.mockImplementation(
    () =>
      new Promise<void>((_resolve, reject) => {
        fail = reject;
      }),
  );
  const { result } = setup();
  let first!: Promise<boolean>;
  act(() => {
    first = result.current.send("Book a meeting");
    void result.current.send("Book a meeting");
  });
  expect(mock).toHaveBeenCalledOnce();
  const firstBody = mock.mock.calls[0][1] as { request_id: string };
  await act(async () => {
    fail(new Error("Disconnected"));
    await first;
  });
  mock.mockResolvedValue();
  await act(async () => {
    await result.current.send("Book a meeting");
  });
  expect((mock.mock.calls[1][1] as { request_id: string }).request_id).toBe(
    firstBody.request_id,
  );
});
