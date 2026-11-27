"""Finite internal provider port. Agent/application callers use authorized services."""

from typing import Protocol

from app.domain.enums import Mode
from app.schemas.scheduling import (
    AccountProfile,
    AvailabilityQuery,
    AvailableSlot,
    Booking,
    BookingFilter,
    BookingPage,
    CancelBookingRequest,
    CreateBookingRequest,
    EventType,
    RescheduleBookingRequest,
)


class SchedulingProvider(Protocol):
    mode: Mode

    async def get_profile(self) -> AccountProfile: ...
    async def list_event_types(self) -> tuple[EventType, ...]: ...
    async def list_bookings(
        self, status: BookingFilter | None, cursor: str | None, limit: int
    ) -> BookingPage: ...
    async def get_booking(self, uid: str) -> Booking: ...
    async def get_available_slots(self, query: AvailabilityQuery) -> tuple[AvailableSlot, ...]: ...
    # Cal.com rejects lengthInMinutes unless the event type offers several lengths.
    async def create_booking(
        self, request: CreateBookingRequest, *, explicit_length: bool = False
    ) -> Booking: ...
    async def cancel_booking(self, request: CancelBookingRequest) -> Booking: ...
    async def reschedule_booking(
        self, request: RescheduleBookingRequest, *, explicit_length: bool = False
    ) -> Booking: ...
