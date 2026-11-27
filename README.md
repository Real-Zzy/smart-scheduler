# CalPilot — Conversational Scheduling Assistant

CalPilot helps a busy founder manage a Cal.com account through natural language.
This five-day backend engineering challenge targets booking, listing, cancellation
and rescheduling, with multi-turn context and explicit authorization for every
scheduling mutation.

**Current status: Phase 2 ACCEPTED.** Phases 0 and 1 remain accepted. The owner
completed the live lifecycle with three separate explicit human approvals.
The typed Cal.com adapter, deterministic scheduling services, session-isolated
Redis mock scheduler and durable mutation boundary are implemented. Mock workflows
use the same authorization boundary as live workflows. Live GET profile, event
types, bookings and slots passed through the production adapter. Owner-supplied
live evidence additionally verifies creation, detail retrieval, rescheduling to a
replacement UID and final cancellation. All eight required endpoint contracts
have been exercised against the real provider across those runs.

See the [Phase 2 report](docs/development/phase2-report.md) for actual checks,
limits and the resolved live gate. OpenAI, production Agent workflows,
confirmation HTTP endpoints, frontend and SSE remain unimplemented. Phase 3 has
not started. Remote CI and diagram visual rendering remain unverified.

## Architecture and approved stack

A Python modular monolith combines FastAPI, a single LangGraph Agent and
deterministic business workflows. Read services query scheduling facts; every
mutation passes through an Action Controller with human authorization and a
durable PostgreSQL execution claim. A shared CalClient will own Cal.com HTTP.
Cal.com owns scheduling truth, PostgreSQL owns durable application operations, and
Redis owns checkpoints, runtime coordination and caches.

The [canonical architecture](docs/architecture/system-architecture.md) contains all
sixteen target diagrams. See [requirements](docs/development/requirements.md) for
the frozen scope and stack, and [ADRs](docs/adr/0001-modular-monolith.md) for decisions.

| Area | Approved target technologies |
| --- | --- |
| Web | React, TypeScript, Vite, Tailwind CSS, shadcn/ui, Nginx |
| Backend | Python, FastAPI, Pydantic/Settings, HTTPX AsyncClient, SQLAlchemy 2.0, Alembic, PostgreSQL, Redis |
| Agent | OpenAI, LangChain, LangGraph, structured output, tool calling, AsyncRedisSaver; single Agent |
| Transport | REST, SSE, versioned structured JSON events |
| Quality | Pytest, respx, mypy, Ruff, Vitest, React Testing Library, ESLint, Prettier, Playwright, Agent evaluations |
| Observability | Structured Python logging and optional LangSmith |
| Engineering | Docker Compose, GitHub Actions, uv, npm, Makefile, pre-commit, Conventional Commits, ADRs and Mermaid |

The unchanged root lockfile resolves the backend and checkpoint dependencies on
Python 3.13. Redis JSON/Search and AsyncRedisSaver compatibility are verified by
real integration and container recovery checks. No frontend or OpenAI SDK is installed.

## Repository structure

```text
smart-scheduler/
├── .github/                 # Phase 0 CI and pull request template
├── docs/
│   ├── architecture/        # Canonical target design and sixteen diagrams
│   ├── api/                 # Official API contracts and verification records
│   ├── adr/                 # Eight accepted architecture decisions
│   └── development/         # Requirements, roadmap, tooling and completion report
├── backend/
│   ├── app/                 # API, configuration, domain, repositories and runtime
│   ├── migrations/          # Alembic schema and durable action guard
│   └── tests/               # Offline units and real-service integrations
├── compose.yml              # Three-service development deployment
├── compose.test.yml         # Separate disposable test infrastructure
├── scripts/                 # Read-only API verifier, health and repository checks
├── tests/                   # Offline mocked HTTP tests
├── AGENTS.md                # Persistent engineering constraints
├── Makefile
├── pyproject.toml           # Current tooling and Python dependencies
└── uv.lock                  # Actually resolved dependency versions and hashes
```

The frontend is deferred to Phase 5. There is one root dependency manifest and
lockfile; backend imports work through PYTHONPATH=backend locally and in the image.

