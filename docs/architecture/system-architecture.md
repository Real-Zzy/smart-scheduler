# CalPilot System Architecture

## Status and architectural contract

This is the approved architecture of the delivered Python modular monolith.
Phases 0–6 are accepted; Phase 7 engineering and Phase 7.1 functional remediation
pass local gates, with documented model-quality limitations. Phase 8 prepares
reviewer reproduction and delivery; live browser acceptance, the recording and
release-commit remote CI remain owner-controlled checks.

The sixteen diagrams originated as target design in Phase 0. They describe logical
boundaries, not sixteen deployed services. Deployment (diagram 4), action states
(diagram 12), execution-event SSE (diagram 13) and provider modes (diagram 14) below
are reconciled with the delivered runtime. Historical phase-boundary sections
retain what was implemented at that phase; they are not current feature exclusions.
The focused implementation documents cover actual transport, recovery, advanced
features and evaluation. P2 contact memory, saved preferences, full calendar
visualization and cloud deployment remain unsupported.

See [requirements](../development/requirements.md), [roadmap](../development/roadmap.md),
[ADRs](../adr/0001-modular-monolith.md) and
[final capability evidence](../delivery/final-verification.md).

The owner later authorized [owned event-type editing](event-type-editing.md): four
settings, before/after approval and the same durable execution boundary. Migration
0002 extends task/action kinds while preserving frozen revision 0001. The subsequent
[owned event-type creation](event-type-creation.md) extension uses a full preview and
independent confirmation; revision 0003 preserves both prior migrations.
The later [read-only working-hours view](working-hours.md) reads the provider default
schedule through the same scoped scheduling services, without writes or schema changes.
[Empty-slot diagnostics](availability-diagnostics.md) now add bounded checks of actual
event-specific schedules, overlapping bookings and requested-window duration; the
existing Action Controller and fresh dispatch checks remain unchanged.

## Boundaries and invariants

FastAPI owns REST, validation, session isolation, action confirmation, health,
readiness, request correlation, unified errors and SSE transport. LangGraph owns
context, intent and structured parameter extraction, task planning, routing,
clarification, entity resolution, interruption/resumption and grounded responses.
One Agent uses deterministic Python workflows. The LLM proposes plans and
parameters; it cannot authorize a mutation, invent trusted identifiers or construct
arbitrary HTTP calls. Typed service contracts isolate business logic from HTTP and
LLM adapters.

All booking creation, cancellation and rescheduling must pass through the Action
Controller. Both explicit conversational confirmation and UI buttons submit the
same backend authorization command. A confirmation binds session, mode, action ID,
immutable payload hash and expiration. PostgreSQL checks ownership and atomically
claims an operation before execution. Reject stale, expired, changed or replayed
confirmations. Editing a payload supersedes its action and requires fresh approval.
Read-only queries need no confirmation.

Before execution, retrieve current booking state and live availability where
relevant. Cached availability is advisory. Services must validate event type rules,
attendees, timezone, target identity and conflicts. The CalClient alone handles
Cal.com HTTP, endpoint-specific versions, timeouts and error normalization.
Cancellation and Reschedule reuse Booking retrieval; Booking and Reschedule reuse
Availability. Provider methods expose a finite operation set, never arbitrary URLs.

Cal.com owns bookings, availability, event types, profile and scheduling rules.
PostgreSQL owns conversations, messages, tasks, actions, confirmation evidence,
operation attempts, execution outcomes, idempotency and audit records. There is no
competing local booking database. Minimal immutable scheduling snapshots are
operation evidence, not independently editable booking truth. Redis owns checkpoints,
runtime context, TTL caches and locks. Redis loss must not authorize a write or lose
a durable execution claim. Namespace all state by mode and session; mock/live data
and actions must never cross boundaries.

An atomic PostgreSQL claim and unique idempotency constraint prevent local duplicate
execution; neither guarantees strict exactly-once external effects. A timeout or
worker death after dispatch means UNKNOWN, not FAILED. Never automatically retry
an uncertain mutation. Reconcile against Cal.com using durable attempt evidence;
retain UNKNOWN and request manual review when no unique outcome can be established.

Store instants in UTC and preserve the user's IANA timezone for display and intent.
Resolve relative dates with an explicit reference instant. Clarify ambiguous times,
DST gaps/folds and ambiguous booking matches before preparation. Only actual
provider data may supply event type IDs or booking UIDs.

