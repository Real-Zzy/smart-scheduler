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
	uv run --locked pymarkdown --config pyproject.toml scan README.md AGENTS.md docs .github/pull_request_template.md
repository-check:
	uv run --locked python scripts/check_repository.py
check: lint typecheck test markdown repository-check
	uv run --locked ruff format --check .
verify-api:
	uv run --locked python scripts/verify_cal_api.py
hooks:
	uv run --locked pre-commit install