## Current setup

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), Git and Make.
Python 3.13 is selected for a supported stable interpreter with tested Phase 0
compatibility; uv can provision it if necessary. From the repository root:

```sh
uv python install 3.13
make install
make check
```

The lockfile is included as an artifact of real dependency resolution; use
`uv sync --locked` and `uv run --locked` to avoid implicit dependency updates.
Optional hook installation: `make hooks`. See
[tooling and operations](docs/development/tooling.md) for verified versions,
configuration precedence and migration/test isolation.

## Backend and infrastructure commands

Set POSTGRES_PASSWORD in your ignored local environment before development startup;
this must match PostgreSQL's existing volume credentials. Do not overwrite `.env`
or reset volumes. Mock Mode needs no Cal.com/OpenAI credentials.

```sh
make compose-check
make up                  # Build, wait for databases, migrate, then start backend
make health              # Local liveness and readiness
make migrate             # Explicit serialized upgrade to head, if needed
make down                # Stop services; retain persistent volumes
```

Only backend localhost:8000 is published in Phase 1. PostgreSQL and Redis remain
private. GET /api/v1/health/live checks the process; GET /api/v1/health/ready probes
PostgreSQL, Redis and checkpoint JSON/Search capabilities with bounded timeouts.
No scheduling or conversation-management HTTP endpoints exist.

For isolated real-service tests (never the owner database):

```sh
make integration-up
make test-integration
make integration-down
```

The test Compose project ignores `.env` and uses disposable storage plus dedicated
localhost ports 55432/56379. Tests create a uniquely named test database, exercise
migration upgrade/repeat/downgrade/re-upgrade and clean up only that database.
`make check` stays offline. `make serve` runs Uvicorn locally; infrastructure must
already be reachable using explicit host settings. `make infra-up` starts private
Compose databases only; use `make up` for a working container-hostname environment.

## Cal.com API key preparation

Create an owner API key in Cal.com Settings > Security. Prefer a dedicated test
account and ordinary event type. Keep the key in your shell environment or copy
`.env.example` to `.env` only if `.env` does not already exist:

```sh
test -e .env || cp .env.example .env
```

Edit `.env` locally and set CAL_API_KEY. Never paste credentials into reports,
commit them, or put them in frontend configuration. Environment values override
`.env`. No OpenAI key is needed for Phase 0. The future application defaults to
Mock Mode; `make verify-api` is an explicit live **read-only** diagnostic.

```sh
make verify-api
# Alternatively, select another ignored local environment file:
uv run --locked python scripts/verify_cal_api.py --env-file /path/to/private/.env
```

The utility checks account profile, event types, bookings, available slots for a
discovered event type and a booking detail when a real UID exists. It does not
create, cancel or reschedule bookings, and it never retries. Outputs are sanitized.
Exit 0 means applicable checks succeeded, 1 means a failed check, and 2 means a
blocked prerequisite/configuration. No booking UID on an empty account is recorded
as NOT_TESTED without inventing one. Missing event types block slot verification.

API versions differ by endpoint; current booking listing uses cursor pagination.
Consult the [API reference](docs/api/cal-api-reference.md) and
[verification report](docs/api/cal-api-verification.md) before integration.

## Quality and diagnostic commands

| Command | Current behavior |
| --- | --- |
| make install | Install locked backend and tooling dependencies |
| make check | Lint, format check, mypy, offline tests, Markdown and repository checks |
| make test | Run offline Pytest/respx tests |
| make lint / make format | Ruff lint / apply Python formatting |
| make typecheck | Strict mypy for scripts |
| make markdown | Markdown quality checks |
| make repository-check | Check doc links, architecture inventory and high-confidence secret patterns |
| make verify-api | Explicit live GET-only API checks; requires local key |
| make hooks | Install optional pre-commit hooks |

## Scheduling providers and authorization

`Resources.scheduling.for_session(session_id)` centrally selects the provider from
APP_MODE. Mock Mode creates no HTTP client and stores synthetic scheduler state
under `calpilot:mock:scheduler:<session-UUID>` in the existing Redis instance.
It supplies weekday UTC 09:00–17:00 slots relative to an injectable clock, multiple
durations, atomic conflict checks and replacement UIDs on reschedule. State persists
across provider instances; its explicit reset affects only that mock session.

