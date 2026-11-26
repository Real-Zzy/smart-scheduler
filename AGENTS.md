# CalPilot Engineering Instructions

## Read before changing code

Read [canonical architecture](docs/architecture/system-architecture.md), relevant
[ADRs](docs/adr/0001-modular-monolith.md), [requirements](docs/development/requirements.md)
and [roadmap](docs/development/roadmap.md). Phases 0 and 1 are accepted; Phase 2 has not started. Remain within Phase 1
maintenance/verification until further instruction. See docs/development/phase1-report.md
for real infrastructure acceptance evidence.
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

## Definition of done

Stay within the current phase and approved scope. Update relevant documentation
and tests, run locked checks, inspect the diff for secrets and unrelated changes,
and report exact results and blockers. Future architecture is never presented as
implemented. Phase 0 is accepted with booking-detail and mutation verification deferred to
Phase 2. Phase 1 is not accepted while required infrastructure validation remains
blocked. Never equate offline test success with PostgreSQL/Redis integration success.
