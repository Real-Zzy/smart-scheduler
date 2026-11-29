# CalPilot Engineering Instructions

## Read before changing code

Read [canonical architecture](docs/architecture/system-architecture.md), relevant
[ADRs](docs/adr/0001-modular-monolith.md), [requirements](docs/development/requirements.md)
and [roadmap](docs/development/roadmap.md). Phases 0, 1 and 2 are accepted.
Read docs/development/phase2-report.md for independently executed local checks and
owner-supplied, separately approved live lifecycle evidence. Phase 3 is implemented
and accepted after final-image source matching, the packaged Mock CLI lifecycle,
privacy verification and isolated cleanup. Read docs/development/phase3-report.md
and docs/architecture/agent-implementation.md for actual checks and limitations.
Phase 4 is accepted. Read docs/development/phase4-report.md
and docs/architecture/reliability-and-recovery.md. Phase 5 is accepted. Read docs/development/phase5-report.md and
docs/architecture/web-application.md. Phase 6 is accepted; read docs/development/phase6-report.md and
docs/architecture/advanced-agent-features.md. Phase 7 evaluation/observability is implemented;
read docs/development/phase7-report.md for actual model-quality gaps and local evidence.
Phase 7.1 functional remediation is verified; read docs/development/phase7.1-report.md.
Phase 8 is authorized for final verification/documentation/demo preparation only.
Read docs/development/phase8-report.md for initial release evidence and owner-controlled gates.
Read docs/development/phase8-feedback-report.md for the owner-authorized acceptance fixes.
The owner subsequently authorized owned ordinary event-type editing; read
docs/architecture/event-type-editing.md and docs/development/event-type-editing-report.md.
Migration 0002 is authorized for editing. The owner also authorized ordinary event-type
creation and a full-catalog count entry; read docs/architecture/event-type-creation.md
and docs/development/event-type-creation-report.md. Migration 0003 is authorized for
creation; revisions 0001 and 0002 remain frozen.
Do not add unrelated major features, reuse paid inference budgets, automate Live approvals,
upload traces, commit, push or submit without separate explicit authorization.
Follow frozen requirements and the current phase; do not implement unrelated or
future functionality. Do not silently change approved architecture. Document real
blockers and deviations, and update architecture when a change is approved.

## Engineering and safety rules

- Keep all repository-authored code, comments, docs, diagrams, prompts, tests,
  commits and product UI content in English. Preserve user messages, names and
  external data in their original languages; never reject them for this policy.
- Preserve a Python modular monolith and one Agent with deterministic LangGraph
  workflows. No microservices, multi-agent design, RAG, vector stores, Kubernetes,
  Kafka or RabbitMQ. Keep business logic separate from HTTP transport and LLMs.
- Never bypass the Action Controller for scheduling creation, cancellation or
  rescheduling. Require explicit human authorization bound to immutable payload,
  session, action, mode and expiration. LLM decisions alone never authorize writes.
- Validate LLM-proposed identifiers against actual scheduling data. Never use
  cached availability as final booking authorization. Revalidate before dispatch.
- Never automatically retry an uncertain external mutation. Retain UNKNOWN and
  reconcile against provider evidence; local idempotency does not guarantee
  exactly-once external execution.
- PostgreSQL is the authoritative application operation store; use atomic claims
  and constraints. Redis supplies runtime state and coordination, never sole
  authorization or critical idempotency. Cal.com owns scheduling truth.
- Isolate mock/live sessions, records, fixtures and providers. Mock Mode never
  calls real scheduling APIs; use common workflows and safety policies in both.
- Keep credentials exclusively in secret configuration. Never expose them to the
  frontend or LLM, print them, commit `.env`, or store private API responses in Git.
- Use Alembic for database changes. Use type annotations and explicit contracts.
  Prefer small maintainable modules; do not add unnecessary abstractions.
- Add or update relevant automated tests for new functionality. Run applicable
  tests and quality checks before reporting completion. Never fabricate results,
  coverage, benchmarks, metrics, live verification or remote CI status.
- Preserve unrelated user changes and legitimate Git history. Do not automatically
  commit, push, publish, choose a license or create remotes without authorization.
- Report implementation status accurately. Respect the approved stack; verify
  compatibility and lock real dependency resolutions when introducing packages.

## Repository map and commands

