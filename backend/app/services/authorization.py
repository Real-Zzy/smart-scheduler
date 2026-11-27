"""Trusted terminal authorization adapter; no boolean confirmation application API."""

import json
import sys
from collections.abc import Callable

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain.enums import ActionState
from app.integrations.cal.errors import AuthorizationFailure
from app.repositories.actions import ActionRepository
from app.schemas.scheduling import PreparedOperation


async def approve_interactively(
    prepared: PreparedOperation, sessions: async_sessionmaker[AsyncSession]
) -> bool:
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise AuthorizationFailure()
    return await _approve(prepared, sessions, input, print)


async def _approve(
    prepared: PreparedOperation,
    sessions: async_sessionmaker[AsyncSession],
    read: Callable[[str], str],
    write: Callable[[str], None],
) -> bool:
    # Internal trusted-I/O seam for offline tests. Never expose it as an Agent tool.
    async with sessions() as db:
        action = await ActionRepository(db).get(
            prepared.action_id, prepared.session_id, prepared.mode
        )
        if action is None or action.payload_hash != prepared.payload_hash:
            raise AuthorizationFailure()
        payload = action.payload
    write(
        json.dumps(
            {
                "action_id": str(prepared.action_id),
                "mode": prepared.mode.value,
                "payload_hash": prepared.payload_hash,
                "expires_at": prepared.expires_at.isoformat(),
                "operation": payload,
            },
            indent=2,
        )
    )
    expected = f"CONFIRM {prepared.action_id}"
    if read(f"Type '{expected}' to authorize this exact operation: ").strip() != expected:
        async with sessions() as db, db.begin():
            await ActionRepository(db).transition(
                prepared.action_id,
                prepared.session_id,
                prepared.mode,
                ActionState.PENDING,
                ActionState.REJECTED,
            )
        return False
    # No transaction/connection was held while waiting for the human.
    async with sessions() as db, db.begin():
        return await ActionRepository(db).confirm(
            prepared.action_id,
            prepared.session_id,
            prepared.mode,
            payload,
            explicit_authorization=True,
        )
