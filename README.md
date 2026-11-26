# CalPilot — Conversational Scheduling Assistant

CalPilot helps a busy founder manage a Cal.com account through natural language.
This five-day backend engineering challenge targets booking, listing, cancellation
and rescheduling, with multi-turn context and explicit authorization for every
scheduling mutation.

**Current status: Phase 0.** Repository documentation, minimal tooling, a read-only
Cal.com verifier and offline tests are available. The chatbot, frontend, database,
Agent workflows, SSE and Docker runtime are planned and are not implemented.
Account-level API verification is blocked by missing credentials.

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

Only dependencies needed for Phase 0 are installed now. Production dependency
versions and Redis/checkpoint compatibility must be resolved when introduced.

## Repository structure

```text
smart-scheduler/
├── .github/                 # Phase 0 CI and pull request template
├── docs/
│   ├── architecture/        # Canonical target design and sixteen diagrams
│   ├── api/                 # Official API contracts and verification records
│   ├── adr/                 # Eight accepted architecture decisions
│   └── development/         # Requirements, roadmap, tooling and completion report
├── scripts/                 # Read-only API verifier and repository checks
├── tests/                   # Offline mocked HTTP tests
├── AGENTS.md                # Persistent engineering constraints
├── Makefile
├── pyproject.toml           # Current tooling and Python dependencies
└── uv.lock                  # Actually resolved dependency versions and hashes
```

Backend and frontend directories will be added with meaningful implementation,
not empty placeholders. Root tooling currently covers Phase 0 only.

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
Optional hook installation: `make hooks`. No application startup command exists
in Phase 0. See [tooling notes](docs/development/tooling.md) for verified versions.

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

## Phase 0 commands

| Command | Current behavior |
| --- | --- |
| make install | Install locked Phase 0 dependencies |
| make check | Lint, format check, mypy, offline tests, Markdown and repository checks |
| make test | Run offline Pytest/respx tests |
| make lint / make format | Ruff lint / apply Python formatting |
| make typecheck | Strict mypy for scripts |
| make markdown | Markdown quality checks |
| make repository-check | Check doc links, architecture inventory and high-confidence secret patterns |
| make verify-api | Explicit live GET-only API checks; requires local key |
| make hooks | Install optional pre-commit hooks |

## Roadmap and limitations

The [roadmap](docs/development/roadmap.md) covers Phase 0 initialization, Phase 1
backend/data foundations, Phase 2 providers, Phase 3 core Agent workflows, Phase 4
reliability, Phase 5 React/SSE, Phase 6 P1 enhancements, Phase 7 expanded tests/CI,
and Phase 8 final delivery and demo video. Basic mutation safety is required before
the first Agent write in Phase 3; Phase 4 strengthens existing protection.

The [Phase 0 report](docs/development/phase0-report.md) records actual commands,
results, acceptance statuses and external blockers. No remote CI success or live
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
