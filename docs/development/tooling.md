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
added. No semantic cache, vector database, RAG or tracing functionality is used.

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