Live Mode uses a shared host-pinned HTTPX client and the documented operation-specific
versions. Safe GET retries are bounded; mutations are never automatically replayed.
No API error silently falls back to mock data. Booking listing deduplicates bounded
cursor pages and reports incomplete results; interval overlap is half-open. Some
explicit status filters have provider time anchors, so arbitrary-window overlap
cannot be claimed complete for those filters. See the [API reference](docs/api/cal-api-reference.md).

Prepare a typed create/cancel/reschedule request through a session-bound
`SchedulingServices.mutations` instance. Preparation persists an immutable pending
action. Trusted human authorization confirms that exact action. Execution requires
the approved durable record and commits the PostgreSQL claim before fresh validation
and provider dispatch. Redis locks or a `confirmed` boolean cannot authorize a write.
Uncertain results remain UNKNOWN and cannot be blindly retried. No public scheduling
mutation endpoints exist. The supported initial scope is ordinary individual,
non-recurring/non-seated events; unsupported constraints fail safely.

## Owner-run live lifecycle verification

The owner completed the controlled lifecycle; the test booking was verified
cancelled. This update records that evidence without rerunning live mutations.
Future conversational context must follow the latest verified booking UID after
rescheduling. Any future independently authorized diagnostic must select a valid
ordinary event type, an attendee name and email controlled by the owner, a
supported duration and timezone. Cal.com may send notifications. Configure
a local PostgreSQL password, ensure services/migrations are ready with `make up`,
and run from a real interactive terminal after replacing every uppercase placeholder:

```sh
make smoke-cal-lifecycle ARGS='--mutate --event-type-id APPROVED_EVENT_TYPE_ID --attendee-name "OWNER APPROVED TEST NAME" --attendee-email OWNER_CONTROLLED_EMAIL --timezone America/New_York --duration 30'
```

The Cal-only diagnostic validates PostgreSQL and Cal.com credentials without
requiring an unused OpenAI key. Normal application Live Mode settings retain their
existing credential validation. The command lists actual slots, prepares the exact
operation and requires `CONFIRM <action-id>` separately for creation, rescheduling
and cancellation. Piped approval is rejected. It follows a verified replacement
UID and retrieves the final status. On uncertainty or failure, it stops, reports
possible remaining bookings and performs no hidden cleanup. Never commit operator
previews, real attendee data or credentials. The original `make verify-api` remains
GET-only; the new smoke command is excluded from `make check` and CI.

`make test-scheduling` runs mocked external-contract/time/service tests. The existing
`make test-integration` includes real PostgreSQL/Redis safety and mock lifecycle
checks. Full policies and remaining limits are in [tooling](docs/development/tooling.md).

## Roadmap and limitations

The [roadmap](docs/development/roadmap.md) covers Phase 0 initialization, Phase 1
backend/data foundations, Phase 2 providers, Phase 3 core Agent workflows, Phase 4
reliability, Phase 5 React/SSE, Phase 6 P1 enhancements, Phase 7 expanded tests/CI,
and Phase 8 final delivery and demo video. Basic mutation safety is required before
the first Agent write in Phase 3; Phase 4 strengthens existing protection.

The [Phase 0 report](docs/development/phase0-report.md) records accepted initial
verification; the [Phase 1 report](docs/development/phase1-report.md) records accepted
infrastructure evidence. The [Phase 2 report](docs/development/phase2-report.md) records
current commands, results and remaining acceptance gates. No remote CI success or live
API behavior is implied by local mocked tests. The current verifier reads a bounded
first booking page; it is not the production CalClient or a complete schema validator.

## Security and contribution notes

Never commit `.env`, keys, personal API responses, database exports or private logs.
Use ignored local configuration; leave secret placeholders empty in `.env.example`.
The local token-pattern check supplements human review and is not a comprehensive
secret detector. The product will bind only the frontend to localhost because it
has no login/registration. A stream disconnect cannot undo a scheduling mutation;
uncertain writes need reconciliation rather than blind retry.

All authored content and product UI must be English. Preserve multilingual user
messages and external data. Follow [AGENTS.md](AGENTS.md), use Conventional Commits
such as `docs(api): record endpoint versions`, and do not publish, push or choose a
license without owner approval.
