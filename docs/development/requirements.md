# Product Requirements

## Assignment and current scope

CalPilot is a five-day backend engineering challenge: help a busy founder manage a
Cal.com account through an interactive conversational assistant. Python is
mandatory. Final delivery requires a professional GitHub repository, setup and
execution README, working chatbot and short demonstration video. Phase 0 is accepted. Phase 1 implements the backend/data foundation and is accepted with real
infrastructure, image and persistence evidence. Phase 2 now supplies deterministic scheduling services and mock/live provider
adapters and is accepted following the owner-approved live lifecycle and local checks. Phase 3 adds the conversational Agent and CLI; Phase 5 implements the web UI. Phase 6 implements bounded planning, deterministic daily briefings and explainable slot ranking. See
[current delivery status](phase8-report.md). Phase 4 supplies scoped recovery and read-only
reconciliation; Phase 5 adds the React workspace, public local REST/confirmation transport and SSE;
see the [web architecture](../architecture/web-application.md) for boundaries.

## Priorities

| Priority | Required capabilities |
| --- | --- |
| P0 | Book, list, cancel and reschedule events; multi-turn conversation; contextual entity resolution; tool calling and structured output; mandatory human authorization for every mutation; React web UI; SSE; natural-language time and timezone resolution; error handling; PostgreSQL and Redis state; conflict detection and basic idempotency; mock/live providers; Docker Compose; basic CI and core tests |
| P1 | Multi-intent processing; daily summary; smart slot recommendation; advanced idempotency; recovery and reconciliation; structured logging; LangSmith; developer mode; comprehensive tests; Agent evaluation; persistent conversation management; structured UI components; multiple attendees where supported; complete CI gates |
| P2 | Preferences; contact memory; advanced natural-language search; calendar visualization; cloud deployment |

Complete P0 before optional enhancements. Minimal durable conversation state and
safe UNKNOWN handling are required for P0 safety; P1 deepens management, recovery
and reconciliation rather than postponing essential safeguards.

## Functional acceptance criteria

| Capability | Acceptance gate in the implemented application |
| --- | --- |
| Booking | Gather required attendee, event type, time and timezone; retrieve actual slots; confirm immutable action; revalidate and create; verify and display grounded result |
| Listing | Resolve date range; paginate and filter actual bookings; sort; report empty and partial results honestly |
| Cancellation | Resolve actual target; clarify ambiguous matches; confirm; retrieve again; cancel and verify |
| Rescheduling | Resolve original booking and new slot; confirm; revalidate; use dedicated reschedule endpoint; verify returned UID and linkage |
| Conversation | Maintain session context across turns; clarify missing data; never trust invented IDs or silently select ambiguous targets |
| UI and transport | English workspace; structured cards and explicit approval; typed versioned SSE; recover durable outcome after disconnect |
| Modes and state | Server-selected isolated providers; common workflows; durable PostgreSQL operation records; Redis runtime state |

## Non-functional and security requirements

- Maintainable typed Python modules, async shared HTTPX adapter, explicit timeouts,
  reproducible locked dependencies and deterministic offline tests.
- Explicit user confirmation for every scheduling mutation, session/mode ownership,
  expiry, integrity checks and PostgreSQL atomic execution claims.
- Treat a timeout after dispatch as uncertain. Never automatically retry uncertain
  writes or infer failure from missing response. Expose unresolved outcomes.
- No credentials in frontend, source control, prompts, traces or logs. Redact
  personal data; apply retention limits and correlate requests using safe IDs.
- Validate all external data and tool parameters. Use IANA timezone semantics,
  UTC instants, and clarification for DST ambiguity. Advisory caches cannot
  authorize mutations. Availability may still change after revalidation.
- Isolate sessions without implementing login/registration. Localhost deployment
  is a security boundary; origin checks, CSRF protection for mutations and opaque
  session capabilities must be designed in Phase 1. CORS is not authorization.
- English-only authored repository and UI; preserve multilingual user/external data.
- Health/readiness checks and actionable errors; no numeric latency, availability
  or coverage promises without a measured baseline.

## Frozen stack

