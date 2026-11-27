import { it, expect } from "vitest";
import { parseStream } from "../src/services/stream";
import type { StreamEvent } from "../src/types/api";
function frame(type: string, id: string) {
  return `event: ${type}\ndata: ${JSON.stringify({ event_id: id, request_id: "request", session_id: "session", type, timestamp: "2030-01-01", data: { phase: "Planning ✓" } })}\n\n`;
}
it("decodes split UTF-8 and arbitrary chunk boundaries, and deduplicates identities", async () => {
  const bytes = new TextEncoder().encode(
    ": heartbeat\n\n" +
      frame("status_update", "1") +
      frame("status_update", "1") +
      frame("done", "2"),
  );
  const seen: StreamEvent[] = [];
  const stream = new ReadableStream<Uint8Array>({
    start(c) {
      for (let i = 0; i < bytes.length; i += 3)
        c.enqueue(bytes.slice(i, i + 3));
      c.close();
    },
  });
  await parseStream(stream, (e) => seen.push(e));
  expect(seen.map((e) => e.type)).toEqual(["status_update", "done"]);
  expect(seen[0].data.phase).toBe("Planning ✓");
});
it("reports malformed events and incomplete streams", async () => {
  for (const data of ["data: {}\n\n", frame("status_update", "1")]) {
    const stream = new ReadableStream<Uint8Array>({
      start(c) {
        c.enqueue(new TextEncoder().encode(data));
        c.close();
      },
    });
    await expect(parseStream(stream, () => {})).rejects.toThrow();
  }
});
