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
              {(e.data.status ?? e.data.response?.action_state) && (
                <span>{e.data.status ?? e.data.response?.action_state}</span>
              )}
              {e.data.response?.recovery_info && (
                <span>Recovery: {e.data.response.recovery_info.status}</span>
              )}
              {e.data.task_count !== undefined && (
                <span>{e.data.task_count} tasks</span>
              )}
              {e.data.input_tokens !== undefined && (
                <span>{e.data.input_tokens} input tokens</span>
              )}
              {e.data.output_tokens !== undefined && (
                <span>{e.data.output_tokens} output tokens</span>
              )}
              {e.data.trace_reference &&
                /^[0-9a-f-]{36}$/.test(e.data.trace_reference) && (
                  <span>Sanitized trace {e.data.trace_reference}</span>
                )}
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
