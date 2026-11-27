FROM ghcr.io/astral-sh/uv:0.10.4 AS uv
FROM python:3.13.9-slim-bookworm AS builder
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-install-project

FROM python:3.13.9-slim-bookworm AS runtime
WORKDIR /app
RUN useradd --uid 10001 --create-home calpilot
COPY --from=builder --chown=calpilot:calpilot /app/.venv /app/.venv
COPY --chown=calpilot:calpilot backend/app /app/backend/app
COPY --chown=calpilot:calpilot backend/migrations /app/backend/migrations
COPY --chown=calpilot:calpilot backend/alembic.ini /app/backend/alembic.ini
COPY --chown=calpilot:calpilot scripts/smoke_cal_lifecycle.py /app/scripts/smoke_cal_lifecycle.py
COPY --chown=calpilot:calpilot scripts/chat_cli.py scripts/verify_openai.py scripts/recover_action.py /app/scripts/
ENV PATH="/app/.venv/bin:$PATH" PYTHONPATH=/app/backend PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER calpilot
EXPOSE 8000
CMD ["python", "-m", "app.db.start"]