## Historical Phase 1 implementation boundaries

The backend package is `backend/app`, imported as `app` with `PYTHONPATH=backend`.
The root manifest and lockfile are shared by local tools and the image. Only health
HTTP routes exist. Resources are lifespan-owned; network work never occurs at
module import. PostgreSQL transactions remain caller-owned. Action preparation,
confirmation and atomic claims are repository primitives, not an exposed execution
controller or an external mutation capability.

The five tables follow the target ER design with session/mode composite foreign
keys, deterministic message sequence numbers and restrictive deletion. Sessions
can be archived rather than cascading audit deletion. Tasks currently have one
validated same-session dependency edge; a multi-intent planner/DAG is not implemented.
Payload, owner, kind, expiry and idempotency identity are immutable at the database
level; a PostgreSQL trigger also enforces the action transition graph.

Phase 1 Compose has backend, PostgreSQL and Redis, persistent named volumes and
no host database ports. Backend localhost:8000 publishing is a temporary development
exception approved for this phase. Startup applies serialized Alembic migrations
before Uvicorn; the final Nginx frontend topology below remains the Phase 5 target.
Redis checkpoint keys use `calpilot:` prefixes and mode/session thread identities;
critical authorization still belongs to PostgreSQL. Full operating instructions,
actual validation limits and acceptance status are in the
[Phase 1 report](../development/phase1-report.md).

## Historical Phase 2 implementation boundaries

CalClient owns a single reusable HTTPX client and a finite, host-pinned operation
map. LiveCalProvider validates external envelopes and normalizes them to immutable
application contracts. MockCalProvider implements the same port with synthetic
Redis state and compare-and-set mutation conflict protection. Selection and
lifecycle are centralized in Resources.scheduling. No mock LLM, production graph,
OpenAI client or public mutation HTTP endpoint is added.

Account/EventType/Booking/Availability services validate actual IDs, supported
constraints and mode/account identity. Cancellation reuses Booking retrieval and
supported event validation; Reschedule reuses Booking and fresh Availability,
including bookingUidToReschedule. Event/profile caches are scoped by mode, session
and account. Write validation bypasses caches; availability is always queried fresh
in this phase. See [API contracts](../api/cal-api-reference.md) for pagination,
status-anchor limitations and supported event variants.

The minimal MutationExecutionService implements the approved Action Controller
boundary for deterministic services, without conversational consent interpretation.
Session-bound preparation persists immutable payload/identity. Trusted interactive
approval confirms that durable action. One PostgreSQL conditional claim commits
before revalidation, a durable dispatch-intent attempt, and provider mutation.
No transaction spans user input or network execution. Audit data is allowlisted;
known rejection/non-dispatch is FAILED, uncertain external results are UNKNOWN.
Stale EXECUTING records remain non-reclaimable. The existing state machine and
schema are reused without rewriting revision 0001.

Phase 2 is accepted following local tests and owner-supplied evidence of the
separately approved live lifecycle, including replacement UID linkage and final
cancellation. Future conversational context must adopt the latest verified booking
UID after rescheduling before subsequent reads or mutations. The
[Phase 2 report](../development/phase2-report.md) distinguishes the evidence sources.
Phase 3 now implements the conversational service and CLI documented in
[Agent implementation](agent-implementation.md); its verification is recorded in
the [Phase 3 report](../development/phase3-report.md).
The diagrams below retain the approved logical design; delivered deployment and
streaming labels are updated. Focused implementation documents distinguish current
behavior from historical and unsupported scope.

## Historical Phase 4 implementation boundary

The existing state machine now has on-demand scoped reconciliation and stale-action
recovery. Dispatch-intent and turn-publication fencing preserve PostgreSQL authority;
no Redis lease or checkpoint grants consent. Missing approval checkpoints enter the
existing approval gate with a new preview/confirmation. Five tables and frozen
migration history remain unchanged; no worker service or autonomous replay exists.
See [reliability and recovery](reliability-and-recovery.md) for actual evidence,
transaction boundaries and remaining manual cases. The sixteen target diagrams
below remain intact; public UI/transport features are not implemented by Phase 4.

## Diagram 1 — System Context

