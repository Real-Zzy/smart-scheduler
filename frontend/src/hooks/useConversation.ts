import { useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { postStream } from "../services/stream";
import type {
  EventTypeCreation,
  EventTypeEdit,
  Pending,
  StreamEvent,
} from "../types/api";
export function useConversation(sessionId: string | null) {
  const client = useQueryClient(),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [events, setEvents] = useState<StreamEvent[]>([]),
    [submitted, setSubmitted] = useState("");
  const active = useRef(sessionId),
    controller = useRef<AbortController | null>(null),
    last = useRef<{ text: string; id: string; session: string | null } | null>(
      null,
    ),
    locked = useRef(false);
  useEffect(() => {
    if (active.current === sessionId) return;
    active.current = sessionId;
    last.current = null;
    controller.current?.abort();
    locked.current = false;
    setBusy(false);
    setError("");
    setEvents([]);
    setSubmitted("");
  }, [sessionId]);
  useEffect(() => () => controller.current?.abort(), []);
  async function run(
    path: string,
    body: Record<string, unknown>,
    text: string,
    targetSession = sessionId,
  ) {
    if (!targetSession || locked.current) return false;
    const sid = targetSession;
    locked.current = true;
    setBusy(true);
    setError("");
    setEvents([]);
    setSubmitted(text);
    const current = new AbortController();
    controller.current = current;
    let failed = false;
    let verifiedMutation = false;
    try {
      await postStream(path, body, current.signal, (event) => {
        if (
          active.current !== sid ||
          event.session_id !== sid ||
          controller.current !== current
        )
          return;
        setEvents((old) => [...old, event]);
        if (event.data.response?.action_state === "SUCCEEDED")
          verifiedMutation = true;
        if (event.type === "error" && !event.data.response) {
          failed = true;
          setError(
            event.data.message ?? "Turn unavailable. Refresh durable history.",
          );
        }
      });
      return !failed;
    } catch (cause) {
      if (active.current === sid && controller.current === current) {
        setError(
          cause instanceof Error
            ? cause.message
            : "Connection lost. Refresh history.",
        );
      }
      return false;
    } finally {
      if (active.current === sid && controller.current === current) {
        await client.invalidateQueries({ queryKey: ["messages", sid] });
        await client.invalidateQueries({ queryKey: ["session", sid] });
        await client.invalidateQueries({ queryKey: ["action", sid] });
        await client.invalidateQueries({ queryKey: ["sessions"] });
        if (verifiedMutation) {
          await client.invalidateQueries({ queryKey: ["agenda"] });
          await client.invalidateQueries({ queryKey: ["event-types"] });
        }
        if (active.current === sid && controller.current === current) {
          locked.current = false;
          setBusy(false);
          setSubmitted("");
        }
      }
    }
  }
  async function send(
    text: string,
    selection?: { id: string; set: string },
    targetSession = sessionId,
  ) {
    const id =
      last.current?.session === targetSession && last.current?.text === text
        ? last.current.id
        : crypto.randomUUID();
    last.current = { text, id, session: targetSession };
    const ok = await run(
      "/chat/stream",
      {
        session_id: targetSession,
        request_id: id,
        text,
        ...(selection
          ? { candidate_id: selection.id, candidate_set: selection.set }
          : {}),
      },
      text,
      targetSession,
    );
    if (
      ok &&
      last.current?.id === id &&
      last.current?.session === targetSession
    )
      last.current = null;
    return ok;
  }
  async function action(
    operation: "confirm" | "reject" | "reconcile",
    pending: Pending,
  ) {
    return run(
      `/actions/${pending.action_id}/${operation}`,
      {
        session_id: sessionId,
        request_id: crypto.randomUUID(),
        mode: pending.mode,
        payload_hash: pending.payload_hash,
        expires_at: pending.expires_at,
      },
      operation === "confirm"
        ? pending.kind === "create_event_type"
          ? "Confirm creation"
          : pending.kind === "edit_event_type"
            ? "Confirm event type changes"
            : "Confirm " + pending.kind
        : operation === "reject"
          ? "Reject operation"
          : "Check status",
    );
  }
  async function prepareEventType(edit: EventTypeEdit | EventTypeCreation) {
    const creating = !("event_type_id" in edit);
    const text = creating
      ? "Review new event type."
      : "Review event type changes.";
    const identity = JSON.stringify(edit);
    const id =
      last.current?.session === sessionId && last.current?.text === identity
        ? last.current.id
        : crypto.randomUUID();
    last.current = { text: identity, id, session: sessionId };
    const ok = await run(
      "/chat/stream",
      {
        session_id: sessionId,
        request_id: id,
        text,
        ...(creating ? { event_type_create: edit } : { event_type_edit: edit }),
      },
      text,
    );
    if (ok && last.current?.id === id) last.current = null;
    return ok;
  }
  async function sendInitial(id: string, text: string) {
    if (sessionId || active.current || locked.current) return false;
    active.current = id;
    return send(text, undefined, id);
  }
  return {
    busy,
    error,
    events,
    submitted,
    send,
    sendInitial,
    prepareEventType,
    action,
    clearError: () => setError(""),
  };
}
