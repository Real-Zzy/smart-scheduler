import type { ReactNode } from "react";
import { CalendarDays, RefreshCw } from "lucide-react";
import type { Page } from "../../types/api";
import { Button } from "../../components/ui/button";
import { calendarDate, clock, shiftDay, timeZoneLabel } from "../../lib/time";
export function Agenda({
  data,
  loading,
  error,
  zone,
  refresh,
  day,
  onDayChange,
  dateActions,
}: {
  data?: Page;
  loading: boolean;
  error: boolean;
  zone: string;
  refresh: () => void;
  day: string;
  onDayChange: (day: string) => void;
  dateActions?: ReactNode;
}) {
  const upcoming =
    data?.bookings.filter(
      (b) => !["cancelled", "rescheduled"].includes(b.status),
    ) ?? [];
  return (
    <>
      <div className="agenda-heading">
        <CalendarDays size={18} />
        <h2>
          {day === calendarDate(zone) ? "Today's agenda" : "Daily agenda"}
        </h2>
        <Button variant="ghost" aria-label="Refresh agenda" onClick={refresh}>
          <RefreshCw size={14} />
        </Button>
      </div>
      <label className="agenda-date-picker">
        Date
        <input
          type="date"
          aria-label="Agenda date"
          value={day}
          onChange={(event) => {
            if (event.target.value) onDayChange(event.target.value);
          }}
        />
      </label>
      <div className="agenda-navigation">
        <Button
          aria-label="Previous day"
          onClick={() => onDayChange(shiftDay(day, -1))}
        >
          Previous
        </Button>
        <Button onClick={() => onDayChange(calendarDate(zone))}>Today</Button>
        <Button
          aria-label="Next day"
          onClick={() => onDayChange(shiftDay(day, 1))}
        >
          Next
        </Button>
      </div>
      <p className="agenda-date">
        {new Intl.DateTimeFormat("en-US", {
          timeZone: "UTC",
          weekday: "long",
          year: "numeric",
          month: "long",
          day: "numeric",
        }).format(new Date(day + "T12:00:00Z"))}
      </p>
      <p className="zone">Time zone: {timeZoneLabel(zone)}</p>
      {dateActions}
      {loading ? (
        <p role="status">Loading bookings for the selected date…</p>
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
            <span>Cal.com bookings on this date</span>
          </div>
          {upcoming.length === 0 ? (
            <div className="agenda-empty">
              <CalendarDays size={26} />
              <strong>
                {data?.complete
                  ? "No bookings on this date"
                  : "No bookings in these results"}
              </strong>
              <p>
                Bookings for the selected date appear here after verified
                confirmation.
              </p>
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
