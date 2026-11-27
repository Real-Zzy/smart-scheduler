# Development Tooling and Operations

## Dependencies and compatibility

One root `pyproject.toml`/`uv.lock` manages the backend and development tools on
Python >=3.13,<3.14. No duplicate backend manifest is introduced. `uv sync --locked`
and `uv run --locked` enforce actual resolution; `uv lock --check --offline`
checks consistency. Phase 0's original tooling and all 28 verifier tests remain.

Phase 1 resolved FastAPI 0.165.0, Uvicorn 0.54.0, Pydantic 2.14.4, Pydantic Settings
2.16.3, SQLAlchemy 2.0.58, asyncpg 0.32.0, Alembic 1.20.1, redis-py 7.4.1,
LangGraph 1.2.24 and langgraph-checkpoint-redis 0.6.0 on Python 3.13.9. The lock
contains 92 packages, including transitive LangChain Core/LangSmith/redisvl required
by the approved checkpoint package. No OpenAI SDK or frontend dependencies are
added in Phase 1. Phase 3 adds six compatible LangChain/OpenAI packages to the
same lock (98 packages total). No semantic cache, vector database, RAG or private
prompt tracing is used.

The maintained SQLAlchemy 2.0 line matches the frozen stack. asyncpg supplies native
asynchronous PostgreSQL access. Redis 8.2.3 is selected for bundled JSON/Search;
PostgreSQL 17.10-alpine is pinned. Python 3.13.9-slim-bookworm and uv 0.10.4 are
pinned in the multi-stage image. Runtime compatibility is now verified by 14 real-service tests, the successful
backend image build and healthy container/recreation checks. Dependency resolution
alone was not used as runtime proof.

