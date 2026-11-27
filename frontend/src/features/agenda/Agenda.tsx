import { CalendarDays, RefreshCw } from "lucide-react";
import type { Page } from "../../types/api";
import { Button } from "../../components/ui/button";
import { clock } from "../../lib/time";
export function Agenda({
  data,
  loading,
  error,
  zone,
  refresh,
}: {
  data?: Page;
  loading: boolean;
  error: boolean;
  zone: string;
  refresh: () => void;
}) {
  const upcoming =
    data?.bookings.filter(
      (b) => !["cancelled", "rescheduled"].includes(b.status),
    ) ?? [];
  return (
    <>
      <div className="agenda-heading">
        <CalendarDays size={18} />
        <h2>Today's agenda</h2>
        <Button variant="ghost" aria-label="Refresh agenda" onClick={refresh}>
          <RefreshCw size={14} />
        </Button>
      </div>
      <p className="agenda-date">
        {new Intl.DateTimeFormat("en-US", {
          timeZone: zone,
          weekday: "long",
          month: "long",
          day: "numeric",
        }).format(new Date())}
      </p>
      <p className="zone">{zone}</p>
      {loading ? (
        <p role="status">Loading today's bookings…</p>
      ) : error ? (
        <div role="alert" className="notice">
          Agenda unavailable.
          <Button onClick={refresh}>Try this read again</Button>
        </div>
      ) : (
        <>
          {!data?.complete && (
            <p className="notice">
              Partial results · calendar may contain other events.
            </p>
          )}
          <div className="agenda-count">
            {data?.complete ? upcoming.length : "—"}
            <span>Cal.com bookings today</span>
          </div>
          {upcoming.length === 0 ? (
            <div className="agenda-empty">
              <CalendarDays size={26} />
              <strong>
                {data?.complete
                  ? "No bookings today"
                  : "No bookings in these results"}
              </strong>
              <p>New meetings for today will appear here after confirmation.</p>
            </div>
          ) : (
            upcoming.map((b) => (
              <article className="agenda-booking" key={b.uid}>
                <span className="agenda-time">
                  {clock(b.start, zone)}
                  <small>{clock(b.end, zone)}</small>
                </span>
                <div>
                  <strong>{b.title}</strong>
                  <p>{b.attendees.map((a) => a.name).join(", ")}</p>
                  <span className="badge">{b.status}</span>
                </div>
              </article>
            ))
          )}
        </>
      )}
      <p className="agenda-note">
        Bookings from your scheduling provider. This is not a complete external
        calendar.
      </p>
    </>
  );
}
