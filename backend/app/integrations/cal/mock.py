"""Redis-backed deterministic mock scheduler. This module contains no HTTP transport."""

import asyncio
import json
from collections.abc import Callable
from datetime import UTC, datetime, time, timedelta
from typing import Any
from uuid import UUID

from redis.asyncio import Redis

from app.domain.enums import Mode
from app.domain.time import Clock, utc_now
from app.integrations.cal.errors import (
    AvailabilityConflict,
    BookingNotFound,
    InvalidRequest,
    ProviderUnavailable,
    UnsupportedEventType,
)
from app.schemas.scheduling import (
    AccountProfile,
    AvailabilityQuery,
    AvailableSlot,
    Booking,
    BookingFilter,
    BookingPage,
    BookingStatus,
    CancelBookingRequest,
    CreateBookingRequest,
    EventType,
    RescheduleBookingRequest,
    TimeRange,
)

# Compare-and-set fences every mock mutation, even if a lock lease expires.
CAS = """
if redis.call('get', KEYS[1]) == ARGV[1] then
  redis.call('set', KEYS[1], ARGV[2]); return 1
else return 0 end
"""


class MockCalProvider:
    mode = Mode.MOCK

    def __init__(
        self,
        redis: Redis,
        session_id: UUID,
        clock: Clock = utc_now,
        *,
        workspace_id: UUID | None = None,
    ) -> None:
        self.redis, self.clock = redis, clock
        self.key = (
            f"calpilot:mock:workspace:{workspace_id}:scheduler"
            if workspace_id
            else f"calpilot:mock:scheduler:{session_id}"
        )

    async def reset(self) -> None:
        # Reset only this explicitly selected mock session, never live namespaces.
        await self.redis.delete(self.key)

    async def _state(self) -> tuple[bytes, dict[str, Any]]:
        seed = json.dumps({"version": 1, "sequence": 0, "bookings": {}}, sort_keys=True)
        await self.redis.set(self.key, seed, nx=True)
        raw = await self.redis.get(self.key)
        if raw is None:
            raise ProviderUnavailable()
        return raw, json.loads(raw)

    async def get_profile(self) -> AccountProfile:
        return AccountProfile(
            mode=self.mode, id=1, username="mock-founder", timezone="America/New_York"
        )

    async def list_event_types(self) -> tuple[EventType, ...]:
        return (
            EventType(
                mode=self.mode,
                id=1,
                title="Founder meeting",
                duration=30,
                durations=(15, 30, 60),
                owner_ids=(1,),
            ),
            EventType(
                mode=self.mode, id=2, title="Brief introduction", duration=15, owner_ids=(1,)
            ),
            EventType(
                mode=self.mode,
                id=3,
                title="Unsupported group event",
                duration=30,
                supported=False,
                owner_ids=(1,),
                limitation="Group event is unsupported.",
            ),
        )

    async def list_bookings(
        self, status: BookingFilter | None, cursor: str | None, limit: int
    ) -> BookingPage:
        if not 1 <= limit <= 100:
            raise InvalidRequest()
        _, state = await self._state()
        bookings = [Booking.model_validate(value) for value in state["bookings"].values()]
        now = self.clock()
        filters: dict[BookingFilter, Callable[[Booking], bool]] = {
            BookingFilter.CANCELLED: lambda b: b.status == BookingStatus.CANCELLED,
            BookingFilter.UNCONFIRMED: lambda b: b.status == BookingStatus.PENDING,
            BookingFilter.PAST: lambda b: b.end <= now and b.status != BookingStatus.CANCELLED,
            BookingFilter.UPCOMING: lambda b: b.end > now and b.status != BookingStatus.CANCELLED,
            BookingFilter.RECURRING: lambda b: False,
        }
        if status:
            bookings = [b for b in bookings if filters[status](b)]
        bookings.sort(key=lambda b: (b.start, b.uid))
        try:
            offset = int(cursor or "0")
            if offset < 0:
                raise ValueError
        except ValueError:
            raise InvalidRequest() from None
        selected = tuple(bookings[offset : offset + limit])
        more = offset + limit < len(bookings)
        return BookingPage(
            mode=self.mode,
            bookings=selected,
            complete=not more,
            next_cursor=str(offset + limit) if more else None,
        )

    async def get_booking(self, uid: str) -> Booking:
        _, state = await self._state()
        value = state["bookings"].get(uid)
        if value is None:
            raise BookingNotFound()
        return Booking.model_validate(value)

    async def _slots(
        self, query: AvailabilityQuery, state: dict[str, Any]
    ) -> tuple[AvailableSlot, ...]:
        event = next(
            (e for e in await self.list_event_types() if e.id == query.event_type_id), None
        )
        if event is None or not event.supported or not event.supports(query.duration):
            raise UnsupportedEventType()
        bookings = [Booking.model_validate(value) for value in state["bookings"].values()]
        day = query.window.start.date()
        slots = []
        # Synthetic UTC weekdays 09:00-17:00, on quarter-hour boundaries.
        while day <= query.window.end.date():
            if day.weekday() < 5:
                start = datetime.combine(day, time(9), UTC)
                closing = datetime.combine(day, time(17), UTC)
                while start + timedelta(minutes=query.duration) <= closing:
                    end = start + timedelta(minutes=query.duration)
                    if (
                        start > self.clock()
                        and start >= query.window.start
                        and end <= query.window.end
                        and not any(
                            b.uid != query.booking_uid_to_reschedule
                            and b.status in {BookingStatus.ACCEPTED, BookingStatus.PENDING}
                            and b.start < end
                            and b.end > start
                            for b in bookings
                        )
                    ):
                        slots.append(
                            AvailableSlot(
                                mode=self.mode,
                                event_type_id=query.event_type_id,
                                start=start,
                                end=end,
                            )
                        )
                    start += timedelta(minutes=15)
            day += timedelta(days=1)
        return tuple(slots)

    async def get_available_slots(self, query: AvailabilityQuery) -> tuple[AvailableSlot, ...]:
        _, state = await self._state()
        return await self._slots(query, state)

    async def _mutate(
        self, request: CreateBookingRequest | CancelBookingRequest | RescheduleBookingRequest
    ) -> Booking:
        for _ in range(8):
            raw, state = await self._state()
            result: Booking
            if isinstance(request, CreateBookingRequest):
                query = AvailabilityQuery(
                    event_type_id=request.event_type_id,
                    window=TimeRange(
                        start=request.start, end=request.start + timedelta(minutes=request.duration)
                    ),
                    duration=request.duration,
                )
                if not await self._slots(query, state):
                    raise AvailabilityConflict()
                state["sequence"] += 1
                uid = f"mock-{state['sequence']}"
                result = Booking(
                    mode=self.mode,
                    uid=uid,
                    event_type_id=request.event_type_id,
                    start=request.start,
                    end=query.window.end,
                    status=BookingStatus.ACCEPTED,
                    attendees=(request.attendee,),
                    guests=request.guests,
                    host_ids=(1,),
                    title="Synthetic test meeting",
                )
            else:
                value = state["bookings"].get(request.uid)
                if value is None:
                    raise BookingNotFound()
                old = Booking.model_validate(value)
                if old.status not in {BookingStatus.ACCEPTED, BookingStatus.PENDING}:
                    raise InvalidRequest()
                if isinstance(request, CancelBookingRequest):
                    result = old.model_copy(update={"status": BookingStatus.CANCELLED})
                else:
                    query = AvailabilityQuery(
                        event_type_id=old.event_type_id,
                        window=TimeRange(
                            start=request.start,
                            end=request.start + timedelta(minutes=request.duration),
                        ),
                        duration=request.duration,
                        booking_uid_to_reschedule=old.uid,
                    )
                    if not await self._slots(query, state):
                        raise AvailabilityConflict()
                    state["sequence"] += 1
                    uid = f"mock-{state['sequence']}"
                    state["bookings"][old.uid] = old.model_copy(
                        update={"status": BookingStatus.CANCELLED, "replacement_uid": uid}
                    ).model_dump(mode="json")
                    result = old.model_copy(
                        update={
                            "uid": uid,
                            "start": request.start,
                            "end": query.window.end,
                            "previous_uid": old.uid,
                            "replacement_uid": None,
                        }
                    )
            state["bookings"][result.uid] = result.model_dump(mode="json")
            # Redis-py exposes both synchronous and asynchronous eval signatures.
            from collections.abc import Awaitable
            from typing import cast

            if await cast(
                Awaitable[int],
                self.redis.eval(CAS, 1, self.key, raw, json.dumps(state, sort_keys=True)),
            ):
                return result
            await asyncio.sleep(0)
        raise AvailabilityConflict()

    async def create_booking(
        self, request: CreateBookingRequest, *, explicit_length: bool = False
    ) -> Booking:
        return await self._mutate(request)

    async def cancel_booking(self, request: CancelBookingRequest) -> Booking:
        return await self._mutate(request)

    async def reschedule_booking(
        self, request: RescheduleBookingRequest, *, explicit_length: bool = False
    ) -> Booking:
        return await self._mutate(request)