- `backend/app/`: FastAPI factory, configuration, domain, repositories and runtime adapters.
- `backend/migrations/`: Alembic schema and PostgreSQL action guard.
- `backend/tests/`: offline unit tests and isolated real-service integration tests.
- `scripts/`: read-only Cal.com verifier, health and repository checks.
- `tests/`: preserved Phase 0 offline HTTP-mocked utility tests.
- `docs/architecture/`: canonical target design and sixteen diagrams.
- `docs/api/`: documentation references and account verification records.
- `docs/adr/`: architectural decisions and trade-offs.
- `docs/development/`: requirements, roadmap, tooling and actual results.
- `.github/`: current CI and pull request template.

Use uv and Python 3.13: `make install`, `make check`, `make format`, `make test`,
`make verify-api`, `make hooks`. The API command is an explicit live read-only
check and needs a locally supplied key. Automated tests must mock HTTP and never
require credentials. Use descriptive English `test_*` functions, Pytest and respx;
test behavior and failure boundaries rather than copying implementation details.
Frontend npm tooling begins when frontend code exists. Root pyproject.toml owns backend and tool dependencies; no duplicate manifest.
Use `make up`, `make down`, `make migrate`, `make serve`, `make health`,
`make integration-up`, `make test-integration` and `make integration-down`.
Integration tests require dedicated disposable services, never owner databases.
Repositories flush but never commit: callers use explicit session.begin().
Do not downgrade owner data or remove persistent volumes. Docker startup migrates
under a PostgreSQL advisory lock before launching Uvicorn.

Use Conventional Commits: `type(scope): concise imperative description`; examples
include `docs(architecture): record action authorization` and
`test(api): cover rate limiting`. Commit only when the user requests it.

## Phase 2 integration boundaries

- Select providers centrally with Resources.scheduling.for_session; never fall back
  between live and mock. Mutation services must be bound to the owning session.
- Use the shared finite CalClient operation map, per-endpoint versions, typed
  transport/domain contracts and bounded read retries. Never retry uncertain writes.
- Use MutationExecutionService for application writes. Commit the authoritative
  claim before fresh provider checks and HTTP; never hold a transaction across input
  or external requests. Preserve UNKNOWN and durable dispatch intent after crashes.
- Provider mutation methods are internal integration ports, never unrestricted Agent
  tools or public APIs. Read-only service instances cannot execute unbound actions.
- Mock scheduler state uses only calpilot:mock:scheduler:<session-UUID>, with atomic
  compare-and-set. Mock/live catalog caches include mode/session/account identity.
- Existing revision 0001 and the root lockfile remain unchanged in Phase 2. Any future
  schema change requires a new migration. Do not create a live bookings mirror.
- scripts/smoke_cal_lifecycle.py is an owner-run interactive diagnostic. Implementing
  Phase 2 never authorizes live writes. Require explicit opt-in, designated test
  attendee/event type and a terminal approval for every mutation. Never pipe approval
  or perform hidden cleanup. Record live results separately from mock tests.

## Definition of done

Stay within the current phase and approved scope. Update relevant documentation
and tests, run locked checks, inspect the diff for secrets and unrelated changes,
and report exact results and blockers. Future architecture is never presented as
implemented. Phase 0 is accepted with booking-detail and mutation verification deferred to
Phase 2. Phase 1 is not accepted while required infrastructure validation remains
blocked. Never equate offline test success with PostgreSQL/Redis integration success.

## Phase 3 Agent boundaries

- Use Resources.conversation() and the shared ConversationService for every client.
  Never create a separate CLI workflow or expose raw mutation tools to the model.
- Language output is untrusted typed intent/parameters. Only whole actual user input
  and the current durable pending action can authorize a graph resume. Reuse existing
  confirmation/claim primitives; never infer consent from model or provider text.
- Prepare and save before the interrupt node. On resume, reload authoritative task
  context and validate its pending identity against the checkpoint before execution.
- Keep DB transactions short; no connection spans inference, external IO or input.
  Processing turn markers are not automatically reclaimed; review interrupted turns.
- Use the latest verified booking UID after rescheduling. Clear uncertain references;
  never replay an UNKNOWN or stale execution. Preserve mode/session isolation.
