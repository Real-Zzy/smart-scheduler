"""Request-scoped allowlisted execution events; no prompts or provider bodies."""

import time
from collections.abc import Callable
from contextlib import suppress
from contextvars import ContextVar
from typing import Any

sink: ContextVar[Callable[[str, dict[str, Any]], None] | None] = ContextVar(
    "event_sink", default=None
)


def emit(kind: str, **data: Any) -> None:
    from app.runtime.observability import observer

    observe = observer.get()
    if observe:
        with suppress(Exception):
            observe(kind, data)
    target = sink.get()
    if target:
        target(kind, data)


def started(name: str) -> float:
    emit("tool_start", name=name)
    return time.monotonic()