Sources: [checkpoint package](https://github.com/redis-developer/langgraph-redis),
[SQLAlchemy asyncio](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html),
[FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/),
[Redis Docker](https://redis.io/docs/latest/operate/oss_and_stack/install/install-stack/docker/).

## Configuration and connection contexts

Pydantic Settings reads constructor values, then process environment, then the
selected dotenv file, then defaults. `CALPILOT_ENV_FILE` selects that file for
application/migration startup; use `/dev/null` for an isolated environment.
`.env` remains the default, ignored and private. `_env_file=None` isolates unit tests.
The standalone Phase 0 verifier keeps its own documented `--env-file` behavior.

Mock Mode is the default and needs no external keys. PostgreSQL requires a nonempty
password; Live Mode also validates Cal.com and OpenAI keys without contacting them.
Secret fields redact representations. Startup validation errors identify fields
without including values. The database URL is constructed with SQLAlchemy URL.create,
not string interpolation, so reserved password characters are handled safely.

Use one set of POSTGRES_HOST/PORT/DB/USER/PASSWORD settings. Compose shares DB/user/
password between backend and PostgreSQL and overrides the backend host/port to
postgres:5432. It overrides Redis to redis:6379. `.env.example` uses localhost for
native processes; no database ports are published by development Compose. Native
`make serve` therefore requires separately reachable local databases or the test
ports explicitly configured. Do not expect localhost to reach an unexposed
container. Never introduce a second inconsistent database URL setting.

Pool size/overflow, request and readiness timeouts, timezone, action expiry and log
level are typed settings. Relative scheduling time interpretation is future work.
Optional LangSmith fields are reserved; no tracing is activated in this phase.

## Database, migrations and transactions

`backend/app/db/models.py` describes exactly five application tables. Alembic
revision 0001 contains frozen SQL for tables, constraints, indexes and an action
guard trigger; it does not call ORM create_all. `metadata` maps to Message.details
rather than SQLAlchemy's reserved metadata attribute. Message sequence identity
numbers provide deterministic ordering even when timestamps tie. Session/mode and
task/session composite foreign keys enforce action ownership. Task dependency
edges must reference the same session and cannot self-reference; a general planner
and multi-parent DAG are deferred.

Deletion is RESTRICT throughout the audit chain. Archive sessions through the
archived_at field rather than deleting messages/tasks/actions implicitly. Any
future retention/purge operation requires separate design. Cal.com-owned bookings,
event types and availability have no local production tables.

Repositories flush but never commit. Services own `async with session.begin()`;
rollback undoes all changes. Action payload, owner, kind, expiry and idempotency
identity are immutable. Confirmation binds an explicit authorization signal to
session, mode, payload and expiration. The production authorization endpoint and
conversational consent interpretation do not exist yet. Claim is one conditional
PostgreSQL UPDATE, never a Redis-lock-based decision. UNKNOWN actions cannot be
claimed again. Stale EXECUTING actions are identified for future reconciliation,
not automatically retried. No strict external exactly-once guarantee is claimed.

`make up` starts three services. Backend startup runs Alembic under a PostgreSQL
session advisory lock, then replaces its process with Uvicorn. Failed migration
stops startup with sanitized output. The lock serializes simultaneous migration
invocations. `make migrate` explicitly upgrades an already available database.
For native processes, use `PYTHONPATH=backend uv run --locked alembic -c
backend/alembic.ini upgrade head` with correct local settings. Never downgrade an
owner development database. The integration fixture creates and owns a random
calpilot_test_<UUID> database before exercising downgrade/re-upgrade there only.

## Redis and checkpoints

Runtime keys are `calpilot:<mode>:<session-UUID>:<name>`; locks add a lock_ name.
JSON-compatible values have TTL 1–86400 seconds. Lock leases are bounded to 300
seconds and use random ownership tokens. Atomic Lua compare-and-delete prevents
another request releasing a lock, including after lease expiry and reacquisition.
A lease may expire while its owner is still working; PostgreSQL claims remain the
correctness boundary. Never store credentials or authorize from cached availability.

AsyncRedisSaver uses the official package, not a parallel implementation. It shares
the lifespan Redis client, uses calpilot:checkpoint/calpilot:checkpoint_write prefixes
and threads `calpilot:<mode>:<session-UUID>`. Readiness checks JSON/Search commands,
initializes indexes and exercises checkpoint lookup. Temporary dependency loss
leaves liveness available and readiness at 503; startup does not silently switch
to in-memory state. Future workflows must validate durable PostgreSQL state before
resuming any potentially dispatched operation.

A test-only graph increments an integer, persists through the official saver,
checks mock/live thread isolation and retrieves state through a newly initialized
saver. The real integration now passes, including fresh-saver recovery. A separate built-
container check also recovered PostgreSQL/Redis state and an official checkpoint
after complete container recreation with retained named volumes. See the acceptance
report for executed commands and non-blocking upstream deprecation warnings.

## Tests and CI

`make check` runs Ruff lint/format, strict mypy for scripts/backend, offline tests,
Markdown and repository policy checks. `make test-integration` requires dedicated
PostgreSQL and Redis services and does not skip when unavailable. Use
`make integration-up`/`make integration-down` for a separate project, no owner `.env`
and tmpfs storage. CI supplies the same non-production credentials on dedicated
service containers. It checks migrations, database constraints, rollback, ownership,
audit retention, concurrent claims, Redis TTL/locks and official checkpoints.

GitHub Actions retains the offline job and adds integration and image-build jobs.
Compose validation uses quiet output; never print interpolated configuration with
credentials. No provider secrets, external mutations or frontend builds are used.
Remote CI results have not been observed. `make down` does not remove named volumes;
never add volume-deletion or reset commands to routine development.

English-only authored content remains a review policy, not a restriction on user
or scheduling data. Secret-pattern checks complement human review and ignore rules.
Optional `make hooks` installs the existing locked pre-commit checks. All sixteen
canonical Mermaid diagrams are retained; their syntax was checked in Phase 0,
while visual rendering remains NOT_TESTED. Phase 1 does not claim a new visual check.

## Phase 2 scheduling operation guide

No dependency versions, root lock entries, infrastructure images or frozen
revision 0001 were changed for Phase 2. The existing Make/CI jobs automatically
include nested scheduling unit tests and real-service lifecycle/safety tests.
`make build` now tags the current source as calpilot-backend:local instead of
mislabeling it as Phase 1. The image includes only the explicitly selected lifecycle
script, not arbitrary local scripts, secrets or verification responses.

SchedulingProvider is a finite typed port. CalClient owns shared HTTPX connections;
LiveCalProvider maps minimal external schemas to immutable internal contracts.
Resources.scheduling.for_session centralizes provider/service injection. The
factory creates no live client in Mock Mode and closes the live pool on shutdown.
Account/EventType caches use mode/session/account identity with 60/120-second TTLs.
Mutation validation always refreshes them; slot queries are always fresh in this
phase. No error falls back across modes.

MutationExecutionService requires a server-selected session binding. It prepares
an immutable typed operation and account/original-booking snapshot. The trusted
terminal adapter previews that payload/hash/expiry and confirms the exact action;
a generic confirmed boolean is not an application authorization interface. Rejection
records REJECTED. Execution validates durable identity/mode/hash/expiry, commits
the conditional PostgreSQL claim, revalidates fresh facts, persists a correlated
dispatch-intent attempt, then makes one provider mutation outside all transactions.
A known pre-dispatch failure records FAILED without a write. Uncertain external
outcomes become UNKNOWN. A crash leaves a non-reclaimable EXECUTING action for
future reconciliation. Results/audit metadata are allowlisted; success preserves
Cal.com accepted/pending status rather than inventing confirmation.

The mock scheduler uses calpilot:mock:scheduler:<session-UUID>, separate from live
catalog/runtime caches. It is persistent in the existing Redis store until explicit
per-session reset or operator removal; catalog TTL does not expire scheduling state.
Its initial booking set is empty, profile is synthetic, three event types include
multiple durations and an unsupported variant, and available windows are generated
relative to the clock. UTC weekdays 09:00–17:00 with quarter-hour starts are synthetic
rules, not inferred real availability. Atomic compare-and-set prevents conflicting
mock reservations without a second database. Reschedule links old/new UIDs, and
cancellation releases the corresponding mock time. No mock LLM exists yet.

Use `make test-scheduling` for external HTTP contract, pagination, time and diagnostic
unit tests; `make test-integration` runs real database and Redis scheduling tests.
No automated command invokes live mutations. The existing `make verify-api` remains
read-only. Live account/provider/schema evidence and mock tests are reported separately.

The owner-run `make smoke-cal-lifecycle ARGS='...'` is a separate interactive Docker
command. Supply --mutate, a real approved --event-type-id, --attendee-name and
--attendee-email, plus --timezone/--duration as appropriate. See README for the exact
template. Backend infrastructure and migrations must be ready. The diagnostic
uses the same typed settings but validates only its required PostgreSQL/Cal.com
secrets, with no unused OpenAI dependency; normal application Live settings retain
their existing requirements. The diagnostic forces Live Mode explicitly after
opt-in, selects actual slots and requires three independent terminal approvals.
It rejects piped input. No implicit approval, external retry or hidden cleanup is
allowed. If a booking may remain active, inspect Cal.com and durable actions and
obtain separate authorization for further cleanup. Do not commit private previews.

Time primitives use IANA zoneinfo, aware UTC transport/comparison, explicit
ambiguous-time folds and rejection of nonexistent wall times. Natural-language
phrases and contextual booking resolution remain Phase 3 work. Listing semantics,
read retry budgets, supported event variants and provider limitations are detailed
in the API reference and Phase 2 report. No public scheduling/confirmation HTTP
API, production Agent graph, OpenAI call or advanced reconciliation is introduced.

The owner-supplied live lifecycle is now VERIFIED with three independent action
approvals and final cancelled status; it was not rerun during the acceptance
documentation update. All eight required endpoint contracts have live evidence
across earlier reads and that lifecycle. Follow the latest verified booking UID
after rescheduling, including in future conversational context. Selected-timezone
slot display and an explicit structured rescheduling success event are minor
future presentation improvements, not Phase 2 blockers.

## Phase 3 conversation operation guide

Use make chat (Docker interactive terminal) or make chat ARGS='--session SESSION_UUID'
after make up. The packaged scripts/chat_cli.py reuses Resources.conversation() and
ConversationService. APP_MODE is server-selected and fixed per session. Mock Mode
needs no external keys; Live Mode uses OPENAI_MODEL and the existing secret settings.
The recommended verified model is gpt-5.4-mini; no model fallback is implemented.

make verify-openai explicitly runs the two-operation synthetic diagnostic on the
host with the local ignored configuration. It has no scheduling dependency and is
never part of check or CI. Ordinary tests mock model HTTP; real infrastructure tests
exercise the actual graph/checkpointer and deterministic scheduling provider.

Turn request identities prevent duplicate processing under a short PostgreSQL
session row lock. Messages/results and active task context use the existing tables;
Redis uses the existing official saver. A process crash with an in-progress turn
requires manual review; no automatic reclaim or external mutation retry is added.
Normal pending workflows resume across service instances. Remote CI and diagram
visual rendering are not inferred from local checks. See
[Agent implementation](../architecture/agent-implementation.md) and
[Phase 3 results](phase3-report.md) for phrases, temporal rules and safety boundaries.

## Phase 4 recovery operation guide

Use make recover with --session, --action and --mode matching server configuration;
add --reconcile for bounded external reads. It never approves or dispatches. The
chat service also accepts recover/reconcile. Configure RECOVERY_STALE_SECONDS
(default 900; 600–86400) rather than inferring safety from an expired Redis lease.
No extra worker or service is needed. No dependency or schema revision changed.

Current recovery tests are automatically discovered by the existing quality and
real-service CI commands. They require no external keys. Packaged failure injection
is local, synthetic and Mock-only, never a production flag or endpoint. The privacy
guard remains enabled and logs allow only stable events and finite numeric metadata.
See [reliability](../architecture/reliability-and-recovery.md) and
[Phase 4 evidence](phase4-report.md) for exact commands, outcomes and limitations.


## Phase 5 web tooling

Use Node 22.22.2 and frontend/package-lock.json with npm ci. make frontend-check
runs ESLint, Prettier, TypeScript, Vitest/Testing Library and the production Vite
build. make test-e2e uses Playwright Chromium against the isolated four-container
Mock deployment. Its test-only recovery fixture refuses non-test or Live settings.
make build builds both images. make up publishes frontend localhost:3000 only;
make down retains volumes. compose.dev.yml explicitly publishes backend localhost:8000
for Vite hot reload on localhost:5173. make health probes through Nginx.

Existing make chat, recover, verify-api, verify-openai and smoke-cal-lifecycle remain
available; live diagnostics are never default checks. See [web architecture](../architecture/web-application.md)
and [Phase 5 report](phase5-report.md) for security, commands and actual results.

## Phase 6 advanced tooling

No dependency or migration changes are needed. Existing CI discovery includes the
advanced offline/infrastructure/frontend tests and three additional browser scenarios.
Use MAX_PLAN_TASKS=5 (2–10), WORKING_START_HOUR=9, WORKING_END_HOUR=17 and
SLOT_BUFFER_MINUTES=15 for the documented defaults. These are server configuration,
not saved personal preferences. Every plan mutation still needs its own approval.

make verify-openai ARGS=--advanced is an optional paid, synthetic extraction-schema
diagnostic, never a default check. It was NOT_TESTED during Phase 6. Live guest
booking verification is also NOT_TESTED; do not infer it from mocked HTTP tests.

PLAYWRIGHT_BASE_URL optionally selects the isolated browser deployment URL; the
default remains http://localhost:3000. Phase 6 reused the retained synthetic
calpilot-phase5-acceptance project and its volumes, with a temporary Compose override
for loopback port 13000 and matching WEB_ORIGINS because port 3000 was occupied.
No owner service was stopped. See [Phase 6 results](phase6-report.md) for commands,
source-image proof and actual acceptance results.

## Phase 7 evaluation and tracing

make check now validates the versioned evaluation dataset. make eval-offline runs
fifty synthetic workflows on the existing dedicated integration ports; start/stop
those with integration-up/integration-down. It creates/drops only its own random
evaluation database. Ordinary checks require no external credentials. Existing CI
adds this evaluation to its real-service job and retains sanitized failure artifacts.

Paid extraction/workflow modes require new explicit approval, --allow-paid and a
finite --max-requests limit. Never run documented examples as implicit authorization.
Results separate fixtures, real extraction, real workflows and historical live API
evidence. evals/artifacts is ignored; curated summaries are in evals/reports.

CALPILOT_SANITIZED_TRACING defaults false. If explicitly enabled with a private
LANGSMITH_API_KEY, only allowlisted explicit spans use the fixed calpilot-sanitized
project. Automatic LANGSMITH_TRACING stays false, and conversation/provider tracing
guards remain disabled even under ambient tracing flags. make verify-tracing
ARGS=--send is a separate synthetic connectivity diagnostic; it was NOT_TESTED here.
See [evaluation architecture](../architecture/evaluation-and-observability.md) and
[Phase 7 results](phase7-report.md) for commands, limits and actual evidence.
