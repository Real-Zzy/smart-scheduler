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
from app.api.v1.web import router as web_router
from app.core.config import Settings, load_settings
from app.core.exceptions import error_response, http_error, internal_error, validation_error
from app.core.logging import configure_logging, correlation_id
from app.core.resources import HealthResources, managed_resources
from app.runtime.streams import StreamTasks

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
            app.state.streams = StreamTasks()
            try:
                yield
            finally:
                await app.state.streams.close()

    app = FastAPI(
        title="CalPilot",
        version="0.1.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.include_router(router, prefix="/api/v1")
    app.include_router(web_router, prefix="/api/v1")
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
            if request.url.path.startswith("/api/v1/") and not request.url.path.startswith(
                "/api/v1/health/"
            ):
                allowed = set(app.state.settings.web_origins.split(","))
                from urllib.parse import urlsplit

                hosts = {urlsplit(value).netloc for value in allowed}
                origin = request.headers.get("origin")
                if (
                    request.headers.get("host") not in hosts
                    or (origin and origin not in allowed)
                    or (request.method not in {"GET", "HEAD"} and origin not in allowed)
                ):
                    return error_response("browser_security", "Browser request rejected.", 403)
            # Handle here so error envelopes retain correlation before the context resets.
            try:
                response = await call_next(request)
            except Exception as error:
                response = await internal_error(request, error)
            response.headers["X-Request-ID"] = identity
            response.headers["Cache-Control"] = "no-store"
            return response
        finally:
            correlation_id.reset(token)

    return app
