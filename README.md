# CalPilot — Conversational Scheduling Workspace

CalPilot helps a busy founder book, list, reschedule and cancel Cal.com meetings
through conversation. A Python Agent handles language; deterministic workflows
validate scheduling facts and require your approval before every change.

![CalPilot Mock scheduling workspace](docs/delivery/images/workspace-current.png)

**Local delivery preparation passes; final submission is pending owner checks.** Local
Mock and synthetic OpenAI workflows pass. Current-version Live browser acceptance,
remote CI for the release commit and an actual demo recording remain pending.
See the [final verification record](docs/delivery/final-verification.md) and
[submission checklist](docs/delivery/submission-checklist.md).

Current acceptance fixes add direct homepage input, one current approval preview,
fresh context-based booking checks, idle-expiry recovery and an agenda date picker.
See the [owner-feedback verification](docs/development/phase8-feedback-report.md)
and [second review corrections](docs/development/phase8-review2-report.md).
The later owner-authorized [event-type editor](docs/development/event-type-editing-report.md)
also lists available types when a requested duration has no compatible match.
The subsequent [creation extension](docs/development/event-type-creation-report.md)
adds New event type and the view N event type(s) sidebar entry.

## What it does

- Four scheduling workflows with missing-information clarification and contextual references.
- Owned ordinary event-type editing with a before/after preview and separate explicit save.
- New event types with five-field previews, independent creation approval and a total-count entry.
- [Read-only working hours](docs/development/working-hours-report.md) with weekdays, timezone and date overrides.
- [Empty-slot diagnosis](docs/development/availability-diagnostics-report.md) with verified working-hour, booking-overlap and window-length findings.
- Actual slot selection, complete confirmation previews and independent approval for each change.
- Persistent conversations, booking cards, today's agenda and incremental SSE execution events.
- Sequential multi-intent plans, daily summaries and explainable ranking of available slots.
- Explicit additional guests, conservative UNKNOWN handling and read-only reconciliation.
- Developer Mode with observed events/timings and optional allowlisted LangSmith metadata.

CalPilot manages **Cal.com bookings and supported event-type settings**, not every
event on an external calendar.
SSE streams execution progress and structured results; it is not LLM token streaming.

## Quickstart — no API keys

Prerequisites: Git, Make, Docker Engine/Desktop with Docker Compose. Docker supplies
Python, Node and all runtime dependencies. Registry access is needed for first builds.
Use a fresh clone and an available localhost port 3000:

```sh
git clone https://github.com/Real-Zzy/smart-scheduler.git
cd smart-scheduler
# Synthetic local-only database password; keep the same value across restarts.
export POSTGRES_PASSWORD=local-mock-only
export APP_MODE=mock
make up
# Open http://localhost:3000
make down
```

`make up` builds both images and waits for all four services to become healthy.
`make down` retains database and Redis volumes. For an existing installation, preserve
its ignored .env and use its existing database password; do not replace volume credentials.
No Cal.com, OpenAI or LangSmith key is required in Mock Mode. Only the frontend is
published on loopback; backend, PostgreSQL and Redis remain private.