```mermaid
flowchart LR
    Browser[User browser] --> App[CalPilot application boundary]
    App --> PG[(PostgreSQL: durable application truth)]
    App --> Redis[(Redis: runtime coordination)]
    subgraph External[External system boundary]
        Cal[Cal.com: scheduling source of truth]
        AI[OpenAI: language processing]
        Trace[LangSmith: optional P1 traces]
    end
    App -->|HTTPS| Cal
    App -->|HTTPS| AI
    App -.->|Redacted optional traces| Trace
```

## Diagram 2 — Detailed System Architecture

```mermaid
flowchart TB
    React[React frontend] --> Nginx[Nginx static serving and proxy]
    Nginx --> API[FastAPI REST and SSE]
    API --> Graph[Single LangGraph Agent]
    API -->|Explicit consent| Action[Action Controller]
    Graph -->|Write proposal| Action
    Graph -->|Read| Reads[Read-only service methods]
    Graph --> Local[Time Resolver and Entity Resolver]
    Graph -.-> Extra[Local P1: Slot Ranker, Daily Summary, Task Aggregation]
    Action --> Guards[Local Confirmation Service and Idempotency Guard]
    Reads --> Booking["Booking: GET /v2/bookings and /v2/bookings/{bookingUid}, POST /v2/bookings"]
    Reads --> Availability["Availability: GET /v2/slots"]
    Reads --> Events["Event Type: GET /v2/event-types"]
    Reads --> Account["Account: GET /v2/me"]
    Action -->|Authorized create| Booking
    Action --> Cancel["Cancellation: POST /v2/bookings/{bookingUid}/cancel"]
    Action --> Move["Reschedule: POST /v2/bookings/{bookingUid}/reschedule"]
    Cancel -->|Read target| Booking
    Move -->|Read target| Booking
    Booking --> Availability
    Move --> Availability
    Booking --> Provider[Scheduling adapter boundary: CalClient or mock]
    Cancel --> Provider
    Move --> Provider
    Availability --> Provider
    Events --> Provider
    Account --> Provider
    Provider --> Cal[Cal.com REST API]
    Provider --> Fixture[Isolated mock scheduler]
    Graph --> LLM[OpenAI or deterministic mock LLM adapter]
    LLM --> OpenAI[OpenAI API]
    Graph --> Runtime[Redis runtime and checkpoint adapter]
    Action --> Repository[PostgreSQL repositories]
    API --> Repository
    Repository --> PG[(PostgreSQL)]
    Runtime --> Redis[(Redis)]
    Graph -.-> Trace[Optional redacted LangSmith traces]
```

Booking exposes separate read and write methods; only its read methods are
reachable from the read route. The Action Controller is the exclusive entry to
create/cancel/reschedule execution. All providers and repositories are in-process
modules, not independently deployed services.

## Diagram 3 — Business Services and External API Mapping

```mermaid
flowchart LR
    Agent[Workflow routing] --> Local[Local: Time and Entity Resolvers]
    Agent --> Extras[Local P1: Slot Ranker, Daily Summary, Task Aggregation]
    Action[Action Controller] --> Guards[Local: Confirmation Service and Idempotency Guard]
    Action --> Booking[Booking Service]
    Action --> Cancel[Cancellation Service]
    Action --> Move[Reschedule Service]
    Cancel -->|Retrieval reuse| Booking
    Move -->|Retrieval reuse| Booking
    Booking --> Available[Availability Service]
    Move --> Available
    Agent --> Types[Event Type Service]
    Agent --> Account[Account Service]
    Booking --> Client[Shared CalClient]
    Cancel --> Client
    Move --> Client
    Available --> Client
    Types --> Client
    Account --> Client
    Client --> B["GET /v2/bookings and /v2/bookings/{bookingUid}, POST /v2/bookings"]
    Client --> C["POST /v2/bookings/{bookingUid}/cancel"]
    Client --> R["POST /v2/bookings/{bookingUid}/reschedule"]
    Client --> S["GET /v2/slots"]
    Client --> E["GET /v2/event-types"]
    Client --> M["GET /v2/me"]
```

## Diagram 4 — Deployment Topology

