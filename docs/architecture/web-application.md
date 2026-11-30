# Web Application Architecture

## Implemented scope and runtime

Phase 5 adds a single-user React scheduling workspace around the existing shared
ConversationService. No second Agent or authorization state machine exists.
The three-column light workspace includes persistent conversations, structured
chat results, explicit approval cards, today's provider bookings and a collapsible
sanitized execution panel. Responsive navigation keeps chat usable on narrow screens.
Generate Daily Summary sits below the selected agenda date and timezone, before
the booking results, and continues to summarize the selected date.

The committed frontend lock resolves React 19.3.1, TypeScript 6.0.3, Vite 8.4.0,
Tailwind 4.3.5, TanStack Query 5.108.4, Lucide React 1.82.0, Radix Dialog 1.3.1,
Vitest 5.1.2 and Playwright 1.65.1. Local shadcn-style Button variants use CVA,
clsx and tailwind-merge; dialogs use the accessible Radix primitive. There is no
runtime shadcn framework or global state store. Node 22.22.2 is pinned in Docker
and CI and satisfies the strictest installed dependency's engine requirement.
The owner's original Node 20.3.1 is too old; do not use it for frontend commands.

Official compatibility references:
[Vite Node requirements](https://vite.dev/guide/),
[Tailwind Vite integration](https://tailwindcss.com/docs/installation/using-vite),
[React versions](https://react.dev/versions).

## Four-container deployment

```mermaid
flowchart LR
    B[Local browser] -->|127.0.0.1:3000| F[Frontend Nginx and React assets]
    F -->|Internal REST and SSE proxy| A[FastAPI backend]
    A --> P[(PostgreSQL)]
    A --> R[(Redis)]
    A --> C[Cal.com and OpenAI in Live Mode only]
```

Only the frontend port is published by default. PostgreSQL and Redis retain their
original named volumes. Backend startup still migrates under its advisory lock.
compose.dev.yml explicitly publishes localhost:8000 for Vite hot reload. Nginx
preserves Host/Origin, disables API buffering/caching/compression and uses bounded
200-second upstream timeouts. Its SPA fallback serves React routes. No secrets or
private runtime configuration are passed into the frontend build. Nested frontend
dependencies and artifacts are excluded from the Docker context.

## React component and state ownership

```mermaid
flowchart TD
    App[Workspace shell] --> Sessions[Session list and archive dialogs]
    App --> Chat[Messages and composer]
    App --> Agenda[Today agenda]
    App --> Developer[Sanitized execution panel]
    Chat --> Cards[Slots bookings approval and recovery cards]
    App --> Query[TanStack Query REST cache]
    Chat --> Hook[Request-scoped stream hook]
    Hook --> Parser[Fetch ReadableStream SSE parser]
```

REST server state is in TanStack Query; drafts, selected panels and stream state are
native React state. A selected session ID and developer-panel preference are the
only localStorage values. No API key or transcript is stored there. Dynamic user,
model and provider text is rendered as text, never injected HTML. Dates use en-US
presentation and the selected session's IANA timezone, including slot cards.

## REST contracts and application boundary

```mermaid
flowchart LR
    HTTP[Versioned typed browser routes] --> W[Workspace ownership and history]
    HTTP --> CS[Resources.conversation]
    HTTP --> BS[BookingService and AccountService]
    CS --> Confirmation[Existing ConfirmationService]
    CS --> Recovery[Existing recovery services]
    Confirmation --> PG[(Durable action and claim)]
```

| Method | Route under /api/v1 | Contract |
| --- | --- | --- |
| GET | health/live; health/ready | Existing process and infrastructure health |
| GET | config | Establish browser context; safe mode/timezone/model and credential-presence booleans, CSRF token |
| GET | account | Sanitized connection status, provider name and timezone |
| POST | sessions | Validated timezone; create owned conversation |
| GET | sessions | Recent active conversations; offset and limit, maximum 100 |
| GET | sessions/{id} | Authoritative pending identity and current candidate-set identity |
| PATCH | sessions/{id} | Bounded title update |
| DELETE | sessions/{id} | Archive, retaining all audit records and bookings |
| GET | sessions/{id}/messages | Typed chronological history; before sequence and limit, maximum 200 |
| POST | chat/stream | session_id, request_id, actual text, optional bound candidate_id/candidate_set |
| GET | actions/{id}?session_id=... | Owned action state and exact current preview/result |
| POST | actions/{id}/confirm | Exact action request; shared trusted confirmation then normal graph resume |
| POST | actions/{id}/reject | Exact pending identity; normal shared rejection |
| POST | actions/{id}/reconcile | Scoped existing read-only recovery |
| GET | agenda?timezone=... | Actual bounded BookingPage for local midnight-to-midnight |

HTTP errors use the existing sanitized envelope/correlation ID. SSE errors use the
event protocol below. Routes return DTOs, never ORM records or raw provider bodies.
Initial titles derive deterministically from the first accepted message. Rename and
archive never invoke a model. Archival rejects pending previews but refuses active
processing, CONFIRMED, EXECUTING, UNKNOWN or RECONCILING work. No booking is cancelled
and no operation evidence is erased by archival.

## Actual incremental SSE protocol

```mermaid
sequenceDiagram
    participant UI as React browser
    participant N as Nginx
    participant A as API and tracked task
    participant C as Shared conversation
    UI->>N: POST chat request and durable request ID
    N->>A: Same-origin validated request
    A-->>UI: message_start
    A->>C: Admit turn and interpret actual intent
    C-->>UI: status_update and real tool_start events
    C-->>UI: Actual tool_end after IO
    C-->>A: Grounded typed response or pending interrupt
    A-->>UI: Structured results and response or error
    A-->>UI: done and close stream
```

Each frame contains id, event and JSON data fields, separated by a blank line. The
JSON envelope has event_id, request_id, session_id, type, timestamp and data. Event
identities combine a random stream ID and increasing sequence; they are stable
within that stream, not an event replay log. Types are message_start, status_update,
tool_start, tool_end, booking_list, slot_options, confirmation_required,
action_result, recovery_required, response, error and done. Complete AgentResponse
objects accompany structured result events. No fake message_delta or model token
streaming is implemented. Tool duration is observed monotonic elapsed time, not
fabricated timing. Intent routing is high-level typed interpretation, not arbitrary
model-selected low-level mutation calls. Private prompts/reasoning never enter events.

The parser incrementally decodes UTF-8, buffers partial frames/CRLF boundaries,
deduplicates event IDs and requires explicit done. Heartbeats occur during idle
intervals. Browser cancellation aborts transport; it does not retry a turn.

## Browser confirmation and local security

```mermaid
sequenceDiagram
    participant B as Browser
    participant W as Workspace boundary
    participant C as Shared conversation
    participant P as PostgreSQL action controller
    B->>W: Confirm exact action hash expiry mode session and request ID
    W->>W: Validate Host Origin cookie CSRF and session membership
    W->>P: Resolve exact current pending action
    W->>C: Trusted button event for that identity
    C->>P: Shared confirmation and atomic claim
    C-->>B: Verified result or explicit uncertainty
```

The server establishes a random HttpOnly SameSite=Strict browser cookie; its Redis
record stores workspace identity and a separate CSRF token. Workspace session
membership is server-established. Every unsafe browser request requires an allowed
Origin and matching CSRF header. Allowed Host and Origin default to localhost and
127.0.0.1 on ports 3000/5173. WEB_ORIGINS can narrow this list. No permissive CORS
middleware exists. Nginx adds CSP, no-sniff and frame-ancestor restrictions.

An action request contains session_id, request_id, mode, payload_hash and expires_at;
the route path supplies action_id. A boolean is insufficient. Current pending state,
server ownership, exact immutable identity and expiration are checked before the
shared service checks them again during admitted execution. Buttons and whole
actual text consent share ConfirmationService. Historical preview cards are
read-only; the current server-resolved pending card alone has buttons. No restore,
refresh, candidate selection or HTTP success independently authorizes a mutation.

This is a localhost browser boundary, not multi-tenant authentication. It protects
against unrelated web origins and cross-workspace session/action substitution;
it does not protect against a malicious local process or a compromised browser.
Do not expose the application to the public internet. Clearing/expiring the browser
cookie removes access through that browser, while durable audit records and the
synthetic state remain retained. Browser/workspace Redis metadata is persistent;
there is no automatic destructive namespace migration or cleanup.

## Disconnect and durable recovery

```mermaid
flowchart TD
    D[Transport disconnected] --> T[Tracked admitted task continues bounded execution]
    T --> P[Persist authoritative response and action]
    D --> R[Reload conversation history and current action]
    R --> Q{Durable state}
    Q -->|Pending| C[Redisplay exact approval without execution]
    Q -->|Terminal| F[Display grounded result]
    Q -->|Uncertain| U[Read-only reconciliation and manual review]
```

At most sixteen in-process stream tasks run concurrently. Each has a bounded
128-event queue and 180-second execution budget. Disconnect closes only its
iterator; the tracked producer completes and persists or leaves recoverable durable
state. Graceful shutdown waits fifteen seconds then cancels remaining tasks, retaining
existing fencing/recovery semantics. There is no background job service. An approval
interrupt closes the stream; later approval is a separate request.

Reconnect retrieves durable messages and current pending state; it does not replay
SSE history or infer success. Failed text submission retains its draft and request
identity for the same input within that session. A switch clears this retry identity.
Ordinary REST reads have a twenty-second client timeout. A new intentional turn gets a new identity. Session
switch aborts the old transport and checks both session identity and controller
before applying events. UNKNOWN has no generic mutation Retry control; users may
check status through read-only reconciliation. Local exactly-once protections do
not imply external exactly-once scheduling.

## Mock Workspace compatibility

```mermaid
flowchart TD
    W[Opaque browser workspace] --> S1[Conversation A actions messages and checkpoints]
    W --> S2[Conversation B actions messages and checkpoints]
    S1 --> M[Shared Redis workspace Mock scheduler]
    S2 --> M
    A[Workspace agenda] --> M
    CLI[Existing CLI session] --> L[Legacy session-scoped Mock scheduler]
    Other[Different browser workspace] --> I[Isolated Mock scheduler]
```

The central factory's explicit for_workspace scope uses
calpilot:mock:workspace:<workspace-UUID>:scheduler. Compare-and-set atomic updates
remain unchanged. Session-owned actions and runtime/checkpoint keys remain scoped
to their conversations. Live Mode still uses Cal.com account truth. Legacy CLI
sessions retain calpilot:mock:scheduler:<session-UUID>; no data is copied, removed
or silently merged. reset affects only the provider's explicitly selected namespace.
Independent test workspaces use unique IDs. Browser agenda and conversations share
the same explicit workspace factory scope, never a process-global Mock account.

## Development and verification

Use Node 22.22.2 and Docker Compose. From the root, with existing ignored local
POSTGRES_PASSWORD configured and APP_MODE=mock:

```sh
make frontend-install
APP_MODE=mock make up
# Open http://localhost:3000
make check
make frontend-check
make integration-up
make test-integration
make integration-down
make down
```

For hot reload, start Docker with compose.yml plus compose.dev.yml, then run
make frontend-dev and open localhost:5173. Vite proxies same-origin /api requests
to localhost:8000 without rewriting Host or Origin. Existing CLI/read-only and
controlled diagnostics remain separate; no live mutations or paid model calls are
part of quality checks. Browser acceptance must target an isolated Mock deployment,
never the owner's Live environment. See the [Phase 5 report](../development/phase5-report.md)
for actual checks, screenshots and unverified limitations.

## Reproducible isolated browser acceptance

Use Node 22.22.2, make frontend-install and install Chromium once with
cd frontend && npx playwright install chromium. Return to the repository root.
Port 3000 must be free; stop your normal application first with make down if needed,
retaining its volumes. The E2E fixtures explicitly target the project name below
and reject non-test or Live application settings.

```sh
(
  set -e
  export APP_MODE=mock APP_ENV=test
  export POSTGRES_DB=calpilot_acceptance POSTGRES_USER=calpilot_acceptance
  export POSTGRES_PASSWORD=isolated-stack-only
  export CAL_API_KEY= OPENAI_API_KEY= OPENAI_MODEL=
  trap 'docker compose --env-file /dev/null -p calpilot-phase5-acceptance down' EXIT
  docker compose --env-file /dev/null -p calpilot-phase5-acceptance up --build -d --wait --wait-timeout 120
  make test-e2e
)
```

These overrides live only in the subshell and never overwrite .env or the owner's
shell credentials. Cleanup retains the isolated acceptance volumes. CI uses the
same project and synthetic settings, with an always-run cleanup step. Screenshots
and traces are ignored local artifacts under frontend/test-results.

## Phase 6 advanced extension

The same shared service now coordinates bounded persisted plans and independent
mutation approvals, deterministic daily summaries, explainable provider-slot ranking
and primary-attendee/additional-guest contracts. No new Agent, service container or
schema migration is introduced. See [advanced features](advanced-agent-features.md)
and [Phase 6 results](../development/phase6-report.md) for verified scope and limits.

## Phase 7 evaluation and sanitized observability

The existing services now support isolated synthetic evaluation and bounded explicit
metadata spans while automatic private tracing stays disabled. No product hybrid
mode, schema or scheduling authorization change is introduced. See
[evaluation and observability](evaluation-and-observability.md) and
[Phase 7 report](../development/phase7-report.md) for actual results, model-quality
shortfalls and pending owner-controlled verification. Current delivery status is
in the [Phase 8 report](../development/phase8-report.md).

## Owner acceptance feedback corrections

The homepage composer creates a session only when needed for its first submitted turn.
Each current approval is attached to the matching assistant response by its durable
action ID; prior previews are collapsed/read-only, including compatibility fallback
for older stored responses. Approval expiration has a client deadline timer and a
server-enforced boundary. Successful history refresh has explicit feedback; preparation
of a fresh expired preview still uses the shared conversation and requires new consent.
UNKNOWN is not a permission to prepare/retry an uncertain mutation.

Agenda accepts a directly selected YYYY-MM-DD date via the optional day parameter,
with the chosen timezone and local midnight boundaries. Frontend cache identity includes
both date and timezone. Date navigation is not a complete calendar/event-mirroring feature.
Live successful connectivity badges are hidden; errors and the Live mutation warning
remain. See [feedback verification](../development/phase8-feedback-report.md).

The second owner review keeps streaming behavior unchanged. Approval details use
structured rows and a nested original-meeting card, with one expiration notice.
Additional start_time fields that match the canonical start instant or local clock
are displayed once, using the complete canonical date/time. Differing values remain
visible as Additional field: Start time. This presentation rule never changes the
immutable preview payload or the fields submitted for authorization.
Display-only timezone labels replace underscores without changing IANA identifiers.
Repeated pending previews retain action identity so only the latest matching message
owns controls. Exact `confirm cancel` input is accepted only for cancellation by both
trusted consent gates; quoted or extended input does not authorize it. The selected-day
summary button is named `Generate Daily Summary`. See the
[second review report](../development/phase8-review2-report.md).


## Owned event type editor

The owner-authorized Event types panel reads GET /event-types?session_id=... and
submits a typed event_type_edit draft through the existing chat stream. It uses
the same shared conversation, approval graph, confirmation commands and durable
action controller. Four settings appear in a before/after table. Catalog refresh
follows verified writes; no new direct-write endpoint or client consent flag exists.
See [event-type editing](event-type-editing.md) for ownership, migration and UNKNOWN
boundaries. Missing-duration messages list available types and their actual allowed
durations without inviting incompatible selection or shortening a meeting.


## New types and catalog count

The later owner-authorized creation form is part of the same panel. A typed
event_type_create draft uses the existing chat stream and exact action confirmation.
GET /event-types/summary returns only the full provider catalog count under the
browser workspace guard. The sidebar shows view N event type(s), sharing a full-width
action grid with Generate Daily Summary. See [creation architecture](event-type-creation.md).