Port 3000 occupied, or want a separate synthetic reviewer environment? Use the
[verified isolated setup](docs/delivery/final-verification.md#reviewer-reproduction)
on port 13000. It uses Compose 2.24.4+ and separate review volumes, without your .env.
Do not stop unrelated services, delete volumes or expose this unauthenticated local
application to the internet.

Mock language understanding is a **deterministic supported-phrase implementation**,
not a general-purpose model. Mock availability is synthetic UTC weekday 09:00–17:00.
Use the examples below; unsupported phrasing can require clarification.

## Try a conversation

Use the visible candidate buttons and review each resulting preview. These prompts
are supported in a fresh Mock conversation:

```text
Book a 30 minute meeting next Monday afternoon in UTC
name is Synthetic Founder, founder@example.com
```

Select an offered slot, then click **Confirm booking**. Continue:

```text
List my meetings next week
Move it one hour later
```

Review and click **Confirm reschedule**, then:

```text
Actually, cancel it
```

Click **Confirm cancellation**. Each confirmation authorizes only its displayed action.
For advanced examples, try `Summarize my schedule next Monday in UTC`, or book two
separate meetings with independently reviewed previews. The
[3–5 minute demo script](docs/delivery/demo-script.md) includes exact prompts and recovery.
**Recording status: PENDING_OWNER_ACTION; no demo video is claimed yet.**

## Live Mode — owner-operated

Confirmed Live operations modify real scheduling records and may send provider
notifications. Paid inference and each live mutation require separate owner approval.
The current Live browser lifecycle is **PENDING_OWNER_ACTION**; historical Cal.com
verification does not establish that newer end-to-end browser path.

For a fresh configuration only, copy .env.example to ignored .env. For an existing
installation, edit its configuration privately without overwriting it. Set:

```dotenv
APP_MODE=live
POSTGRES_PASSWORD=YOUR_EXISTING_DATABASE_PASSWORD
CAL_API_KEY=YOUR_PRIVATE_CAL_COM_KEY
OPENAI_API_KEY=YOUR_PRIVATE_OPENAI_KEY
OPENAI_MODEL=gpt-5.4-mini
DEFAULT_TIMEZONE=America/New_York
LANGSMITH_TRACING=false
CALPILOT_SANITIZED_TRACING=false
```

Use the configured model without fallback. Choose an ordinary supported event type
with a 30-minute duration and future availability; advanced payment, recurrence, seats
and custom-field variants may be unsupported. The service selects only actual event
types and asks for clarification when selection is ambiguous. Use an IANA timezone;
review timezone and participant details in every preview.

Follow the [exact Live startup and acceptance procedure](docs/delivery/final-verification.md#owner-operated-live-browser-acceptance).
It explicitly recreates backend/frontend containers after configuration changes.
Changing a shell variable or using `docker compose start` alone does not change an
existing container's environment. Finish active operations before switching modes;
start a new conversation and check the Live presentation and provider connectivity.

If a mutation becomes UNKNOWN, stop writes. Reload authoritative history and use the
read-only status/reconciliation controls; never blindly repeat the operation.

## Architecture and technology

```mermaid
flowchart LR
    B[Browser on localhost:3000] --> N[Nginx: React and REST/SSE proxy]
    N --> A[FastAPI and one LangGraph Agent]
    A --> R[Read services and deterministic resolvers]
    A --> H[Immutable preview and explicit human approval]
    H --> C[Action Controller and atomic claim]
    A --> P[(PostgreSQL: durable operations)]
    A --> S[(Redis: checkpoints and coordination)]
    R --> X[Selected Mock or Cal.com provider]
    C --> X
```

Python 3.13, FastAPI, Pydantic, HTTPX, SQLAlchemy/Alembic, PostgreSQL and Redis form
one modular monolith. LangChain/OpenAI provides typed language interpretation;
LangGraph coordinates deterministic workflows. React, TypeScript, Vite, Tailwind CSS,
Radix UI and Nginx provide the workspace. Dependencies are locked with uv and npm.

The model proposes intent and parameters; it cannot authorize writes. Immutable
payload/session/mode/expiry checks bind confirmation to the current action. A durable
PostgreSQL claim commits before fresh provider validation and dispatch. Cached slots
cannot authorize a booking. Uncertain external results remain UNKNOWN, and local
idempotency is not a promise of exactly-once external execution. Rescheduling follows
the latest verified replacement UID.

Detailed documentation:
[system architecture](docs/architecture/system-architecture.md),
[Agent implementation](docs/architecture/agent-implementation.md),
[reliability and recovery](docs/architecture/reliability-and-recovery.md),
[web application](docs/architecture/web-application.md),
[advanced features](docs/architecture/advanced-agent-features.md),
[evaluation and observability](docs/architecture/evaluation-and-observability.md),
[ADRs](docs/adr/0001-modular-monolith.md).
The canonical diagrams distinguish target design/history from current runtime behavior.

## Verification and evaluation

| Evidence | Observed result |
| --- | --- |
| Earlier automated regression baseline | 481 passing: 278 backend offline, 140 infrastructure, 51 frontend, twelve browser scenarios |
| Latest empty-slot diagnosis checks | 301 offline, 145 infrastructure and 51 frontend tests; quality checks and production frontend build pass |
| Deterministic offline workflow evaluation | 50/50 |
| Real-model literal intent | 47/50, 94% |
| Required root parameters | 37/39, 94.87% |
| Ordered task decomposition | 8/8 |
| Indexed dependencies | 8/8 |
| Planned-task parameters | 6/8, 75% |
| Strict complete extraction cases | 44/50, 88% |

The earlier baseline reflects the [read-only working-hours update](docs/development/working-hours-report.md).
The latest [empty-slot diagnosis checks](docs/development/availability-diagnostics-report.md)
cover Mock graph/REST/SSE behavior; browser and container-image checks were not rerun
for this backend follow-up.
That earlier browser coverage combines nine initial passes and three unchanged targeted rerun
passes after local timeouts. Workflow-evaluation and real-model figures remain
historical on their recorded source; configuration workflows use typed form input
and have not undergone paid model verification.

These are observed local results, not production reliability guarantees. Extraction
case accuracy differs from end-to-end task completion. Six targeted workflows used
actual OpenAI inference with synthetic Mock scheduling; executed audits observed zero
unauthorized mutations and duplicate dispatches. The fifty-case dataset is small,
inspected and correlated; it is not an untouched holdout or a generalization claim.

The frozen extraction run predates the final application-only AM/PM guard. A separate
focused real-model check verifies that ambiguous `at 2` input clarifies even if the
model emits 14:00. The prompt/schema were unchanged; the full extraction was not repeated
on that final source. See [Phase 7.1 evidence](docs/development/phase7.1-report.md) and
[historical failures and reports](evals/README.md). Intent and planned-task parameters
remain limitations. No performance optimization or statistical significance is claimed.

Historical [Cal.com evidence](docs/api/cal-api-verification.md) covers all eight required
endpoint contracts and an owner-approved create/get/reschedule/cancel lifecycle with
three approvals and final cancellation. Live guest support, current Live browser
acceptance, actual LangSmith delivery and release-commit remote CI are not inferred
from that evidence.

## Development and CI

For local development, install uv, Python 3.13 and Node 22.22.2. From the root:

```sh
make install
make frontend-install
make check
make frontend-check
make integration-up
make test-integration
make eval-offline
make integration-down
```

The [isolated reviewer procedure](docs/delivery/final-verification.md#reviewer-reproduction)
provides full-stack browser checks. Never point automated tests at Live Mode or owner
databases. Default tests and CI use mocks and synthetic state, without paid inference,
real scheduling or tracing uploads. GitHub Actions defines quality, integration/offline
evaluation, image build, frontend and browser jobs; local results do not prove remote CI.
See the [owner commit/push procedure](docs/delivery/submission-checklist.md#commit-push-and-ci).

Optional sanitized LangSmith diagnostic and manual dashboard checks are documented
in [final verification](docs/delivery/final-verification.md#optional-langsmith-check).
Automatic conversation/prompt tracing remains disabled. No trace is sent by default.

## Repository map

| Path | Purpose |
| --- | --- |
| backend/app/ | Agent, API, typed services, providers, durable operations and runtime |
| backend/migrations/ | Frozen Alembic schema and action guard |
| backend/tests/, tests/ | Offline and isolated infrastructure suites |
| frontend/ | React workspace, locked tooling and browser tests |
| scripts/ | CLI, controlled diagnostics, evaluation and repository checks |
| evals/ | Frozen scenarios, sanitized results and preserved failure evidence |
| docs/architecture/, docs/adr/ | Architecture and decisions |
| docs/delivery/ | Capability matrix, owner checks, screenshots, demo and submission checklist |
| docs/development/ | Requirements, roadmap, tooling and historical phase reports |
| .github/ | Credential-independent CI and review template |

## Known boundaries

This is a local, single-user application with browser-bound workspaces, not public
authentication. Cookie loss can lose workspace access while audit records remain.
Plans are bounded and sequential; no automatic compensation or uncertain-write retry
exists. Guest calendars are not independently checked. Summaries can be partial;
apparent gaps are not verified availability. There is no contact memory, saved user
preference store, full calendar mirror, multi-Agent system or cloud deployment.
See the [final capability matrix and owner actions](docs/delivery/final-verification.md)
for exact verification boundaries and the [Phase 8 report](docs/development/phase8-report.md)
for delivery status.
