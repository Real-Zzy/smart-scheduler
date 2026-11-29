import { useQuery } from "@tanstack/react-query";
import { WorkspaceDialog } from "../../components/ui/dialog";
import { Button } from "../../components/ui/button";
import { api } from "../../services/api";
import { timeZoneLabel } from "../../lib/time";
import type { WorkingHours as Hours } from "../../types/api";

function wallClock(value: string) {
  if (value === "24:00") return "12:00 AM (next day)";
  const [hour, minute] = value.split(":").map(Number);
  return `${hour % 12 || 12}:${String(minute).padStart(2, "0")} ${hour < 12 ? "AM" : "PM"}`;
}

function periods(values: { start: string; end: string }[]) {
  return values.length
    ? values
        .map((p) => `${wallClock(p.start)} – ${wallClock(p.end)}`)
        .join(", ")
    : "Unavailable";
}

export function WorkingHours({
  mode,
  onClose,
}: {
  mode: string;
  onClose: () => void;
}) {
  const hours = useQuery({
    queryKey: ["working-hours", mode],
    queryFn: () => api<Hours | null>("/working-hours"),
    retry: false,
  });
  return (
    <WorkspaceDialog
      open
      title="Working hours"
      description="Your default weekly availability schedule. This view is read only."
      closeLabel="Close working hours"
      onOpenChange={(open) => !open && onClose()}
    >
      {mode === "mock" && (
        <p className="notice">Mock Mode: synthetic working hours.</p>
      )}
      <Button disabled={hours.isFetching} onClick={() => void hours.refetch()}>
        Refresh working hours
      </Button>
      {hours.isFetching ? (
        <p role="status">Loading working hours…</p>
      ) : hours.isError ? (
        <p role="alert">
          Working hours could not be loaded. Refresh to try this read again. No
          default hours have been substituted.
        </p>
      ) : hours.data === null ? (
        <p>
          No default working hours schedule is configured in your scheduling
          provider.
        </p>
      ) : hours.data ? (
        <>
          <h3>{hours.data.name}</h3>
          <p>Default schedule</p>
          <p>Time zone: {timeZoneLabel(hours.data.timezone)}</p>
          <table
            className="working-hours-table"
            aria-label="Weekly working hours"
          >
            <thead>
              <tr>
                <th scope="col">Day</th>
                <th scope="col">Working hours</th>
              </tr>
            </thead>
            <tbody>
              {hours.data.days.map((day) => (
                <tr key={day.day}>
                  <th scope="row">{day.day}</th>
                  <td>{periods(day.periods)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {hours.data.overrides.length > 0 && (
            <>
              <h3>Date overrides</h3>
              <table
                className="working-hours-table"
                aria-label="Date overrides"
              >
                <thead>
                  <tr>
                    <th scope="col">Date</th>
                    <th scope="col">Working hours</th>
                  </tr>
                </thead>
                <tbody>
                  {hours.data.overrides.map((day) => (
                    <tr key={day.date}>
                      <th scope="row">{day.date}</th>
                      <td>{periods(day.periods)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </>
      ) : null}
      <p className="fine-print">
        Event types can use a different schedule. Date overrides, connected
        calendar conflicts and booking rules can further change which slots are
        bookable. These hours do not guarantee an available slot.
      </p>
      <p className="fine-print">
        To change working hours, use Availability in Cal.com. CalPilot's daily
        summary working window is a separate server setting.
      </p>
    </WorkspaceDialog>
  );
}
