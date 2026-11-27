import { headers } from "./api";
import type { StreamEvent } from "../types/api";
export async function parseStream(
  stream: ReadableStream<Uint8Array>,
  receive: (event: StreamEvent) => void,
) {
  const reader = stream.getReader(),
    decoder = new TextDecoder(),
    seen = new Set<string>();
  let buffer = "",
    done = false;
  try {
    while (true) {
      const chunk = await reader.read();
      buffer += decoder.decode(chunk.value, { stream: !chunk.done });
      buffer = buffer.replace(/\r\n/g, "\n");
      let end;
      while ((end = buffer.indexOf("\n\n")) >= 0) {
        const frame = buffer.slice(0, end);
        buffer = buffer.slice(end + 2);
        const data = frame
          .split("\n")
          .filter((l) => l.startsWith("data:"))
          .map((l) => l.slice(5).trimStart())
          .join("\n");
        if (!data) continue;
        const event = JSON.parse(data) as StreamEvent;
        if (
          typeof event.event_id !== "string" ||
          typeof event.type !== "string" ||
          typeof event.session_id !== "string" ||
          !event.data
        )
          throw new Error("Invalid stream event. Refresh history.");
        if (seen.has(event.event_id)) continue;
        seen.add(event.event_id);
        receive(event);
        if (event.type === "done") done = true;
      }
      if (chunk.done) break;
    }
    if (!done)
      throw new Error(
        "Connection lost. Check history before submitting again.",
      );
  } finally {
    reader.releaseLock();
  }
}
export async function postStream(
  path: string,
  body: unknown,
  signal: AbortSignal,
  receive: (event: StreamEvent) => void,
) {
  const response = await fetch("/api/v1" + path, {
    method: "POST",
    credentials: "same-origin",
    headers: headers(),
    body: JSON.stringify(body),
    signal,
  });
  if (!response.ok || !response.body)
    throw new Error(
      response.status === 409
        ? "The action or selection is stale. Refresh the conversation."
        : "Unable to continue. Refresh history before trying again.",
    );
  await parseStream(response.body, receive);
}
