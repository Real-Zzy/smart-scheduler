"""Cancellation retrieval and state validation reuse BookingService."""

from app.integrations.cal.errors import InvalidRequest
from app.schemas.scheduling import Booking, BookingStatus, CancelBookingRequest
from app.services.bookings import BookingService


class CancellationService:
    def __init__(self, bookings: BookingService) -> None:
        self.bookings = bookings

    async def validate(self, request: CancelBookingRequest) -> Booking:
        result = await self.bookings.get(request.uid)
        await self.bookings.events.supported(result.event_type_id)
        if result.status not in {BookingStatus.ACCEPTED, BookingStatus.PENDING}:
            raise InvalidRequest()
        return result
