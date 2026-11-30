import { dateTime, timeZoneLabel } from "../../lib/time";

type Data = Record<string, unknown>;
type Row = [string, string];
function object(value: unknown): Data {
  return value && typeof value === "object" && !Array.isArray(value)
    ? (value as Data)
    : {};
}
function present(value: unknown) {
  return value !== null && value !== undefined && value !== "";
}
function label(key: string) {
  const text = key.replaceAll("_", " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}
function add(rows: Row[], name: string, value: unknown) {
  if (present(value) && ["string", "number", "boolean"].includes(typeof value))
    rows.push([name, String(value)]);
}
function time(rows: Row[], name: string, value: unknown, zone: string) {
  if (typeof value === "string" && Number.isFinite(Date.parse(value)))
    rows.push([name, dateTime(value, zone)]);
}
function participants(rows: Row[], value: unknown, zone: string, prefix = "") {
  const person = object(value);
  add(rows, prefix + "Attendee", person.name);
  add(rows, prefix + "Email", person.email);
  if (typeof person.timezone === "string" && person.timezone !== zone)
    rows.push([prefix + "Attendee time zone", timeZoneLabel(person.timezone)]);
}
function matchesStartTime(value: unknown, start: unknown, zone: string) {
  if (typeof value !== "string" || typeof start !== "string") return false;
  const instant = Date.parse(start);
  if (!Number.isFinite(instant)) return false;
  const trimmed = value.trim();
  if (/^\d{4}-\d{2}-\d{2}T.*(?:Z|[+-]\d{2}:\d{2})$/i.test(trimmed))
    return Date.parse(trimmed) === instant;
  const clock = /^([01]?\d|2[0-3]):([0-5]\d)(?::([0-5]\d))?$/.exec(trimmed);
  if (!clock || instant % 1000 !== 0) return false;
  const local = new Intl.DateTimeFormat("en-GB", {
    timeZone: zone,
    hourCycle: "h23",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  }).format(new Date(instant));
  return (
    local === `${clock[1].padStart(2, "0")}:${clock[2]}:${clock[3] ?? "00"}`
  );
}
function additionalMeetingField(
  rows: Row[],
  key: string,
  value: unknown,
  start: unknown,
  zone: string,
) {
  if (key.replace(/[\s_-]/g, "").toLowerCase() === "starttime") {
    if (!matchesStartTime(value, start, zone))
      add(rows, "Additional field: Start time", value);
  } else add(rows, label(key), value);
}
function meetingRows(data: Data, zone: string, original: boolean): Row[] {
  const rows: Row[] = [];
  if (original) {
    add(rows, "Title", data.title);
    add(rows, "Status", data.status);
  }
  time(rows, "Start time", data.start, zone);
  let end = data.end;
  if (
    !end &&
    typeof data.start === "string" &&
    Number.isFinite(Date.parse(data.start)) &&
    typeof data.duration === "number"
  )
    end = new Date(
      Date.parse(data.start) + data.duration * 60000,
    ).toISOString();
  time(rows, "End time", end, zone);
  const duration =
    typeof data.duration === "number"
      ? data.duration
      : typeof data.start === "string" && typeof end === "string"
        ? (Date.parse(end) - Date.parse(data.start)) / 60000
        : null;
  if (duration !== null && Number.isFinite(duration))
    rows.push([
      "Duration",
      `${duration} ${duration === 1 ? "minute" : "minutes"}`,
    ]);
  if (original && Array.isArray(data.attendees))
    data.attendees.forEach((person, i) =>
      participants(
        rows,
        person,
        zone,
        data.attendees instanceof Array && data.attendees.length > 1
          ? `${i + 1}. `
          : "",
      ),
    );
  else participants(rows, data.attendee, zone);
  if (Array.isArray(data.guests))
    data.guests.forEach((guest, i) => add(rows, `Guest ${i + 1}`, guest));
  add(rows, "Reason", data.reason);
  for (const [key, value] of Object.entries(object(data.fields)))
    additionalMeetingField(rows, key, value, data.start, zone);
  const known = new Set([
    "title",
    "status",
    "start",
    "end",
    "duration",
    "attendee",
    "attendees",
    "guests",
    "reason",
    "fields",
    "timezone",
    "uid",
    "event_type_id",
    "action_id",
    "payload_hash",
  ]);
  for (const [key, value] of Object.entries(data))
    if (!known.has(key))
      additionalMeetingField(rows, key, value, data.start, zone);
  return rows;
}
function Fields({ rows }: { rows: Row[] }) {
  return (
    <dl>
      {rows.map(([name, value], i) => (
        <div className="detail-row" key={`${name}-${i}`}>
          <dt>{name}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}
export function ApprovalDetails({
  preview,
  zone,
}: {
  preview: Data;
  zone: string;
}) {
  if (preview.operation === "create_event_type") {
    const data = object(preview.parameters);
    return (
      <section aria-label="New event type preview">
        <h3>New event type</h3>
        <Fields
          rows={[
            ["Name", String(data.title ?? "")],
            ["Description", String(data.description || "None")],
            ["Slug", String(data.slug ?? "")],
            ["Default duration", `${data.duration} minutes`],
            [
              "Allowed durations",
              `${Array.isArray(data.durations) ? data.durations.join(", ") : ""} minutes`,
            ],
          ]}
        />
        <p className="fine-print">
          This creates an event type only. Booking a meeting requires separate
          approval.
        </p>
      </section>
    );
  }
  if (preview.operation === "edit_event_type") {
    const before = object(preview.before),
      after = object(preview.after);
    const fields = [
      ["title", "Name"],
      ["description", "Description"],
      ["duration", "Default duration"],
      ["durations", "Allowed durations"],
    ];
    function value(data: Data, key: string) {
      const v = data[key];
      if (key === "durations" && Array.isArray(v))
        return v.join(", ") + " minutes";
      if (key === "duration") return String(v) + " minutes";
      return typeof v === "string" && v !== "" ? v : "None";
    }
    return (
      <table className="event-type-comparison">
        <caption>Event type changes</caption>
        <thead>
          <tr>
            <th scope="col">Setting</th>
            <th scope="col">Before</th>
            <th scope="col">After</th>
          </tr>
        </thead>
        <tbody>
          {fields.map(([key, name]) => {
            const changed = value(before, key) !== value(after, key);
            return (
              <tr key={key} data-changed={changed}>
                <th scope="row">
                  {name}
                  {changed ? " (changed)" : ""}
                </th>
                <td>{value(before, key)}</td>
                <td>{value(after, key)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    );
  }
  const displayZone =
    typeof preview.timezone === "string" ? preview.timezone : zone;
  const original = object(preview.original);
  const rows = meetingRows(object(preview.parameters), displayZone, false);
  return (
    <>
      <Fields rows={[["Time zone", timeZoneLabel(displayZone)]]} />
      {Object.keys(original).length > 0 && (
        <section
          className="original-meeting-card"
          aria-label={
            preview.operation === "cancel"
              ? "Meeting to cancel"
              : "Original meeting"
          }
        >
          <h3>
            {preview.operation === "cancel"
              ? "Meeting to cancel"
              : "Original meeting"}
          </h3>
          <Fields rows={meetingRows(original, displayZone, true)} />
        </section>
      )}
      {rows.length > 0 && (
        <section
          className="approval-parameters"
          aria-label={
            preview.operation === "reschedule"
              ? "New schedule"
              : "Meeting details"
          }
        >
          <h3>
            {preview.operation === "reschedule"
              ? "New schedule"
              : preview.operation === "cancel"
                ? "Cancellation details"
                : "Meeting details"}
          </h3>
          <Fields rows={rows} />
        </section>
      )}
    </>
  );
}