```mermaid
flowchart LR
    Browser[Browser] -->|127.0.0.1:3000 only host port| Front
    subgraph Network[Private Docker Compose network]
        Front[Nginx frontend container] -->|REST and unbuffered SSE| Back[FastAPI backend container]
        Back --> PG[PostgreSQL container]
        Back --> Redis[Redis container with Search support]
    end
    PG --> PV[(PostgreSQL named volume)]
    Redis --> RV[(Redis persistence named volume)]
    Back -->|HTTPS| Cal[Cal.com]
    Back -->|HTTPS| AI[OpenAI]
    Back -.->|Optional HTTPS| Trace[LangSmith]
```

The delivered Compose deployment has four services with health-based startup.
Backend, PostgreSQL and Redis have no published host ports. Nginx serves the built
React assets and proxies REST and unbuffered SSE. Only the development override
publishes backend loopback access. The reviewer override uses loopback port 13000
by default, separate synthetic volumes and matching allowed origins.

The private bridge permits outbound provider HTTPS in Live Mode. Redis JSON/Search
and the official saver are covered by real-service tests. Ordinary shutdown retains
named volumes. This local application has no public authentication and must not be
exposed to the internet.

## Diagram 5 — PostgreSQL ER Diagram

```mermaid
erDiagram
    sessions ||--o{ messages : contains
    sessions ||--o{ tasks : owns
    sessions ||--o{ actions : authorizes
    tasks ||--o{ actions : prepares
    actions ||--o{ operation_attempts : records
    sessions ||--o| user_preferences : "optional P2"
    sessions {
        uuid id PK
        string mode
        string timezone
        datetime created_at
    }
    messages {
        uuid id PK
        uuid session_id FK
        string role
        text content
        string correlation_id
        datetime created_at
    }
    tasks {
        uuid id PK
        uuid session_id FK
        string intent
        string status
        json parameters
        uuid depends_on_task_id FK
    }
    actions {
        uuid id PK
        uuid session_id FK
        uuid task_id FK
        string mode
        string kind
        json immutable_payload
        string payload_hash
        string state
        string idempotency_key UK
        datetime expires_at
        datetime confirmed_at
        json confirmation_evidence
        datetime claimed_at
        int version
    }
    operation_attempts {
        uuid id PK
        uuid action_id FK
        int attempt_number
        string status
        string external_booking_uid
        json sanitized_result
        datetime started_at
        datetime finished_at
    }
    user_preferences {
        uuid session_id PK,FK
        string timezone
        json preferences
    }
```

This is a proposal, not a migration. Enforce session/mode relationships and unique
scoped idempotency keys, plus a unique attempt number per action. Use transactions
and conditional state updates for claims. Confirmation evidence is embedded in the
action proposal; a normalized confirmation/audit table may be designed in Phase 1.
The task dependency relationship is validated as an acyclic graph in P1. Preferences
are optional P2. No booking entity duplicates Cal.com scheduling ownership.

## Diagram 6 — Redis Runtime State

```mermaid
flowchart TB
    Runtime[Mode and session scoped Redis runtime] --> Checkpoints[LangGraph checkpoints via AsyncRedisSaver]
    Runtime --> Context[Session context and temporary references]
    Runtime --> Candidates[Candidate bookings and candidate slots]
    Runtime --> Pending[Pending action cache]
    Runtime --> Locks[Session and action locks]
    Runtime --> Catalog[Event type and account profile caches]
    Context --> TTL[TTL and expiration policies]
    Candidates --> TTL
    Pending --> TTL
    Locks --> TTL
    Catalog --> TTL
    TTL --> Miss[Expired or missing state]
    Miss --> PG[Recover durable actions and messages from PostgreSQL]
    Miss --> Cal[Refresh scheduling facts from Cal.com]
    PG --> Runtime
```

Checkpoint TTL, retention and cleanup must be tested with the selected saver.
Locks have bounded leases and do not substitute for PostgreSQL claims. Recovery
must inspect durable operation status before replaying any interrupted workflow.

## Diagram 7 — Agent Workflow

