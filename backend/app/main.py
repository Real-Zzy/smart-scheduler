"""Application factory. Resources are created only during ASGI lifespan startup."""

import re
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.responses import Response

from app.api.v1.health import router
from app.core.config import Settings, load_settings
from app.core.exceptions import http_error, internal_error, validation_error
from app.core.logging import configure_logging, correlation_id
from app.core.resources import HealthResources, managed_resources

ResourceFactory = Callable[[Settings], AbstractAsyncContextManager[HealthResources]]


def create_app(
    settings: Settings | None = None, resource_factory: ResourceFactory = managed_resources
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        selected = settings if settings is not None else load_settings()
        configure_logging(selected.log_level)
        app.state.settings = selected
        async with resource_factory(selected) as resources:
            app.state.resources = resources
            yield

    app = FastAPI(
        title="CalPilot",
        version="0.1.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.include_router(router, prefix="/api/v1")
    app.add_exception_handler(RequestValidationError, validation_error)  # type: ignore[arg-type]
    app.add_exception_handler(HTTPException, http_error)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, internal_error)

    @app.middleware("http")
    async def correlate(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        supplied = request.headers.get("X-Request-ID", "")
        identity = supplied if re.fullmatch(r"[A-Za-z0-9_-]{1,64}", supplied) else uuid4().hex
        token = correlation_id.set(identity)
        try:
            # Handle here so error envelopes retain correlation before the context resets.
            try:
                response = await call_next(request)
            except Exception as error:
                response = await internal_error(request, error)
            response.headers["X-Request-ID"] = identity
            return response
        finally:
            correlation_id.reset(token)

    return app
