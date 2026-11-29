import { dateTime, timeZoneLabel } from "../../lib/time";
import type { TaskPlan, DailySummary } from "../../types/api";
export function PlanCard({ plan }: { plan: TaskPlan }) {
  return (
    <section
      className="plan-card"
      data-state={plan.status}
      aria-label="Task plan"
    >
      <div className="card-heading">
        <strong>Scheduling plan</strong>
        <span className="badge">{plan.status.replaceAll("_", " ")}</span>
      </div>
      <ol>
        {plan.ordered_tasks.map((t, i) => (
          <li
            key={t.task_id}
            className={
              "plan-task " + (t.task_id === plan.active_task_id ? "active" : "")
            }
          >
            <span className="task-number">{i + 1}</span>
            <div>
              <strong>{t.description}</strong>
              <p>
                {t.status.replaceAll("_", " ")}
                {t.requires_confirmation
                  ? " · independent approval required"
                  : ""}
              </p>
              {t.dependencies.length > 0 && (
                <small>
                  Depends on task{" "}
                  {t.dependencies
                    .map(
                      (id) =>
                        plan.ordered_tasks.findIndex((x) => x.task_id === id) +
                        1,
                    )
                    .join(", ")}
                </small>
              )}
              {t.result && <p>{t.result.text}</p>}
              {t.error && <p className="task-error">{t.error}</p>}
            </div>
          </li>
        ))}
      </ol>
      {plan.aggregate_result && (
        <p className="fine-print">{plan.aggregate_result}</p>
      )}
    </section>
  );
}
export function DailySummaryCard({ summary: s }: { summary: DailySummary }) {
  const working =
    (Date.parse(s.working_end) - Date.parse(s.working_start)) / 60000;
  return (
    <section className="summary-card" aria-label="Daily schedule summary">
      <div className="card-heading">
        <strong>
          Daily briefing ·{" "}
          {new Intl.DateTimeFormat("en-US", {
            dateStyle: "medium",
            timeZone: "UTC",
          }).format(new Date(s.day + "T12:00:00Z"))}
        </strong>
        <span className="badge">
          {s.complete ? "Complete provider result" : "Partial result"}
        </span>
      </div>
      <p className="fine-print">
        {timeZoneLabel(s.timezone)} · known provider bookings
      </p>
      <div className="summary-metrics">
        <div>
          <strong>{s.meeting_count}</strong>
          <span>known meetings</span>
        </div>
        <div>
          <strong>{s.scheduled_minutes} min</strong>
          <span>scheduled duration</span>
        </div>
        <div>
          <strong>{s.occupied_minutes} min</strong>
          <span>unique occupied</span>
        </div>
      </div>
      <p>
        {s.upcoming_count} upcoming / in progress · {s.completed_count}{" "}
        completed · {s.pending_count} awaiting provider approval
      </p>
      <p>{s.working_occupied_minutes} minutes occupied within working hours</p>
      <div
        className="occupancy-track"
        role="meter"
        aria-label="Known working-hours occupancy"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round((s.working_occupied_minutes / working) * 100)}
      >
        <div
          style={{
            width: `${Math.min(100, (s.working_occupied_minutes / working) * 100)}%`,
          }}
        />
      </div>
      <p>
        Longest known unallocated interval: {s.longest_unallocated_minutes}{" "}
        minutes.
      </p>
      {s.overlaps.length > 0 ? (
        <p className="notice">
          {s.overlaps.length} overlapping interval
          {s.overlaps.length === 1 ? "" : "s"} observed.
        </p>
      ) : (
        <p>
          {s.complete
            ? "No overlaps among these bookings."
            : "Overlap assessment is incomplete."}
        </p>
      )}
      {s.unallocated.length > 0 && (
        <details>
          <summary>Known unallocated intervals</summary>
          {s.unallocated.map((i) => (
            <p key={i.start}>
              {dateTime(i.start, s.timezone)} – {dateTime(i.end, s.timezone)}
            </p>
          ))}
        </details>
      )}
      {s.upcoming.length > 0 && (
        <>
          <strong>Upcoming known bookings</strong>
          <ul>
            {s.upcoming.slice(0, 5).map((b) => (
              <li key={b.uid}>
                {b.title} · {dateTime(b.start, s.timezone)}
              </li>
            ))}
          </ul>
        </>
      )}
      <p className="notice">{s.notice}</p>
    </section>
  );
}
