"""Bounded in-process turns survive transport disconnect, with explicit shutdown."""

import asyncio
import json
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any
from uuid import UUID, uuid4

from app.domain.time import utc_now
from app.runtime.events import sink
from app.schemas.agent import AgentResponse


class StreamTasks:
    def __init__(self) -> None:
        self.tasks: set[asyncio.Task[None]] = set()

    async def close(self) -> None:
        if self.tasks:
            _, pending = await asyncio.wait(self.tasks, timeout=15)
            for task in pending:
                task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)

    def start(
        self, sid: UUID, rid: UUID, execute: Callable[[], Awaitable[AgentResponse]]
    ) -> AsyncIterator[str]:
        if len(self.tasks) >= 16:
            raise RuntimeError("Stream capacity reached.")
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=128)
        index = 0
        stream_id = uuid4().hex

        def emit(kind: str, data: dict[str, Any]) -> None:
            nonlocal index
            index += 1
            if not queue.full():
                queue.put_nowait(
                    {
                        "event_id": f"{stream_id}:{index}",
                        "request_id": str(rid),
                        "session_id": str(sid),
                        "type": kind,
                        "timestamp": utc_now().isoformat(),
                        "data": data,
                    }
                )

        async def produce() -> None:
            token = sink.set(emit)
            try:
                emit("message_start", {})
                async with asyncio.timeout(180):
                    result = await execute()
                for kind, present in (
                    ("plan_updated", result.plan),
                    ("daily_summary", result.daily_summary),
                    ("booking_list", result.bookings),
                    ("slot_options", result.slots),
                    ("confirmation_required", result.preview),
                    ("recovery_required", result.recovery_info),
                    ("action_result", result.action_state),
                ):
                    if present:
                        emit(kind, {"response": result.model_dump(mode="json")})
                emit(
                    "error" if result.status.value == "error" else "response",
                    {"response": result.model_dump(mode="json")},
                )
            except Exception:
                emit(
                    "error",
                    {
                        "code": "turn_unavailable",
                        "message": (
                            "Connection interrupted or turn unavailable. Check durable history; "
                            "do not repeat an uncertain mutation."
                        ),
                    },
                )
            finally:
                emit("done", {})
                sink.reset(token)

        task = asyncio.create_task(produce())
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

        async def frames() -> AsyncIterator[str]:
            # Disconnect only closes this iterator. The tracked bounded producer persists.
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=10)
                except TimeoutError:
                    if task.done():
                        return
                    yield ": keepalive\n\n"
                    continue
                yield (
                    f"id: {event['event_id']}\nevent: {event['type']}\n"
                    f"data: {json.dumps(event)}\n\n"
                )
                if event["type"] == "done":
                    return

        return frames()
