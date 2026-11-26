"""Real infrastructure only: create/drop only a uniquely named owned test database."""

import os
import re
import subprocess
from uuid import uuid4

import asyncpg
import pytest
import pytest_asyncio

from app.core.config import Settings
from app.db.database import Database


@pytest.fixture(scope="session")
def infrastructure_settings():
    if os.getenv("CALPILOT_INTEGRATION") != "1":
        pytest.fail(
            "Integration tests require CALPILOT_INTEGRATION=1 and isolated test infrastructure."
        )
    return Settings(
        _env_file=None,
        app_env="test",
        app_mode="mock",
        postgres_host=os.getenv("TEST_POSTGRES_HOST", "127.0.0.1"),
        postgres_port=int(os.getenv("TEST_POSTGRES_PORT", "55432")),
        postgres_db="calpilot_test",
        postgres_user="calpilot_test",
        postgres_password="isolated-test-only",
        redis_url=os.getenv("TEST_REDIS_URL", "redis://127.0.0.1:56379/0"),
    )


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def database_settings(infrastructure_settings):
    base = infrastructure_settings
    admin = await asyncpg.connect(
        host=base.postgres_host,
        port=base.postgres_port,
        user=base.postgres_user,
        password=base.postgres_password.get_secret_value(),
        database="calpilot_test",
        timeout=5,
    )
    name = "calpilot_test_" + uuid4().hex
    assert re.fullmatch(r"calpilot_test_[0-9a-f]{32}", name)
    await admin.execute(f'CREATE DATABASE "{name}"')
    selected = base.model_copy(update={"postgres_db": name})
    try:
        yield selected
    finally:
        # This database was created by this fixture, never supplied by the owner.
        await admin.execute(f'DROP DATABASE "{name}" WITH (FORCE)')
        await admin.close()


def migration(settings, *arguments):
    env = os.environ | {
        "CALPILOT_ENV_FILE": "/dev/null",
        "APP_ENV": "test",
        "APP_MODE": "mock",
        "POSTGRES_HOST": settings.postgres_host,
        "POSTGRES_PORT": str(settings.postgres_port),
        "POSTGRES_DB": settings.postgres_db,
        "POSTGRES_USER": settings.postgres_user,
        "POSTGRES_PASSWORD": settings.postgres_password.get_secret_value(),
        "PYTHONPATH": "backend",
    }
    completed = subprocess.run(
        ["uv", "run", "--locked", "alembic", "-c", "backend/alembic.ini", *arguments],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert completed.returncode == 0, "Migration command failed; sensitive output suppressed."


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def database(database_settings):
    migration(database_settings, "upgrade", "head")
    migration(database_settings, "upgrade", "head")
    migration(database_settings, "check")
    migration(database_settings, "downgrade", "base")
    migration(database_settings, "upgrade", "head")
    db = Database(database_settings)
    try:
        await db.ping()
        yield db
    finally:
        await db.close()
