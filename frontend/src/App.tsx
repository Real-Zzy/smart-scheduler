import { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CalendarCheck2,
  ChevronDown,
  Code2,
  Menu,
  Settings2,
  ShieldCheck,
  Wifi,
  PanelRight,
  ArrowRight,
} from "lucide-react";
import { api, setCsrf } from "./services/api";
import type {
  AgentResponse,
  Config,
  Message,
  Pending,
  Session,
} from "./types/api";
import type { Page } from "./types/api";
import { Button } from "./components/ui/button";
import { WorkspaceDialog } from "./components/ui/dialog";
import { SessionList } from "./features/sessions/SessionList";
import { EventTypeEditor } from "./features/event-types/EventTypeEditor";
import { WorkingHours } from "./features/working-hours/WorkingHours";
import { Agenda } from "./features/agenda/Agenda";
import { Composer } from "./features/chat/Composer";
import { ResponseCards } from "./features/chat/Cards";
import { DeveloperPanel } from "./features/developer/DeveloperPanel";
import { calendarDate, timeZoneLabel } from "./lib/time";
import { useDeadline } from "./hooks/useDeadline";
import { useConversation } from "./hooks/useConversation";
const suggestions = [
  "Show my schedule for today.",
  "Book a 30-minute meeting.",
  "What meetings do I have tomorrow?",
  "Reschedule an upcoming meeting.",
];
export default function App() {
  const [workingHours, setWorkingHours] = useState(false);
  const [eventTypes, setEventTypes] = useState(false);
  const [creating, setCreating] = useState(false);
  const creatingRef = useRef(false);
  const [selectedDay, setSelectedDay] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [syncNotice, setSyncNotice] = useState("");
  const historyCache = useRef(new Map<string, Message[]>());
  const client = useQueryClient(),
    [sid, setSid] = useState<string | null>(() =>
      localStorage.getItem("calpilot-session"),
    ),
    [settings, setSettings] = useState(false),
    [left, setLeft] = useState(false),
    [right, setRight] = useState(false),
    [developer, setDeveloper] = useState(
      () => localStorage.getItem("calpilot-developer") === "true",
    ),
    [notice, setNotice] = useState(""),
    [rename, setRename] = useState<Session | null>(null),
    [title, setTitle] = useState(""),
    [archive, setArchive] = useState<Session | null>(null);
  const autoScroll = useRef(true);
  const bottom = useRef<HTMLDivElement>(null),
    feed = useRef<HTMLDivElement>(null);
  const config = useQuery({
    queryKey: ["config"],
    queryFn: async () => {
      const c = await api<Config>("/config");
      setCsrf(c.csrf);
      return c;
    },
    retry: 1,
  });
  const ready = !!config.data;
  const eventTypeSummary = useQuery({
    queryKey: ["event-types", "summary"],
    queryFn: () => api<{ total: number }>("/event-types/summary"),
    enabled: ready,
    retry: 1,
  });
  const sessions = useQuery({
    queryKey: ["sessions"],
    queryFn: () => api<Session[]>("/sessions"),
    enabled: ready,
  });
  const detail = useQuery({
    queryKey: ["session", sid],
    queryFn: () => api<Session>(`/sessions/${sid}`),
    enabled: ready && !!sid,
    retry: false,
  });
  const messages = useQuery({
    queryKey: ["messages", sid],
    queryFn: () => api<Message[]>(`/sessions/${sid}/messages`),
    enabled: ready && !!sid,
    refetchInterval: 5000,
  });
  const [older, setOlder] = useState<Message[]>([]);
  useEffect(() => setOlder([]), [sid]);
  const pending = detail.data?.pending ?? null;
  const approvalExpired = useDeadline(pending?.expires_at);
  const action = useQuery({
    queryKey: ["action", sid, pending?.action_id],
    queryFn: () =>
      api<{ pending: Pending; state: string; response: AgentResponse }>(
        `/actions/${pending?.action_id}?session_id=${sid}`,
      ),
    enabled: ready && !!pending,
    refetchInterval: 10000,
  });
  const zone =
    detail.data?.timezone ?? config.data?.timezone ?? "America/New_York";
  const agendaDay = selectedDay ?? calendarDate(zone);
  const agenda = useQuery({
    queryKey: ["agenda", zone, agendaDay],
    queryFn: () =>
      api<Page>(
        "/agenda?timezone=" + encodeURIComponent(zone) + "&day=" + agendaDay,
      ),
    enabled: ready,
    refetchInterval: 60000,
  });
  const account = useQuery({
    queryKey: ["account"],
    queryFn: () => api<{ status: string }>("/account"),
    enabled: ready,
    retry: false,
  });
  const chat = useConversation(sid);
  if (sid && messages.data !== undefined)
    historyCache.current.set(sid, messages.data);
  const history = [
    ...older,
    ...(messages.data ?? (sid ? historyCache.current.get(sid) : []) ?? []),
  ];
  const restoring =
    !!sid && !historyCache.current.has(sid) && (!ready || messages.isLoading);
  const attachedPreview =
    pending &&
    history
      .filter((m) => m.response?.approval_action_id === pending.action_id)
      .at(-1);
  const selectedRef = useRef(sid);
  selectedRef.current = sid;
  async function refreshHistory() {
    const current = sid;
    setRefreshing(true);
    setSyncNotice("");
    try {
      await Promise.all([
        messages.refetch({ throwOnError: true }),
        detail.refetch({ throwOnError: true }),
        ...(pending ? [action.refetch({ throwOnError: true })] : []),
      ]);
      if (selectedRef.current !== current) return;
      chat.clearError();
      setSyncNotice(
        "Conversation refreshed. Expired approvals require a new preview.",
      );
    } catch {
      if (selectedRef.current === current)
        setSyncNotice("History refresh failed. Please try again.");
    } finally {
      setRefreshing(false);
    }
  }
  useEffect(() => {
    if (autoScroll.current || !!chat.submitted)
      bottom.current?.scrollIntoView({ behavior: "instant" });
  }, [messages.data, chat.events.length, chat.submitted, pending, action.data]);
  function select(id: string, newlyCreated = false) {
    if (creatingRef.current && !newlyCreated) return;
    setSid(id);
    localStorage.setItem("calpilot-session", id);
    setLeft(false);
    setNotice("");
    setSyncNotice("");
  }
  async function create(firstMessage?: string): Promise<boolean> {
    if (creatingRef.current) return false;
    creatingRef.current = true;
    setCreating(true);
    try {
      const session = await api<Session>("/sessions", {
        method: "POST",
        body: JSON.stringify({ timezone: zone }),
      });
      client.setQueryData(["session", session.id], session);
      client.setQueryData(["messages", session.id], []);
      historyCache.current.set(session.id, []);
      select(session.id, true);
      void client.invalidateQueries({ queryKey: ["sessions"] });
      return firstMessage
        ? await chat.sendInitial(session.id, firstMessage)
        : true;
    } catch (error) {
      setNotice((error as Error).message);
      return false;
    } finally {
      creatingRef.current = false;
      setCreating(false);
    }
  }
  async function renameSession() {
    if (!rename || !title.trim()) return;
    try {
      await api(`/sessions/${rename.id}`, {
        method: "PATCH",
        body: JSON.stringify({ title: title.trim() }),
      });
      setRename(null);
      await client.invalidateQueries({ queryKey: ["sessions"] });
    } catch (e) {
      setNotice((e as Error).message);
    }
  }
  async function archiveSession() {
    if (!archive) return;
    try {
      await api(`/sessions/${archive.id}`, { method: "DELETE" });
      if (sid === archive.id) {
        setSid(null);
        localStorage.removeItem("calpilot-session");
      }
      setArchive(null);
      await client.invalidateQueries({ queryKey: ["sessions"] });
    } catch {
      setNotice(
        "This conversation has an active or uncertain operation. Resolve it before archiving.",
      );
      setArchive(null);
    }
  }
  const lastAssistant = history
    .filter((m) => m.role === "assistant")
    .at(-1)?.id;
  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <span className="brand-icon">
            <CalendarCheck2 size={21} />
          </span>
          <span>
            CalPilot<small>Scheduling workspace</small>
          </span>
        </div>
        <div className="connection-strip">
          <span
            className={
              "mode-badge " + (config.data?.mode === "live" ? "live" : "")
            }
          >
            {config.data?.mode === "live" ? "LIVE MODE" : "MOCK MODE"}
          </span>
          {(config.data?.mode !== "live" || !ready) && (
            <span className="connection">
              <span className={ready ? "status-dot" : "status-dot offline"} />
              {ready ? "Backend connected" : "Connecting"}
            </span>
          )}
          {config.data?.mode === "live" && (
            <span className="provider-status">
              {config.data.model
                ? `Model: ${config.data.model}`
                : "Model not configured"}
            </span>
          )}
          {(config.data?.mode !== "live" || account.isError) && (
            <span className="provider-status">
              {account.isError
                ? "Provider unavailable"
                : account.data
                  ? "Provider connected"
                  : "Checking provider"}
            </span>
          )}
        </div>
        <Button
          variant="ghost"
          aria-label="Open settings"
          onClick={() => setSettings(true)}
        >
          <Settings2 size={18} />
        </Button>
      </header>
      {config.data?.mode === "live" && (
        <div className="live-warning">
          Live Mode · Confirmed operations modify real Cal.com bookings.
        </div>
      )}
      <div className="workspace">
        <aside className={"sidebar " + (left ? "mobile-open" : "")}>
          <Button
            variant="ghost"
            className="mobile-nav"
            aria-label="Close conversations"
            onClick={() => setLeft(false)}
          >
            Close conversations
          </Button>
          <SessionList
            sessions={sessions.data ?? []}
            selected={sid}
            onSelect={select}
            onCreate={() => void create()}
            onRename={(s) => {
              setRename(s);
              setTitle(s.title);
            }}
            onArchive={setArchive}
            busy={!ready || creating}
          />
          {sessions.isLoading && <p role="status">Loading conversations…</p>}
          {sessions.isError && (
            <Button onClick={() => void sessions.refetch()}>
              Reload conversations
            </Button>
          )}
          <div className="sidebar-bottom">
            <ShieldCheck size={17} />
            <div>
              <strong>You're in control</strong>
              <p>Every scheduling change requires your approval.</p>
            </div>
          </div>
        </aside>
        <main className="chat-panel">
          <div className="chat-heading">
            <Button
              variant="ghost"
              className="mobile-nav"
              aria-label="Toggle conversations"
              onClick={() => setLeft(!left)}
            >
              <Menu size={18} />
            </Button>
            <div>
              <h1>{detail.data?.title ?? "Your scheduling copilot"}</h1>
              <p>
                {timeZoneLabel(zone)}
                <ChevronDown size={12} /> <span>·</span>{" "}
                {config.data?.mode === "live"
                  ? "Cal.com scheduling"
                  : "Simulated scheduling workspace"}
              </p>
            </div>
            <div className="heading-actions">
              <Button
                variant="ghost"
                aria-label="Toggle developer panel"
                aria-pressed={developer}
                onClick={() => {
                  setDeveloper(!developer);
                  localStorage.setItem(
                    "calpilot-developer",
                    String(!developer),
                  );
                }}
              >
                <Code2 size={18} />
              </Button>
              <Button
                variant="ghost"
                className="agenda-toggle"
                aria-label="Toggle agenda"
                onClick={() => setRight(!right)}
              >
                <PanelRight size={18} />
              </Button>
            </div>
          </div>
          <div
            className="message-feed"
            ref={feed}
            onScroll={(e) => {
              const el = e.currentTarget;
              autoScroll.current =
                el.scrollHeight - el.scrollTop - el.clientHeight < 180;
            }}
          >
            {config.isError ? (
              <div className="error-banner" role="alert">
                Backend unavailable.{" "}
                <Button onClick={() => void config.refetch()}>Reconnect</Button>
              </div>
            ) : null}
            {notice && (
              <div className="error-banner" role="alert">
                {notice}
              </div>
            )}
            {detail.isError && (
              <div className="error-banner" role="alert">
                Conversation unavailable or archived. Choose another
                conversation.
              </div>
            )}
            {!sid ? (
              <div className="welcome">
                <span className="welcome-icon">
                  <CalendarCheck2 size={30} />
                </span>
                <span className="eyebrow">A LITTLE LESS BACK-AND-FORTH</span>
                <h2>Make room for what matters.</h2>
                <p>
                  Plan meetings, find a time, and keep your day moving.
                  <br />
                  CalPilot handles the details. You approve the changes.
                </p>
                <Button
                  variant="primary"
                  onClick={() => void create()}
                  disabled={!ready}
                >
                  Start a conversation <ArrowRight size={16} />
                </Button>
                <div className="welcome-notes">
                  <span>
                    <ShieldCheck size={15} />
                    Approval before every change
                  </span>
                  <span>
                    <Wifi size={15} />
                    {config.data?.mode === "live"
                      ? "Real scheduling data"
                      : "Safe, simulated workspace"}
                  </span>
                </div>
              </div>
            ) : (
              <>
                {restoring && <p role="status">Restoring conversation…</p>}
                {messages.isError && (
                  <div role="alert">
                    History unavailable.{" "}
                    <Button onClick={() => void messages.refetch()}>
                      Refresh history
                    </Button>
                  </div>
                )}
                {(messages.data?.length ?? 0) >= 100 && (
                  <Button
                    onClick={() => {
                      const first = history[0];
                      if (first)
                        void api<Message[]>(
                          `/sessions/${sid}/messages?before=${first.sequence}`,
                        ).then((rows) => setOlder((old) => [...rows, ...old]));
                    }}
                  >
                    Load earlier messages
                  </Button>
                )}
                {history.length === 0 && !restoring && (
                  <div className="conversation-empty">
                    <span className="welcome-icon">
                      <CalendarCheck2 size={26} />
                    </span>
                    <h2>What can I help you plan?</h2>
                    <p>
                      Ask naturally. I'll clarify the details and check with you
                      before making a change.
                    </p>
                    <div className="suggestions">
                      {suggestions.map((s) => (
                        <Button
                          key={s}
                          disabled={chat.busy}
                          onClick={() => void chat.send(s)}
                        >
                          {s}
                          <ArrowRight size={15} />
                        </Button>
                      ))}
                    </div>
                  </div>
                )}
                {history.map((m) => (
                  <article key={m.id} className={"message " + m.role}>
                    <div className="avatar">
                      {m.role === "user" ? "You" : <CalendarCheck2 size={17} />}
                    </div>
                    <div className="message-body">
                      <span className="message-author">
                        {m.role === "user" ? "You" : "CalPilot"}
                      </span>
                      {m.response ? (
                        <ResponseCards
                          response={m.response}
                          pending={
                            attachedPreview?.id === m.id ? pending : null
                          }
                          active={
                            attachedPreview?.id === m.id ||
                            (m.id === lastAssistant && !pending)
                          }
                          busy={chat.busy}
                          onAction={(op, p) => void chat.action(op, p)}
                          onSelect={(id, text) => {
                            if (m.response?.candidate_set)
                              void chat.send(text, {
                                id,
                                set: m.response.candidate_set,
                              });
                          }}
                          onRefreshPreview={() =>
                            void chat.send("Refresh preview")
                          }
                          onReconcile={() => void chat.send("reconcile")}
                          zone={zone}
                        />
                      ) : (
                        <p className="message-text">{m.content}</p>
                      )}
                    </div>
                  </article>
                ))}
                {pending &&
                  !attachedPreview &&
                  action.data?.state === "PENDING" && (
                    <div
                      className="current-preview"
                      aria-label="Current approval"
                    >
                      <ResponseCards
                        response={action.data.response}
                        pending={pending}
                        active
                        busy={chat.busy}
                        onAction={(op, p) => void chat.action(op, p)}
                        onSelect={() => {}}
                        onRefreshPreview={() =>
                          void chat.send("Refresh preview")
                        }
                        onReconcile={() => void chat.send("reconcile")}
                        zone={zone}
                      />
                    </div>
                  )}
                {detail.data?.expired_pending && !pending && (
                  <div className="notice" role="status">
                    This approval has expired. No operation is authorized by it.
                    <Button
                      disabled={chat.busy}
                      onClick={() => void chat.send("Refresh preview")}
                    >
                      Prepare fresh preview
                    </Button>
                  </div>
                )}
                {syncNotice && <p role="status">{syncNotice}</p>}
                {chat.submitted && (
                  <div className="inflight-message">
                    <span>You</span>
                    <p>{chat.submitted}</p>
                  </div>
                )}
                {chat.busy && (
                  <div className="processing" role="status">
                    <span className="pulse" />
                    {chat.events.at(-1)?.data.phase?.replaceAll("_", " ") ??
                      chat.events.at(-1)?.data.name?.replaceAll("_", " ") ??
                      "Working on your request…"}
                  </div>
                )}
                {chat.error && (
                  <div className="error-banner" role="alert">
                    {chat.error}
                    <Button
                      disabled={refreshing}
                      onClick={() => void refreshHistory()}
                    >
                      {refreshing
                        ? "Refreshing history…"
                        : "Refresh durable history"}
                    </Button>
                    <p>
                      A disconnected stream does not cancel an operation. No
                      automatic mutation retry occurs.
                    </p>
                  </div>
                )}
              </>
            )}
            <div ref={bottom} />
          </div>
          {developer && <DeveloperPanel events={chat.events} />}
          <div className="composer-wrap">
            <Composer
              conversationId={sid}
              busy={!ready || chat.busy || detail.isError || creating}
              onSend={(text) => (sid ? chat.send(text) : create(text))}
            />
            <p className="composer-hint">
              {config.data?.mode === "live"
                ? "Live scheduling · review every preview carefully."
                : "Mock Mode · synthetic bookings, no external calendar changes."}
            </p>
          </div>
        </main>
        <aside className={"agenda-panel " + (right ? "mobile-open" : "")}>
          <Button
            variant="ghost"
            className="agenda-toggle"
            aria-label="Close agenda"
            onClick={() => setRight(false)}
          >
            Close agenda
          </Button>
          <div className="agenda-actions">
            <Button disabled={!ready} onClick={() => setWorkingHours(true)}>
              View working hours
            </Button>
            <Button
              disabled={
                !ready ||
                chat.busy ||
                creating ||
                (!!pending && !approvalExpired)
              }
              onClick={() => {
                void (async () => {
                  if (!sid && !(await create())) return;
                  void client.invalidateQueries({
                    queryKey: ["event-types", "summary"],
                  });
                  setEventTypes(true);
                })();
              }}
            >
              {eventTypeSummary.isError
                ? "view event types"
                : eventTypeSummary.data?.total !== undefined
                  ? `view ${eventTypeSummary.data.total} event type${eventTypeSummary.data.total === 1 ? "" : "s"}`
                  : "view … event types"}
            </Button>
          </div>
          <Agenda
            data={agenda.data}
            loading={agenda.isLoading}
            error={agenda.isError}
            zone={zone}
            day={agendaDay}
            onDayChange={setSelectedDay}
            dateActions={
              <div className="agenda-actions">
                <Button
                  disabled={!sid || chat.busy}
                  onClick={() =>
                    void chat.send(
                      "Summarize my schedule on " + agendaDay + " in " + zone,
                    )
                  }
                >
                  Generate Daily Summary
                </Button>
              </div>
            }
            refresh={() => void agenda.refetch()}
          />
        </aside>
      </div>
      {workingHours && (
        <WorkingHours
          mode={config.data?.mode ?? "mock"}
          onClose={() => setWorkingHours(false)}
        />
      )}
      {eventTypes && sid && (
        <EventTypeEditor
          sessionId={sid}
          mode={config.data?.mode ?? "mock"}
          busy={chat.busy}
          onClose={() => setEventTypes(false)}
          onReview={chat.prepareEventType}
        />
      )}
      <WorkspaceDialog
        open={settings}
        onOpenChange={setSettings}
        title="Workspace settings"
      >
        <dl className="settings-list">
          <dt>Mode</dt>
          <dd>{config.data?.mode ?? "Unavailable"}</dd>
          <dt>Timezone</dt>
          <dd>{timeZoneLabel(zone)}</dd>
          <dt>Model</dt>
          <dd>{config.data?.model ?? "Deterministic Mock interpreter"}</dd>
          <dt>Cal.com credentials</dt>
          <dd>
            {config.data?.cal_configured ? "Configured" : "Not configured"}
          </dd>
          <dt>OpenAI credentials</dt>
          <dd>
            {config.data?.model_configured ? "Configured" : "Not configured"}
          </dd>
        </dl>
        <p>
          Mode and credentials are configured on the server. Restart the backend
          to change mode. Credentials never enter the browser.
        </p>
      </WorkspaceDialog>
      <WorkspaceDialog
        open={!!rename}
        onOpenChange={(o) => !o && setRename(null)}
        title="Rename conversation"
      >
        <label>
          Conversation title
          <input
            aria-label="Conversation title"
            value={title}
            maxLength={200}
            onChange={(e) => setTitle(e.target.value)}
          />
        </label>
        <Button variant="primary" onClick={() => void renameSession()}>
          Save title
        </Button>
      </WorkspaceDialog>
      <WorkspaceDialog
        open={!!archive}
        onOpenChange={(o) => !o && setArchive(null)}
        title="Archive conversation"
      >
        <p>
          Hide this conversation from your workspace. Pending previews are
          rejected. Bookings and audit history are retained; no booking is
          cancelled. Active or uncertain operations block archival.
        </p>
        <Button onClick={() => void archiveSession()}>
          Archive conversation
        </Button>
      </WorkspaceDialog>
    </div>
  );
}