Frontend: React, TypeScript, Vite, Tailwind CSS, shadcn/ui, Nginx, Vitest, React
Testing Library, ESLint and Prettier. Backend: Python, FastAPI, Pydantic, Pydantic
Settings, HTTPX AsyncClient, SQLAlchemy 2.0, Alembic, PostgreSQL and Redis.
Agent: OpenAI, LangChain, LangGraph, structured output, tool calling and
AsyncRedisSaver; one Agent and deterministic workflows with human authorization.
Transport: REST, SSE and structured JSON events. Quality: Pytest, respx, mypy,
Ruff, Playwright, structured Python logging, LangSmith and custom evaluation data.
Engineering: Docker Compose, GitHub Actions, uv, npm, Makefile, Conventional
Commits, pre-commit, ADRs, Mermaid and AGENTS.md. Resolve compatible supported
versions when each component is introduced, not by installing the whole roadmap.

## Phase 0 acceptance and exclusions

Phase 0 produces repository foundations, requirements, roadmap, sixteen target
diagrams, eight ADRs, current official API documentation review, a safe read-only
verification script, offline tests, minimal locked tooling, basic CI and honest
verification records. Account access is necessary for full live verification.

Do not implement production endpoints, database schema/migrations, checkpoint
integration, CalClient, OpenAI, Agent workflows, React components, SSE, full Compose,
Action Controller, multi-intent, summaries, slot ranking, production observability
or deployment during Phase 0. Do not add empty service placeholders.

Out of scope for the approved application: multi-agent architecture, microservices,
RAG, vector databases, Kubernetes, Kafka, RabbitMQ, login/registration and a local
booking database competing with Cal.com. No license selection or publication
without owner authorization.

## Known constraints

Five-day delivery requires P0 prioritization. API versions differ by endpoint;
account plans, event rules, permissions, connected calendars and available event
types affect behavior. Local idempotency cannot establish external exactly-once
execution. Redis saver/image compatibility is verified by the accepted real-service checks;
future dependency changes require renewed verification.
Missing credentials block account experiments, and mutation experiments always
require separate explicit approval. See [verification](../api/cal-api-verification.md).


## Owner-authorized event type editing

After Phase 8 feedback, the owner authorized editing four settings of owned ordinary
individual Cal.com types: name, description, default duration and allowed durations.
Require a fresh before/after preview and independent explicit confirmation. Preserve
Action Controller, ownership, mode, session, immutable payload, expiry and non-retry
guards. Mock tests must cover rejected/stale/expired/uncertain operations and isolation.
Available types and durations must be shown when none matches a requested duration;
never silently reduce the requested meeting length. See the
[verification report](event-type-editing-report.md).


## Owner-authorized event type creation

The panel also supports creation with name, description, slug, default duration and
allowed durations. The simplified creation form initially shows Title, automatically
suggested editable Booking URL and Duration. Optional Description and multiple-duration
settings are under Advanced settings; single-duration mode derives its only allowed
choice from Duration. Require a complete preview and independent explicit confirmation,
including mode/session/hash/expiry binding and a fresh verification read. Never create
a type automatically to satisfy a booking request, retry an uncertain create, adopt
a matching existing type as proof or book a meeting without a separate approval.
Display the full returned catalog count with correct plurality and equal sidebar
action widths. See [verification](event-type-creation-report.md).

## Owner-authorized read-only working hours

Expose the account's default provider working-hours schedule, timezone, all seven
weekdays, multiple intervals and returned date overrides. No editing is authorized.
Use fresh scoped reads and fail closed on identity/mode mismatches. Never substitute
summary defaults when provider hours are absent or unavailable, and distinguish
working-hour rules from verified availability and event-specific schedules. Opening
the view must not create a conversation or operation. See
[verification](working-hours-report.md).

## Owner-authorized empty-slot diagnosis

After empty book/reschedule availability, explain verified window-length constraints,
actual event-type working hours and known booking overlaps through read-only checks.
Exclude the original rescheduled booking, cancelled/rejected and superseded originals.
List multiple verified findings together; retain unknown/partial checks and never infer
an exact cause merely from empty slots. Do not treat a partial-window overlap as a
fully blocked window, default hours as actual binding or diagnostics as authorization.
See [verification](availability-diagnostics-report.md).
