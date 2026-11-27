"""Finite typed application tools. No raw mutation, network or credential tool exists."""

import logging
import time
from datetime import datetime
from typing import Any

from app.domain.time import Clock
from app.runtime.events import emit
from app.schemas.agent import BookingReference, CandidateBooking, ToolResult
from app.schemas.scheduling import Booking, BookingFilter, BookingQuery, TimeRange
from app.services.scheduling import SchedulingServices


class SchedulingTools:
    def __init__(self, services: SchedulingServices) -> None:
        self.services = services
        self.results: list[ToolResult] = []
        self.started: dict[str, float] = {}

    def start(self, name: str) -> None:
        self.started[name] = time.monotonic()
        emit("tool_start", name=name)
        logging.getLogger("calpilot").info("tool_started", extra={"tool": name})

    async def get_booking(self, uid: str) -> Booking:
        self.start("get_booking")
        booking = await self.services.bookings.get(uid)
        self.record("get_booking", 1)
        return booking

    def record(
        self, name: str, count: int = 0, complete: bool = True, limitation: str | None = None
    ) -> None:
        event_name = "prepare_action" if name.startswith("prepare_") else name
        started = self.started.pop(event_name, None)
        timing = (
            {"duration_ms": round((time.monotonic() - started) * 1000, 3)}
            if started is not None
            else {}
        )
        emit("tool_end", name=event_name, count=count, complete=complete, **timing)
        self.results.append(
            ToolResult(name=name, count=count, complete=complete, limitation=limitation)
        )
        logging.getLogger("calpilot").info("tool_completed", extra={"tool": name, "count": count})

    async def list_bookings(
        self, window: TimeRange | None = None, statuses: tuple[BookingFilter, ...] = ()
    ) -> list[Booking]:
        self.start("list_bookings")
        page = await self.services.bookings.list(BookingQuery(window=window, statuses=statuses))
        self.record("list_bookings", len(page.bookings), page.complete, page.limitation)
        return list(page.bookings)


def candidates(bookings: list[Booking]) -> list[CandidateBooking]:
    return [
        CandidateBooking(candidate_id=b.uid, ordinal=i, booking=b)
        for i, b in enumerate(bookings, 1)
    ]


def resolve_entity(
    reference: BookingReference,
    bookings: list[Booking],
    latest: Booking | None,
    previous_candidates: list[Booking],
    expires: str | None,
    clock: Clock,
) -> list[Booking]:
    if reference.pronoun:
        return [latest] if latest is not None else []
    if reference.ordinal:
        if not expires or datetime.fromisoformat(expires) <= clock():
            raise ValueError("Those meeting candidates have expired. Please list them again.")
        index = reference.ordinal - 1
        if index >= len(previous_candidates):
            raise ValueError("Choose a number from the most recently displayed meeting list.")
        return [previous_candidates[index]]
    selected = bookings
    if reference.attendee:
        selected = [
            b
            for b in selected
            if any(
                reference.attendee.casefold() in a.name.casefold()
                or reference.attendee.casefold() == a.email.casefold()
                for a in b.attendees
            )
        ]
    if reference.text:
        selected = [b for b in selected if reference.text.casefold() in b.title.casefold()]
    return selected


def merge(old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    result = dict(old)
    for key, value in new.items():
        if value is None or value == {} or value == []:
            continue
        result[key] = merge(result.get(key) or {}, value) if isinstance(value, dict) else value
    return result
