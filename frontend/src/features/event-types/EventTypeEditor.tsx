import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../services/api";
import type {
  EditableEventType,
  EventTypeCreation,
  EventTypeEdit,
} from "../../types/api";
import { WorkspaceDialog } from "../../components/ui/dialog";
import { Button } from "../../components/ui/button";

export function EventTypeEditor({
  sessionId,
  mode,
  busy,
  onClose,
  onReview,
}: {
  sessionId: string;
  mode: string;
  busy: boolean;
  onClose: () => void;
  onReview: (edit: EventTypeEdit | EventTypeCreation) => Promise<boolean>;
}) {
  const events = useQuery({
    queryKey: ["event-types", sessionId],
    queryFn: () =>
      api<EditableEventType[]>(`/event-types?session_id=${sessionId}`),
    retry: false,
  });
  const [creating, setCreating] = useState(false);
  const [slug, setSlug] = useState("");
  const [slugTouched, setSlugTouched] = useState(false);
  const [multipleDurations, setMultipleDurations] = useState(false);
  const [selected, setSelected] = useState<EditableEventType | null>(null);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [duration, setDuration] = useState(30);
  const [durations, setDurations] = useState("");
  const [error, setError] = useState("");
  async function review() {
    if (!selected && !creating) return;
    const values =
      creating && !multipleDurations
        ? [String(duration)]
        : durations.split(",").map((v) => v.trim());
    const options = values.map(Number);
    if (
      !title.trim() ||
      !Number.isInteger(duration) ||
      duration < 1 ||
      duration > 1440 ||
      !values.length ||
      values.some((v) => !/^\d+$/.test(v)) ||
      options.length > 20 ||
      options.some((v) => v < 1 || v > 1440) ||
      new Set(options).size !== options.length ||
      !options.includes(duration)
    ) {
      setError(
        "Enter a name and unique whole-minute durations from 1 to 1440. Allowed durations must include the default duration.",
      );
      return;
    }
    if (
      creating &&
      (!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(slug) || slug.length > 100)
    ) {
      setError(
        "Use a slug of up to 100 lowercase letters, numbers and single hyphens between words.",
      );
      return;
    }
    setError("");
    const settings = {
      title: title.trim(),
      description,
      duration,
      durations: options,
    };
    const ok = await onReview(
      creating
        ? { ...settings, slug }
        : { ...settings, event_type_id: selected!.id },
    );
    if (ok) onClose();
    else
      setError(
        "The preview could not be prepared. Check conversation history before submitting again.",
      );
  }
  const descriptionField = (
    <label>
      Description
      <textarea
        value={description}
        maxLength={5000}
        disabled={busy}
        onChange={(e) => setDescription(e.target.value)}
      />
    </label>
  );
  const durationsField = (
    <label>
      Allowed durations (minutes)
      <input
        value={durations}
        required={!creating}
        disabled={busy}
        placeholder="15, 30, 60"
        onChange={(e) => setDurations(e.target.value)}
      />
    </label>
  );
  return (
    <WorkspaceDialog
      open
      onOpenChange={(open) => !open && !busy && onClose()}
      title="Event types"
      description="Review proposed changes before explicitly confirming a save."
      closeLabel="Close event types"
    >
      <p className="notice">
        {mode === "mock"
          ? "Mock Mode: changes affect only this simulated workspace."
          : creating
            ? "Live Mode: a later confirmation creates a real Cal.com event type."
            : "Live Mode: a later confirmation changes the selected Cal.com event type."}
      </p>
      <div className="action-row">
        <Button
          disabled={busy}
          onClick={() => {
            setCreating(false);
            setError("");
          }}
        >
          Edit existing
        </Button>
        <Button
          disabled={busy}
          onClick={() => {
            setCreating(true);
            setSelected(null);
            setTitle("");
            setDescription("");
            setDuration(30);
            setDurations("");
            setMultipleDurations(false);
            setSlug("");
            setSlugTouched(false);
            setError("");
          }}
        >
          New event type
        </Button>
      </div>
      {events.isLoading ? (
        <p role="status">Loading owned ordinary event types…</p>
      ) : events.isError ? (
        <div role="alert">
          Event types could not be loaded.{" "}
          <Button onClick={() => void events.refetch()}>Retry loading</Button>
        </div>
      ) : events.data?.length === 0 && !creating ? (
        <p>No editable owned ordinary event types are available.</p>
      ) : (
        <form
          className="event-type-form"
          onSubmit={(e) => {
            e.preventDefault();
            void review();
          }}
        >
          {!creating && (
            <label>
              Event type
              <select
                value={selected?.id ?? ""}
                disabled={busy}
                onChange={(e) => {
                  const event =
                    events.data?.find((v) => v.id === Number(e.target.value)) ??
                    null;
                  setSelected(event);
                  setTitle(event?.title ?? "");
                  setDescription(event?.description ?? "");
                  setDuration(event?.duration ?? 30);
                  setDurations(event?.durations.join(", ") ?? "");
                  setError("");
                }}
              >
                <option value="">Select an event type</option>
                {events.data?.map((event) => (
                  <option key={event.id} value={event.id}>
                    {event.title} ({event.durations.join(", ")} minutes)
                  </option>
                ))}
              </select>
            </label>
          )}
          {(selected || creating) && (
            <>
              <label>
                {creating ? "Title" : "Name"}
                <input
                  value={title}
                  maxLength={200}
                  required
                  disabled={busy}
                  onChange={(e) => {
                    const value = e.target.value;
                    setTitle(value);
                    if (creating && !slugTouched)
                      setSlug(
                        value
                          .toLowerCase()
                          .replace(/[^a-z0-9]+/g, "-")
                          .replace(/^-|-$/g, "")
                          .slice(0, 100),
                      );
                  }}
                />
              </label>
              {creating && (
                <label>
                  Booking URL
                  <input
                    value={slug}
                    required
                    maxLength={100}
                    disabled={busy}
                    onChange={(e) => {
                      setSlug(e.target.value);
                      setSlugTouched(true);
                    }}
                  />
                  <span className="fine-print">
                    The last part of your booking URL. Generated from the title;
                    you can change it before reviewing.
                  </span>
                </label>
              )}
              {!creating && descriptionField}
              <label>
                {creating ? "Duration (minutes)" : "Default duration (minutes)"}
                <input
                  type="number"
                  min={1}
                  max={1440}
                  step={1}
                  required
                  value={duration}
                  disabled={busy}
                  onChange={(e) => setDuration(Number(e.target.value))}
                />
              </label>
              {creating ? (
                <details className="event-type-advanced">
                  <summary>Advanced settings</summary>
                  {descriptionField}
                  <label className="event-type-multiple">
                    <input
                      type="checkbox"
                      checked={multipleDurations}
                      disabled={busy}
                      onChange={(e) => {
                        setMultipleDurations(e.target.checked);
                        if (e.target.checked && !durations)
                          setDurations(String(duration));
                      }}
                    />
                    Allow multiple durations
                  </label>
                  {multipleDurations && (
                    <>
                      {durationsField}
                      <p className="fine-print">
                        Separate values with commas and include Duration, which
                        is the default selection.
                      </p>
                    </>
                  )}
                </details>
              ) : (
                durationsField
              )}
              <p className="fine-print">
                Preparing a preview does not save settings or book a meeting.
                New types also require a separate explicit creation
                confirmation.
              </p>
              <Button type="submit" variant="primary" disabled={busy}>
                {creating ? "Review new event type" : "Review changes"}
              </Button>
            </>
          )}
        </form>
      )}
      {error && <p role="alert">{error}</p>}
    </WorkspaceDialog>
  );
}
