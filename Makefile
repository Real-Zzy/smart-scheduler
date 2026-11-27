.PHONY: install lint format typecheck test markdown repository-check check verify-api hooks

install:
	uv sync --locked
lint:
	uv run --locked ruff check .
format:
	uv run --locked ruff format .
typecheck:
	uv run --locked mypy
test:
	uv run --locked pytest
markdown:
	uv run --locked pymarkdown --config pyproject.toml scan README.md AGENTS.md docs evals .github/pull_request_template.md
repository-check:
	uv run --locked python scripts/check_repository.py
check: lint typecheck test markdown repository-check eval-validate
	uv run --locked ruff format --check .
verify-api:
	uv run --locked python scripts/verify_cal_api.py
hooks:
	uv run --locked pre-commit install

.PHONY: infra-up infra-down up down migrate serve health integration-up integration-down test-integration compose-check build
infra-up:
	docker compose up -d --wait postgres redis
infra-down:
	docker compose stop postgres redis
up:
	docker compose up --build -d --wait
down:
	docker compose down
migrate:
	docker compose run --rm --no-deps backend alembic -c backend/alembic.ini upgrade head
serve:
	PYTHONPATH=backend uv run --locked uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
health:
	uv run --locked python scripts/check_health.py
integration-up:
	docker compose --env-file /dev/null -p calpilot-phase1-tests -f compose.test.yml up -d --wait
integration-down:
	docker compose --env-file /dev/null -p calpilot-phase1-tests -f compose.test.yml down
test-integration:
	CALPILOT_INTEGRATION=1 uv run --locked pytest backend/tests/integration
compose-check:
	docker compose config --quiet
build:
	docker compose build backend frontend

.PHONY: test-scheduling smoke-cal-lifecycle
test-scheduling:
	uv run --locked pytest backend/tests/unit/scheduling
# Interactive only; pass owner-approved flags with ARGS. Never called by CI/check.
smoke-cal-lifecycle:
	docker compose run --rm --no-deps -it backend python /app/scripts/smoke_cal_lifecycle.py $(ARGS)

.PHONY: chat verify-openai
chat:
	docker compose run --rm --no-deps -it backend python /app/scripts/chat_cli.py $(ARGS)
verify-openai:
	PYTHONPATH=backend uv run --locked python scripts/verify_openai.py $(ARGS)

.PHONY: recover
recover:
	docker compose run --rm --no-deps backend python /app/scripts/recover_action.py $(ARGS)

.PHONY: frontend-install frontend-dev frontend-check frontend-test frontend-build test-e2e
frontend-install:
	cd frontend && npm ci
frontend-dev:
	cd frontend && npm run dev
frontend-check:
	cd frontend && npm run lint && npm run format:check && npm run typecheck && npm test && npm run build
frontend-test:
	cd frontend && npm test
frontend-build:
	cd frontend && npm run build
test-e2e:
	cd frontend && npm run test:e2e

.PHONY: eval-validate eval-offline eval-extraction eval-workflow verify-tracing
eval-validate:
	PYTHONPATH=backend uv run --locked python scripts/evaluate_agent.py --validate
eval-offline:
	PYTHONPATH=backend uv run --locked python scripts/evaluate_agent.py --mode offline $(ARGS)
eval-extraction:
	PYTHONPATH=backend uv run --locked python scripts/evaluate_agent.py --mode extraction $(ARGS)
eval-workflow:
	PYTHONPATH=backend uv run --locked python scripts/evaluate_agent.py --mode workflow $(ARGS)
verify-tracing:
	PYTHONPATH=backend uv run --locked python scripts/verify_tracing.py $(ARGS)
