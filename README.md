# CalPilot — Conversational Scheduling Assistant

CalPilot helps a busy founder manage a Cal.com account through natural language.
This five-day backend engineering challenge targets booking, listing, cancellation
and rescheduling, with multi-turn context and explicit authorization for every
scheduling mutation.

**Current status: Phases 0–6 ACCEPTED; Phase 7.1 core model workflows pass; delivery remains conditional.** Phase 4 adds
conservative read-only reconciliation, fenced interrupted-turn recovery, checkpoint
restoration and shared explicit confirmation. All 180 offline tests and 77 isolated
PostgreSQL/Redis integration tests passed. The final image matched 53 packaged
source/configuration files and 65 locked runtime versions; its complete Mock CLI
lifecycle and controlled uncertain-result recovery passed. Three independent
approvals produced the final cancelled replacement booking. Test containers were
removed with acceptance volumes retained. No paid model call or live scheduling
mutation was executed during Phase 4.
Phase 2 owner-run live scheduling evidence remains valid.
The typed Cal.com adapter, deterministic scheduling services, session-isolated
Redis mock scheduler and durable mutation boundary are implemented. Mock workflows
use the same authorization boundary as live workflows. Live GET profile, event
types, bookings and slots passed through the production adapter. Owner-supplied
live evidence additionally verifies creation, detail retrieval, rescheduling to a
replacement UID and final cancellation. All eight required endpoint contracts
have been exercised against the real provider across those runs.

See the [Phase 2 report](docs/development/phase2-report.md) for actual checks,
limits and the resolved live gate. Public chat and
confirmation HTTP endpoints, the React workspace and SSE are now implemented in Phase 5. Phase 3
adds a shared conversational service, OpenAI/mock understanding and a terminal CLI;
see the [Phase 3 report](docs/development/phase3-report.md) for historical acceptance. Remote CI and diagram visual rendering remain unverified.

Phase 5 passed 182 offline backend tests, 81 real PostgreSQL/Redis tests, 16 frontend
unit tests and six deployed browser scenarios. Image/source, tracing privacy and
desktop/tablet/mobile visual checks passed. See the Phase 5 report below for limits.

## Web workspace quickstart

Use Docker Desktop/Compose and Node 22.22.2 for frontend development. Preserve your
existing ignored .env; configure POSTGRES_PASSWORD to match its existing database
volume and APP_MODE=mock. No Cal.com or OpenAI key is required in Mock Mode.

```sh
APP_MODE=mock make up
# Open http://localhost:3000
make down  # Retains all persistent volumes
```

The workspace includes conversation history, safe archive/rename, real provider
slot/booking cards, explicit per-operation approval, today's agenda and sanitized
execution events. Mock Mode clearly labels synthetic scheduling. Only the frontend
is published; REST and SSE use the same-origin Nginx proxy. This is a local single-user
application; do not expose it to the public internet. Clearing the browser cookie
retains audit records but loses that browser's workspace access.

```sh
make frontend-install  # npm ci; Node 22.22.2
make frontend-check   # Lint, formatting, types, unit tests, production build
make test-e2e          # Isolated Mock deployment required; never run against Live Mode
# Hot reload: docker compose -f compose.yml -f compose.dev.yml up --build -d --wait
make frontend-dev     # Open localhost:5173
```

Button approval is bound to the exact current server preview. Refreshing or selecting
a slot never approves a write. A disconnected stream does not cancel an admitted
operation: reload history before continuing, and reconcile UNKNOWN through reads.
Web conversations share an explicit Mock Workspace; legacy CLI sessions retain
session-isolated Mock bookings without destructive migration. Mode changes require
server configuration and restart; credentials are never edited in the browser.
See [web architecture](docs/architecture/web-application.md) and
[Phase 5 report](docs/development/phase5-report.md) for contracts and actual acceptance.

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

