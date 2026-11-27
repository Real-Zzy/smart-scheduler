"""Reschedule preserves original event identity and uses fresh exclusion-aware slots."""

from datetime import timedelta

from app.integrations.cal.errors import InvalidRequest
from app.schemas.scheduling import (
    AvailabilityQuery,
    Booking,
    BookingStatus,
    RescheduleBookingRequest,
    TimeRange,
)
from app.services.availability import AvailabilityService
from app.services.bookings import BookingService


class RescheduleService:
    def __init__(self, bookings: BookingService, availability: AvailabilityService) -> None:
        self.bookings, self.availability = bookings, availability

    async def validate(self, request: RescheduleBookingRequest) -> Booking:
        result = await self.bookings.get(request.uid)
        if result.status not in {BookingStatus.ACCEPTED, BookingStatus.PENDING}:
            raise InvalidRequest()
        await self.availability.require_slot(
            AvailabilityQuery(
                event_type_id=result.event_type_id,
                window=TimeRange(
                    start=request.start, end=request.start + timedelta(minutes=request.duration)
                ),
                duration=request.duration,
                booking_uid_to_reschedule=result.uid,
            )
        )
        return result