```mermaid
flowchart TD
    Input[User message] --> Load[Load isolated session]
    Load --> Context[Resolve context and references]
    Context --> Intent[Extract structured intent]
    Intent --> Plan[Plan task]
    Plan --> Validate[Validate parameters and actual identifiers]
    Validate -->|Missing or ambiguous| Clarify[Ask for clarification]
    Clarify --> Input
    Validate --> Route{Read or write}
    Route -->|Read| Read[Query business services]
    Route -->|Write| Pending[Prepare immutable action]
    Pending --> Confirm{Explicit human confirmation}
    Confirm -->|Reject| Rejected[REJECTED]
    Confirm -->|Expired| Expired[EXPIRED]
    Confirm -->|Modify| Superseded[SUPERSEDED and prepare again]
    Superseded --> Validate
    Confirm -->|Approve| Authorize[Backend authorization and atomic claim]
    Authorize --> Execute[Revalidate and execute]
    Execute -->|Error or uncertainty| Error[Failure handling or reconciliation]
    Execute --> Response[Grounded response generation]
    Read --> Response
    Rejected --> Response
    Expired --> Response
    Error --> Response
    Response --> Stream[Stream text and structured events]
```

## Diagram 8 — Booking Workflow

```mermaid
flowchart TD
    Request[Natural language booking request] --> Extract[Resolve time, timezone and attendee]
    Extract --> Missing{Complete parameters}
    Missing -->|No| Clarify[Clarify missing information]
    Clarify --> Extract
    Missing -->|Yes| Types[Match actual event types]
    Types --> SelectType[Disambiguate and select event type]
    SelectType --> Slots[Retrieve live availability]
    Slots --> Available{Available options}
    Available -->|None| Alternatives[Explain conflict and ask for another range]
    Alternatives --> Extract
    Available -->|Found| Select[User selects slot]
    Select --> Prepare[Persist immutable pending action]
    Prepare --> Confirm{Human authorization}
    Confirm -->|Reject or expire| Stop[Record no execution]
    Confirm -->|Approve| Claim[Validate ownership, integrity, expiry and claim]
    Claim --> Recheck[Revalidate availability and event rules]
    Recheck -->|Conflict| Revise[Supersede and obtain new approval]
    Revise --> Slots
    Recheck -->|Valid| Create[POST bookings through CalClient]
    Create -->|Known rejection| Failure[Record failure and explain]
    Create -->|Uncertain| Unknown[UNKNOWN and reconcile; no retry]
    Create -->|Success| Verify[Retrieve created booking]
    Verify -->|Verified| Result[Grounded verified booking result]
    Verify -->|Cannot verify| Unknown
```

## Diagram 9 — List Events Workflow

```mermaid
flowchart TD
    Request[List request] --> Dates[Resolve range and timezone]
    Dates --> Clear{Unambiguous dates}
    Clear -->|No| Clarify[Clarify range]
    Clarify --> Dates
    Clear -->|Yes| Filters[Validate status filters]
    Filters --> Fetch[GET bookings with filters and bounded limit]
    Fetch --> Pages{More cursor pages}
    Pages -->|Yes| Next[Fetch nextCursor with same filters]
    Next --> Pages
    Pages -->|No| Sort[Deduplicate and sort by requested time]
    Sort --> Ground[Generate grounded response or valid empty state]
    Fetch -->|Error| Error[Explain unavailable or partial data]
```

Current API list version uses a single status per query and cursor pagination.
For multiple statuses, combine separate queries without fabricating completeness.
A partial page or failed query must be presented as partial results.

## Diagram 10 — Cancellation Workflow

```mermaid
flowchart TD
    Request[Cancellation request] --> Search[Search actual bookings via Booking Service]
    Search --> Matches{Match count}
    Matches -->|Zero| Clarify[Clarify search]
    Clarify --> Search
    Matches -->|Many| Select[Ask user to select target]
    Matches -->|One| Target[Validate selected UID and scope]
    Select --> Target
    Target --> Prepare[Persist cancellation action and reason]
    Prepare --> Confirm{Explicit confirmation}
    Confirm -->|Reject or expire| Stop[Record no execution]
    Confirm -->|Approve| Claim[Authorize and atomically claim]
    Claim --> Revalidate[Retrieve booking and revalidate status and scope]
    Revalidate -->|Changed| Changed[Supersede or report already cancelled]
    Revalidate -->|Valid| Cancel[POST booking UID cancel]
    Cancel --> Verify[Retrieve booking and verify final status]
    Cancel -->|Known error| Failure[Record failure]
    Cancel -->|Uncertain| Unknown[UNKNOWN and reconcile]
    Verify -->|Verified| Result[Grounded cancellation result]
    Verify -->|Unverified| Unknown
```

## Diagram 11 — Rescheduling Workflow

