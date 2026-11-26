"""HTTP foundation exercised with injected resources and explicit lifespan cleanup."""

import asyncio
import json
import logging
from contextlib import asynccontextmanager

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.logging import SafeJsonFormatter
from app.main import create_app


class FakeResources:
    def __init__(self, failed=None):
        self.failed = failed
        self.closed = False

    async def check_postgres(self):
        if self.failed == "postgres":
            raise RuntimeError("private database URL")

    async def check_redis(self):
        if self.failed == "redis":
            raise RuntimeError("private redis URL")

    async def check_checkpoint(self):
        if self.failed == "checkpoint":
            raise RuntimeError("private checkpoint details")
        if self.failed == "timeout":
            await asyncio.sleep(10)


@pytest.fixture
def app_factory():
    def build(failed=None):
        resources = FakeResources(failed)

        @asynccontextmanager
        async def factory(settings):
            try:
                yield resources
            finally:
                resources.closed = True

        app = create_app(
            Settings(
                _env_file=None, postgres_password="unit-test-only", readiness_timeout_seconds=0.02
            ),
            factory,
        )
        return app, resources

    return build


def test_application_factory_and_cleanup(app_factory):
    app, resources = app_factory()
    assert not hasattr(app.state, "resources")
    with TestClient(app) as client:
        response = client.get("/api/v1/health/live")
        assert response.status_code == 200
        assert response.json()["status"] == "alive"
        assert client.get("/api/v1/health/ready").json()["status"] == "ready"
        assert not resources.closed
    assert resources.closed


@pytest.mark.parametrize("failed", ["postgres", "redis", "checkpoint", "timeout"])
def test_readiness_failures_and_sanitized_envelope(app_factory, failed):
    app, _ = app_factory(failed)
    with TestClient(app) as client:
        response = client.get("/api/v1/health/ready", headers={"X-Request-ID": "unit-request"})
        assert response.status_code == 503
        assert "private" not in response.text
        assert response.json()["error"]["correlation_id"] == "unit-request"
        assert response.headers["X-Request-ID"] == "unit-request"
        assert client.get("/api/v1/health/live").status_code == 200


def test_unhandled_exception_and_invalid_correlation(app_factory):
    app, _ = app_factory()

    @app.get("/test-error")
    async def fail():
        raise RuntimeError("private-api-key")

    @app.get("/test-http-error")
    async def http_fail():
        raise HTTPException(400, "private body")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/test-error", headers={"X-Request-ID": "unsafe value"})
        assert response.status_code == 500
        assert "private" not in response.text
        assert response.json()["error"]["correlation_id"] == response.headers["X-Request-ID"]
        assert response.headers["X-Request-ID"] != "unsafe value"
        assert client.get("/test-http-error").status_code == 400
        assert "private" not in client.get("/missing").text


def test_json_logging_suppresses_exception_and_arguments():
    record = logging.LogRecord(
        "calpilot", logging.ERROR, "", 0, "safe_event", ("private-token",), None
    )
    record.exc_text = "private traceback"
    output = SafeJsonFormatter().format(record)
    assert json.loads(output)["event"] == "safe_event"
    assert "private" not in output
