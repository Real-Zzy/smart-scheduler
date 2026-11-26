"""Async Alembic environment; serialize upgrades using a PostgreSQL advisory lock."""

import asyncio

from alembic import context
from sqlalchemy import Connection, pool, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import load_settings
from app.db.models import Base

config = context.config


def apply(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


async def online() -> None:
    engine = create_async_engine(
        load_settings().database_url, poolclass=pool.NullPool, hide_parameters=True
    )
    try:
        async with engine.connect() as connection:
            # Session-level lock serializes migrations across separate invocations.
            await connection.execute(text("SELECT pg_advisory_lock(70611001)"))
            await connection.commit()
            try:
                await connection.run_sync(apply)
            finally:
                await connection.execute(text("SELECT pg_advisory_unlock(70611001)"))
                await connection.commit()
    finally:
        await engine.dispose()


if context.is_offline_mode():
    context.configure(
        url=load_settings().database_url,
        target_metadata=Base.metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(online())