The root lockfile resolves the backend and checkpoint dependencies on
Python 3.13. Redis JSON/Search and AsyncRedisSaver compatibility are verified by
real integration and container recovery checks. Phase 3 adds LangChain/OpenAI
dependencies to the same lockfile. Frontend dependencies use frontend/package-lock.json.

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
├── compose.yml              # Four-service local deployment
├── compose.test.yml         # Separate disposable test infrastructure
├── scripts/                 # Read-only API verifier, health and repository checks
├── tests/                   # Offline mocked HTTP tests
├── AGENTS.md                # Persistent engineering constraints
├── Makefile
├── pyproject.toml           # Current tooling and Python dependencies
└── uv.lock                  # Actually resolved dependency versions and hashes
```

The frontend package has its own npm manifest/lockfile. There is one root Python manifest and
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

Only frontend localhost:3000 is published by default. Backend, PostgreSQL and Redis remain
private. GET /api/v1/health/live checks the process; GET /api/v1/health/ready probes
PostgreSQL, Redis and checkpoint JSON/Search capabilities with bounded timeouts.
Typed browser endpoints are documented in the [web architecture](docs/architecture/web-application.md).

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
Uncertain results remain UNKNOWN and cannot be blindly retried. Browser mutations use exact pending-action confirmation endpoints. The supported initial scope is ordinary individual,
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
secret detector. The product binds only the frontend to localhost because it
has no login/registration. A stream disconnect cannot undo a scheduling mutation;
uncertain writes need reconciliation rather than blind retry.

All authored content and product UI must be English. Preserve multilingual user
messages and external data. Follow [AGENTS.md](AGENTS.md), use Conventional Commits
such as `docs(api): record endpoint versions`, and do not publish, push or choose a
license without owner approval.

## Conversational Agent and terminal

Phase 3 adds one bounded Agent, typed native tool/intent extraction, deterministic
calendar/entity resolution and the existing PostgreSQL-authorized scheduling path.
Read-only queries need no approval; each write previews its material details and
pauses with an official LangGraph interrupt. Only a whole actual user turn such as
Confirm or Go ahead approves the one current unexpired action. Quoted/model-generated
approval cannot execute. Rescheduling updates pronouns to the verified replacement
UID. No background worker replays UNKNOWN or interrupted processing.

With local infrastructure/migrations ready and APP_MODE=mock in local configuration:

```sh
make up
make chat
make chat ARGS='--session SESSION_UUID'
```

Mock Mode needs no OpenAI/Cal.com key. Try a future weekday:

```text
Book a 30 minute meeting next Monday at 1 PM with Synthetic Founder, founder@example.com in UTC
Confirm
List my meetings next week
Move it one hour later
Go ahead
Actually, cancel it
Confirm
/exit
```

The CLI displays the session identity for later resume and selected-timezone times.
For missing information, supply name/email/duration when asked; choose a displayed
slot by number. No rejects a preview; Actually, make it 4 PM instead supersedes it
and requires new approval. A read interruption preserves the original task; type
resume to continue. Use explicit AM/PM or HH:MM; ambiguous DST times are clarified.

Live Mode uses only the configured OPENAI_MODEL and owner credentials; the verified
configuration was gpt-5.4-mini. Set configuration yourself without committing secrets.
Run make verify-openai explicitly for two bounded synthetic inference operations;
it never calls Cal.com and is excluded from automated checks/CI. Starting live chat
does not authorize a mutation: review and approve each exact preview yourself.
No real scheduling mutation was executed during Phase 3 implementation.

[Agent implementation](docs/architecture/agent-implementation.md) documents actual
graph topology, tool boundaries, temporal rules, mock phrases and recovery limits.
Phase 5 adds the web workspace around these shared services.

## On-demand recovery

Phase 4 adds read-only reconciliation, interrupted-turn recovery, restored approval
checkpoints and shared trusted text/button confirmation. No background worker or
public recovery endpoint exists. Creation without a durable verified response UID
can remain UNKNOWN even if a matching booking exists. Cancellation and linked
rescheduling may verify desired provider state without claiming causal proof.

```sh
APP_MODE=mock make recover ARGS='--mode mock --session SESSION_UUID --action ACTION_UUID --reconcile'
```

The command validates ownership and mode and never approves or dispatches a write.
The shared conversation accepts recover or reconcile too. Unknown operations block
new writes while permitting reads. RECOVERY_STALE_SECONDS defaults to 900 seconds;
recovery uses durable tokens/fences, not elapsed time as proof that a worker stopped.
Legacy unfenced turns and evidence without identity may require manual review.
See [reliability architecture](docs/architecture/reliability-and-recovery.md) and
[Phase 4 report](docs/development/phase4-report.md) for supported evidence and limits.
Phases 5 and 6 are accepted. No paid model call or live scheduling mutation is used in
Phase 4 acceptance. The existing live diagnostic still requires separate approval.

## Advanced scheduling

Phase 6 adds bounded task plans, independent approval for each write, deterministic
daily briefings and explainable recommendations from actual provider slots. Try:

```text
Show my schedule today and tomorrow
Summarize my schedule next Monday in UTC
Book a 30 minute meeting next Monday with Alex, alex@example.com preferably morning in UTC
Cancel my meeting with Alex and book a 30 minute meeting with Sarah, sarah@example.com at the freed-up time
For task 2, email sarah@example.com
```

Select an actual recommended slot, then approve its exact preview. A plan never
approves future writes, retries UNKNOWN or assumes cancellation guarantees availability.
Briefing gaps describe known booking records, not guaranteed external free/busy.
Additional guests use the documented guests email list, with no guest-availability
claim. Expanded live extraction has synthetic compatibility and evaluation evidence; live
guest lifecycle verification remains NOT_TESTED. No paid diagnostic or live mutation
is part of default checks. See [advanced architecture](docs/architecture/advanced-agent-features.md)
and [Phase 6 report](docs/development/phase6-report.md). Phase 7 engineering and Phase 7.1 reliability remediation are implemented.

## Evaluation and observability

Phase 7.1 fixes primary-attendee context retention, explicit guest updates, relative
calendar grounding, hard-window preservation and verified booking references. All six
targeted real-model Mock workflows pass. The new frozen extraction run records
47/50 intent, 37/39 required root parameters, 8/8 decomposition and dependencies,
6/8 planned-task parameters, and 44/50 strict complete cases. Intent remains below
the 95% target; delivery readiness is conditional on owner review. A subsequent
application-only guard requires clarification for an unqualified clock such as
"at 2"; the full extraction report retains its original source identity and score.
See the [Phase 7.1 report](docs/development/phase7.1-report.md).

The following table preserves the earlier Phase 7 evidence.

Phase 7 provides a fifty-case synthetic dataset, deterministic workflow evaluation,
bounded opt-in real-model evaluation, sanitized JSON/Markdown evidence and optional
allowlisted LangSmith spans. Automatic private conversation tracing remains disabled.

| Evidence | Observed result |
| --- | --- |
| Historical offline synthetic workflows | 50/50 passed; zero unauthorized or duplicate mutations |
| Initial → revised literal model intent | 43/50 → 46/50 (86% → 92%) |
| Initial → revised applicable root parameters | 30/39 → 30/39 (76.92%) |
| Initial → revised decomposition/dependencies | 5/8 → 7/8; 7/8 → 7/8 |
| Revised planned-task parameters | 3/8; historical value unavailable |
| Revised complete extraction cases | 34/50; added check prevents direct baseline comparison |
| New focused workflows | One strict PASS, three FAIL, one budget BLOCKED; zero unauthorized/duplicate mutations |

The earlier Phase 7 frozen verification used exactly sixty newly authorized model attempts,
in addition to the earlier implementation-stage allowance. Quality targets remain
unmet. The dependent cancel/book workflow completed with independent approvals, but
its literal outer intent kept a strict FAIL. Full delivery readiness is not claimed.
The complete comparison explains evaluator limitations without replacing the strict
scores. LangSmith connectivity and remote CI remain unverified. See
[evaluation guide](evals/README.md),
[comparison and failures](evals/reports/model-quality-comparison.md) and
[Phase 7 report](docs/development/phase7-report.md). Phase 8 has not started.
