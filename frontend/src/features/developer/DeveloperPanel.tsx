import type { StreamEvent } from "../../types/api";
export function DeveloperPanel({ events }: { events: StreamEvent[] }) {
  return (
    <section className="developer-panel" aria-label="Developer events">
      <strong>Execution events</strong>
      <p>Observed application progress · no hidden model reasoning</p>
      {events.length === 0 ? (
        <p>No execution events in this view yet.</p>
      ) : (
        <ol>
          {events.map((e) => (
            <li key={e.event_id}>
              <code>{e.type}</code>
              <span>{e.data.name ?? e.data.phase ?? e.data.intent ?? ""}</span>
              {e.data.duration_ms !== undefined && (
                <span>{e.data.duration_ms.toFixed(1)} ms</span>
              )}
            </li>
          ))}
        </ol>
      )}
      {events[0] && (
        <p className="request-id">Request {events[0].request_id}</p>
      )}
    </section>
  );
}