- Keep model configuration in OPENAI_MODEL, use no silent model/mode fallback, and
  disable private prompt tracing. Only explicit synthetic diagnostics may use paid
  model calls in this phase; CI/default checks mock external calls.
- Phase 3 extends the existing root manifest/lockfile for LangChain/OpenAI. Frozen
  migration history and existing scheduling interfaces remain unchanged.

## Phase 4 recovery boundaries

- Reconciliation is read-only externally. Use scoped ActionRecoveryService; do not
  call scheduling mutations or treat matching candidates as operation identity.
- A validated dispatch receipt can identify creation. Cancelled state and verified
  reschedule linkage may prove desired state without proving causality. Preserve
  UNKNOWN when evidence is incomplete or providers are unavailable.
- Protocol 2 dispatch intent must lock/check EXECUTING in its insertion transaction.
  Only a fenced absence of intent proves non-dispatch. Legacy or existing intent
  remains uncertain; elapsed time never proves an executor stopped.
- Reconciliation finish requires the exact current claim token. No terminal result
  may be overwritten by a stale reader. Read attempts have their own ledger kind.
- Every conversation publication/preparation uses its durable turn token. Retired
  workers cannot publish or prepare. Do not replay interrupted user turns.
- Restore missing approval checkpoints through the existing approval-only graph
  entry and official saver; redisplay the exact preview and require confirmation.
- Text and future trusted button events use ConfirmationService and existing
  PostgreSQL confirmation/claim primitives. No client boolean or model result is
  consent. Future adapters must resolve the actual server session/preview.
- Preserve the tracing guard, sanitized metadata, five existing tables and frozen
  migration 0001. No dependency/schema change was needed for Phase 4.

## Phase 5 browser boundaries

- All web turns and button events reuse Resources.conversation with explicit workspace scope.
- Validate Host, Origin, opaque HttpOnly browser context, CSRF and server session membership.
- Bind buttons to exact current action, immutable hash, mode and expiry; no boolean consent.
- Stream only actual allowlisted progress; never prompts, provider bodies or fake token deltas.
- Track bounded admitted tasks through disconnect and graceful shutdown. Reload durable history;
  do not replay uncertain writes or claim SSE event replay.
- Web Mock scheduling shares only an explicit workspace namespace. CLI keeps the legacy
  session namespace. Never merge or reset owner state implicitly.
- Only frontend localhost:3000 is published by default. Use compose.dev.yml for backend access.
- Use Node 22.22.2, frontend/package-lock.json and npm ci. Keep backend lock/migrations frozen.
- Browser tests require isolated Mock Mode and synthetic data; never automate Live approvals.

## Phase 6 advanced boundaries

- Plans run sequentially through the same single-intent workflow. Validate bounded
  indexed dependencies; trusted logic determines each mutation's approval requirement.
- Scope preparation identity by planned task and actual request. Clear inherited
  button consent for internal steps. Never transform proposed text into authorization.
- Persist plan/child state under TurnLease; find scoped orphan actions after interruption.
  Only authoritative action success completes a mutation task. UNKNOWN blocks dependents.
- Use actual provider bookings for summary arithmetic and actual availability for ranking.
  Unallocated intervals are not verified availability; partial evidence stays partial.
- Guest emails are additional participants, not independently availability-checked bookers.
  Include them in immutable previews and verify returned/preserved participant evidence.
- Updated live extraction and guest contracts need separate explicit live verification;
  historical diagnostics do not prove the new schema. Do not run paid checks by default.

## Phase 7 evaluation and observability boundaries

- Default checks never use paid models, live scheduling or tracing credentials.
- Paid evaluation requires explicit authorization, --allow-paid and a finite request
  budget. Do not reuse historical budget approval for new runs. Never change the model silently.
- Real-model workflow evaluation uses only the owned synthetic composition; no
  LiveCalProvider, Cal.com key, owner DB, live approval or hidden cleanup.
- Keep failed cases, exact applicability and dataset/source identities. Fixture scores
  are not model accuracy; a limited workflow sample is not comprehensive completion.
- Preserve conversation-wide automatic-tracing guards. Explicit tracing exports only
  bounded allowlisted metadata with empty inputs/outputs and no private identifiers.
- Export failure never changes business outcomes or retries writes. Do not infer
  remote CI, live trace delivery or broad post-tuning accuracy from local mocks.
