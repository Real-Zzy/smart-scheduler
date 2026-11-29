import { useDeadline } from "../../hooks/useDeadline";
import { ApprovalDetails } from "./ApprovalDetails";
import { PlanCard, DailySummaryCard } from "./AdvancedCards";
import {
  CalendarClock,
  CheckCircle2,
  ShieldCheck,
  TriangleAlert,
} from "lucide-react";
import { Button } from "../../components/ui/button";
import { clock, dateTime } from "../../lib/time";
import type { AgentResponse, Booking, Pending } from "../../types/api";
export function BookingCard({
  booking,
  zone,
}: {
  booking: Booking;
  zone: string;
}) {
  return (
    <article className="booking-card">
      <div className="booking-icon">
        <CalendarClock size={18} />
      </div>
      <div>
        <strong>{booking.title}</strong>
        <p>
          {dateTime(booking.start, zone)} – {clock(booking.end, zone)}
        </p>
        <p>
          {Math.round(
            (Date.parse(booking.end) - Date.parse(booking.start)) / 60000,
          )}{" "}
          min · {booking.attendees.map((a) => a.name).join(", ")}
        </p>
      </div>
      <span
        className={"badge " + (booking.status === "cancelled" ? "muted" : "")}
      >
        {booking.status}
      </span>
    </article>
  );
}
export function ResponseCards({
  response: r,
  pending,
  active,
  busy,
  onAction,
  onSelect,
  onReconcile,
  onRefreshPreview,
  zone: sessionZone,
}: {
  response: AgentResponse;
  pending: Pending | null;
  active: boolean;
  busy: boolean;
  onAction: (operation: "confirm" | "reject", p: Pending) => void;
  onSelect: (id: string, text: string) => void;
  onReconcile: () => void;
  onRefreshPreview?: () => void;
  zone: string;
}) {
  const zone = r.display_timezone ?? sessionZone;
  const expired = useDeadline(pending?.expires_at);
  return (
    <>
      {r.plan && <PlanCard plan={r.plan} />}
      <p className="message-text">{r.text}</p>
      {r.daily_summary && <DailySummaryCard summary={r.daily_summary} />}
      {r.questions?.map((q) => (
        <p key={q.replaceAll("_", " ")} className="question">
          {q.replaceAll("_", " ")}
        </p>
      ))}
      {r.slots?.length > 0 && (
        <div className="slot-grid" aria-label="Available slots">
          {r.slots.map((s) => (
            <Button
              key={s.candidate_id}
              disabled={!active || busy}
              onClick={() => onSelect(s.candidate_id, String(s.ordinal))}
            >
              <CalendarClock size={16} />
              <span>
                {s.recommendation && s.ordinal === 1 && (
                  <strong className="recommended-label">Recommended</strong>
                )}
                {dateTime(s.start, zone)}
                <small>
                  {clock(s.start, zone)} – {clock(s.end, zone)} ·{" "}
                  {Math.round(
                    (Date.parse(s.end) - Date.parse(s.start)) / 60000,
                  )}{" "}
                  min
                </small>
                {s.recommendation && (
                  <small className="recommendation-reason">
                    {s.recommendation.explanation}
                  </small>
                )}
                {s.recommendation?.limitations.some((l) =>
                  l.includes("partial"),
                ) && <small>Limited ranking evidence</small>}
              </span>
            </Button>
          ))}
        </div>
      )}
      {r.slots?.length > 0 && !r.text.includes("type another start time") && (
        <p className="fine-print">
          You can also type a different start time and time zone. I will check
          availability before preparing a preview.
        </p>
      )}
      {r.bookings?.map((c) => (
        <div key={c.candidate_id}>
          <BookingCard booking={c.booking} zone={zone} />
          {active && r.status === "clarification_required" && (
            <Button
              disabled={busy}
              onClick={() => onSelect(c.candidate_id, String(c.ordinal))}
            >
              Select {c.ordinal}: {c.booking.title}
            </Button>
          )}
        </div>
      ))}
      {r.tool_results?.some((t) => !t.complete) && (
        <p className="notice">
          Partial results. These bookings do not represent your complete
          external calendar.
        </p>
      )}
      {r.preview && (
        <details className="confirmation-card" open={!!pending && active}>
          <summary>
            {pending && active
              ? "Current approval"
              : "Previous approval preview"}
          </summary>
          <div className="card-heading">
            <ShieldCheck size={19} />
            <strong>
              Review{" "}
              {r.preview.operation === "create_event_type"
                ? "new event type"
                : r.preview.operation === "edit_event_type"
                  ? "event type changes"
                  : String(r.preview.operation ?? "operation")}
            </strong>
            <span className="badge">
              {pending && active
                ? expired
                  ? "Expired"
                  : "Approval required"
                : "History · read only"}
            </span>
          </div>
          <ApprovalDetails preview={r.preview} zone={zone} />
          {pending && active ? (
            <>
              <p className="fine-print">
                {expired
                  ? "This preview has expired. Request fresh details."
                  : `Expires ${dateTime(pending.expires_at, zone)}. Only this exact operation will be approved.`}
              </p>
              {expired && onRefreshPreview && (
                <Button disabled={busy} onClick={onRefreshPreview}>
                  Prepare fresh preview
                </Button>
              )}
              <div className="action-row">
                <Button
                  variant="primary"
                  disabled={busy || expired}
                  onClick={() => onAction("confirm", pending)}
                >
                  Confirm{" "}
                  {pending.kind === "create_event_type"
                    ? "creation"
                    : pending.kind === "edit_event_type"
                      ? "event type changes"
                      : pending.kind === "book"
                        ? "booking"
                        : pending.kind === "cancel"
                          ? "cancellation"
                          : "reschedule"}
                </Button>
                <Button
                  disabled={busy || expired}
                  onClick={() => onAction("reject", pending)}
                >
                  Reject
                </Button>
              </div>
            </>
          ) : (
            <p className="fine-print">
              Historical preview · no longer actionable
            </p>
          )}
        </details>
      )}
      {r.event_type && (
        <section className="result-card success" aria-label="Saved event type">
          <div>
            <strong>{r.event_type.title}</strong>
            <p>{r.event_type.description || "No description"}</p>
            {r.event_type.slug && <p>Slug: {r.event_type.slug}</p>}
            <p>
              Default: {r.event_type.duration} minutes · Allowed:{" "}
              {r.event_type.durations.join(", ")} minutes
            </p>
          </div>
        </section>
      )}
      {r.action_state && (
        <section
          className={
            "result-card " +
            (r.action_state === "SUCCEEDED" ? "success" : "warning")
          }
          role="status"
        >
          {r.action_state === "SUCCEEDED" ? (
            <CheckCircle2 size={20} />
          ) : (
            <TriangleAlert size={20} />
          )}
          <div>
            <strong>
              {r.action_state === "SUCCEEDED"
                ? `Operation verified${r.booking_status ? " · " + r.booking_status : ""}`
                : `Action ${r.action_state}`}
            </strong>
            {r.original_start && (
              <p>
                Previous time: {dateTime(r.original_start, zone)}
                {r.original_end ? " – " + clock(r.original_end, zone) : ""}
              </p>
            )}
            {r.original_start && r.bookings[0] && (
              <p>
                New time: {dateTime(r.bookings[0].booking.start, zone)} –{" "}
                {clock(r.bookings[0].booking.end, zone)}
              </p>
            )}
            <p>
              {r.action_state === "UNKNOWN"
                ? "The operation may have happened. Its outcome is unverified. Do not repeat the mutation."
                : r.recovery_info?.new_confirmation_required
                  ? "Review fresh details before a new approval."
                  : "The result reflects authoritative application and provider evidence."}
            </p>
          </div>
        </section>
      )}
      {r.recovery_info &&
        (r.action_state !== "SUCCEEDED" ||
          r.recovery_info.status === "verified_success") && (
          <section className="recovery-card">
            <strong>
              Recovery · {r.recovery_info.status.replaceAll("_", " ")}
            </strong>
            <p>
              {r.recovery_info.new_confirmation_required
                ? "A new explicit confirmation is required."
                : "Review the known result before continuing."}
            </p>
            {active &&
              ["UNKNOWN", "EXECUTING", "RECONCILING"].includes(
                r.action_state ?? "",
              ) && (
                <Button disabled={busy} onClick={onReconcile}>
                  Check status (read only)
                </Button>
              )}
          </section>
        )}
    </>
  );
}