```mermaid
flowchart TD
    Request[Reschedule request] --> Original[Booking Service retrieves original booking]
    Original --> Resolve[Resolve ambiguity and new time]
    Resolve --> Availability[Availability Service with bookingUidToReschedule]
    Availability --> Select[User selects valid new slot]
    Select --> Prepare[Persist original UID and new slot in immutable action]
    Prepare --> Confirm{Human confirmation}
    Confirm -->|Reject or expire| Stop[Record no execution]
    Confirm -->|Modify| Resolve
    Confirm -->|Approve| Claim[Authorize and claim]
    Claim --> Revalidate[Revalidate original state and live availability]
    Revalidate -->|Changed or conflict| Revise[Supersede and seek new confirmation]
    Revise --> Resolve
    Revalidate -->|Valid| Move[POST booking UID reschedule]
    Move --> Verify[Verify returned booking and reschedule linkage]
    Move -->|Known error| Failure[Record failure]
    Move -->|Uncertain| Unknown[UNKNOWN and reconcile]
    Verify -->|Verified| Result[Grounded reschedule result]
    Verify -->|Unverified| Unknown
```

Rescheduling always uses the dedicated endpoint, never cancellation plus creation.
Track a replacement UID returned by Cal.com and its reschedule linkage rather than
assuming the original UID remains current. Cal.com's host approval status is
distinct from CalPilot's mandatory human authorization.

## Diagram 12 — Action State Machine

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CONFIRMED: Valid explicit authorization
    PENDING --> REJECTED: User rejects
    PENDING --> EXPIRED: Deadline reached
    PENDING --> SUPERSEDED: Payload modified
    CONFIRMED --> EXPIRED: Deadline reached before claim
    CONFIRMED --> SUPERSEDED: Facts changed before execution
    CONFIRMED --> EXECUTING: PostgreSQL atomic claim
    EXECUTING --> SUCCEEDED: Verified external result
    EXECUTING --> FAILED: Definitive nonexecution or rejection
    EXECUTING --> UNKNOWN: Timeout or stale worker after restart
    UNKNOWN --> RECONCILING: Inspect durable evidence and provider
    RECONCILING --> SUCCEEDED: Unique success verified
    RECONCILING --> FAILED: Definitive failure verified
    RECONCILING --> UNKNOWN: Evidence remains inconclusive
    REJECTED --> [*]
    EXPIRED --> [*]
    SUPERSEDED --> [*]
    SUCCEEDED --> [*]
    FAILED --> [*]
```

After restart, recover PENDING/CONFIRMED deadlines and find stale EXECUTING attempts
using durable timestamps and worker ownership. A stale attempt transitions to
UNKNOWN for reconciliation; it must not be reclaimed for automatic dispatch.
Persist dispatch intent before making the network request. A reconciliation lease
prevents concurrent investigators, but PostgreSQL remains authoritative. A
confirmed conflict before dispatch records definitive nonexecution; changed
payloads always create a new action with new consent.

## Diagram 13 — SSE Sequence Diagram

```mermaid
sequenceDiagram
    participant React
    participant API as FastAPI
    participant Graph as LangGraph
    participant Service as Business services
    participant Cal as External API
    React->>API: Submit message with session and request ID
    API->>Graph: Start or resume workflow
    Graph-->>API: status event
    API-->>React: JSON status event
    Graph->>Service: Read scheduling facts
    Service->>Cal: GET data
    Cal-->>Service: Actual data
    Service-->>Graph: Typed result
    Graph-->>API: Actual typed response and tool execution events
    API-->>React: Structured results and response events
    Graph-->>API: Persisted action confirmation request
    API-->>React: confirmation_required event
    React->>API: Confirm action ID and payload identity
    API->>Service: Action Controller validates and claims
    Service->>Cal: Authorized mutation
    Note over React,Cal: HTTP stream may disconnect and mutation is not undone
    Cal-->>Service: Result or uncertain timeout
    Service-->>API: Durable outcome recorded
    React->>API: Reconnect or query durable operation status
    API-->>React: Final structured outcome and response
