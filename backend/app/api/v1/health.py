"""Versioned health checks. Every dependency probe has an independent timeout."""

import asyncio
from typing import cast

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.core.config import Settings
from app.core.logging import correlation_id
from app.core.resources import HealthResources
from app.schemas.health import Health

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live", response_model=Health)
async def live() -> Health:
    return Health(status="alive")


@router.get("/ready", response_model=Health)
async def ready(request: Request) -> JSONResponse:
    resources = cast(HealthResources, request.app.state.resources)
    settings = cast(Settings, request.app.state.settings)
    checks = {
        "postgres": resources.check_postgres,
        "redis": resources.check_redis,
        "checkpoint": resources.check_checkpoint,
    }

    async def probe(name: str) -> tuple[str, str]:
        try:
            await asyncio.wait_for(checks[name](), settings.readiness_timeout_seconds)
            return name, "ready"
        except Exception:
            return name, "unavailable"

    dependencies = dict(await asyncio.gather(*(probe(name) for name in checks)))
    if "unavailable" in dependencies.values():
        return JSONResponse(
            {
                "error": {
                    "code": "dependencies_unavailable",
                    "message": "Required infrastructure is unavailable.",
                    "correlation_id": correlation_id.get(),
                },
                "dependencies": dependencies,
            },
            status_code=503,
        )
    return JSONResponse(Health(status="ready", dependencies=dependencies).model_dump())