```

Implemented envelopes contain event_id, request_id, session_id, type, timestamp
and typed data. Actual types include message_start, status_update, tool_start,
tool_end, booking_list, slot_options, confirmation_required, action_result,
recovery_required, response, error and done, with advanced plan/summary/ranking
and sanitized metrics events. There are no text_delta or fabricated token events.
SSE is server-to-client; chat and confirmation use validated same-origin requests.

Business outcomes persist independently of the stream. Reload retrieves durable
history; Last-Event-ID replay is not implemented. Disconnect does not undo or
silently repeat an admitted mutation. UNKNOWN blocks dependent writes and uses
read-only reconciliation, never automatic redispatch.

## Diagram 14 — Live Mode and Mock Mode

```mermaid
flowchart TD
    Session[Mode fixed at session creation] --> Common[Common Agent and deterministic workflows]
    Common --> Safety[Shared validation and Action Controller]
    Safety --> Mode{Server selected providers}
    Mode -->|Live| Live[CalClient and OpenAI adapter]
    Mode -->|Mock| Mock[Redis-persisted synthetic scheduler and deterministic LLM]
    Live --> External[HTTPS external APIs]
    Mock --> Isolated[Isolated mock data; no external calls]
    Common --> Durable[PostgreSQL mode and session scoped records]
    Common --> Runtime[Redis mode and session scoped state]
```

Mock Mode uses the same confirmation policies and workflows. Provider selection is
server controlled, not supplied as a tool argument. Isolate fixtures by session;
CI defaults to mock providers and never receives external credentials. The Phase 0
verification command is an explicit developer diagnostic: it reads Cal.com when a
key is provided, independently of the application's APP_MODE setting.

## Diagram 15 — Multi-intent Workflow (P1)

```mermaid
flowchart TD
    Request[Multi-intent message] --> Split[Decompose into typed tasks]
    Split --> Validate[Validate dependencies and detect cycles]
    Validate -->|Unclear| Clarify[Clarify task meaning or order]
    Clarify --> Split
    Validate -->|Valid| Queue[Execute tasks sequentially]
    Queue --> Kind{Read or mutation}
    Kind -->|Read| Read[Read workflow]
    Kind -->|Mutation| Confirm[Individual immutable action and human confirmation]
    Confirm -->|Approved| Write[Authorized mutation workflow]
    Confirm -->|Rejected or expired| Skip[Record skipped task]
    Read --> Record[Record task outcome]
    Write --> Record
    Write -->|Failed or unknown| Failure[Block dependent tasks; preserve completed work]
    Failure --> Record
    Skip --> Record
    Record --> More{Independent tasks remaining}
    More -->|Yes| Queue
    More -->|No| Aggregate[Aggregate success, partial success and unresolved tasks]
```

Multi-intent is P1 and starts only after P0 gates. There is no implicit batch
consent and no automatic compensating mutation. Each dependent task must wait for
a known successful prerequisite.

## Diagram 16 — CI Pipeline

```mermaid
flowchart TD
    Trigger[GitHub push or pull request] --> Current[Phase 0 locked uv installation]
    Current --> Python[Ruff lint and format; mypy; offline Pytest and respx]
    Current --> Docs[Markdown, architecture links and secret policy checks]
    Python --> Gate[Current quality gate]
    Docs --> Gate
    Trigger -.-> Future[Planned later phase CI expansion]
    Future -.-> Back[Backend unit and service contract tests]
    Future -.-> Front[ESLint, Prettier, Vitest and React Testing Library]
    Future -.-> DB[PostgreSQL and Redis integration tests]
    Future -.-> Mock[Mock provider workflows and Agent evaluations]
    Future -.-> Build[Docker and frontend build verification; Playwright]
    Back -.-> Final[Future final quality gate]
    Front -.-> Final
    DB -.-> Final
    Mock -.-> Final
    Build -.-> Final
```

Only the solid Phase 0 branch is configured now. CI never uses real provider keys
or performs live scheduling mutations. Full-stack dependencies must be resolved
and tested at the phase that introduces them; diagram presence does not establish
library compatibility. [Verification records](../development/phase0-report.md)
state exactly which checks were actually executed, including Mermaid status.

## Phase 5 browser extension

The React/Nginx workspace now wraps the shared conversation, confirmation and recovery
services with typed REST/SSE transport, local browser security and explicitly scoped
shared Mock scheduling. Existing architecture diagrams and authorization invariants
are preserved. See [web application](web-application.md) for actual contracts and
[Phase 5 results](../development/phase5-report.md) for verification status.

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
shortfalls and pending owner-controlled verification. Phase 8 delivery status is
recorded in the [final verification](../delivery/final-verification.md).
