"""Cal.com normalization behind the finite scheduling port."""

from typing import Any

from pydantic import BaseModel, ValidationError

from app.domain.enums import Mode
from app.domain.time import timezone
from app.integrations.cal.client import CalClient, Operation, safe_uid
from app.integrations.cal.contracts import (
    BookingData,
    BookingEnvelope,
    BookingListEnvelope,
    EventTypesEnvelope,
    ProfileEnvelope,
    SlotsEnvelope,
)
from app.integrations.cal.errors import InvalidRequest, MalformedResponse, UncertainMutation
from app.schemas.scheduling import (
    AccountProfile,
    AvailabilityQuery,
    AvailableSlot,
    Booking,
    BookingAttendee,
    BookingFilter,
    BookingPage,
    CancelBookingRequest,
    CreateBookingRequest,
    EventType,
    RescheduleBookingRequest,
)


def parse[T: BaseModel](schema: type[T], value: object, *, mutation: bool = False) -> T:
    try:
        return schema.model_validate(value)
    except ValidationError:
        raise (UncertainMutation() if mutation else MalformedResponse()) from None


def booking(data: BookingData) -> Booking:
    try:
        return Booking(
            mode=Mode.LIVE,
            uid=data.uid,
            event_type_id=data.eventTypeId,
            status=data.status,
            start=data.start,
            end=data.end,
            title=data.title,
            host_ids=tuple(host.id for host in data.hosts),
            guests=tuple(dict.fromkeys(x.casefold() for x in data.guests)),
            attendees=tuple(
                BookingAttendee(name=a.name, email=a.email, timezone=a.timeZone)
                for a in data.attendees
            ),
            previous_uid=data.rescheduledFromUid,
            replacement_uid=data.rescheduledToUid,
        )
    except (ValidationError, ValueError):
        raise MalformedResponse() from None


class LiveCalProvider:
    mode = Mode.LIVE

    def __init__(self, client: CalClient, fallback_timezone: str = "UTC") -> None:
        timezone(fallback_timezone)
        self.client, self.fallback_timezone = client, fallback_timezone

    async def get_profile(self) -> AccountProfile:
        data = parse(ProfileEnvelope, await self.client.request(Operation.PROFILE)).data
        try:
            return AccountProfile(
                mode=self.mode,
                id=data.id,
                username=data.username,
                timezone=data.timeZone or self.fallback_timezone,
            )
        except ValueError:
            raise MalformedResponse() from None

    async def list_event_types(self) -> tuple[EventType, ...]:
        data = parse(EventTypesEnvelope, await self.client.request(Operation.EVENT_TYPES)).data
        result = []
        for event in data:
            recurring = bool(event.recurrence) and not (event.recurrence or {}).get(
                "disabled", False
            )
            seated = bool(event.seats) and not (event.seats or {}).get("disabled", False)
            # Cal.com fills hidden fields itself; the attendee supplies name and email.
            caller_fields = tuple(
                f
                for f in event.bookingFields
                if f.required and not f.hidden and f.field not in {"name", "email"}
            )
            unsupported_fields = any(f.field not in {"location", "custom"} for f in caller_fields)
            supported = not (
                recurring
                or seated
                or event.schedulingType
                or event.isInstantEvent
                or event.requiresBookerEmailVerification
                or event.price
                or unsupported_fields
            )
            result.append(
                EventType(
                    mode=self.mode,
                    id=event.id,
                    title=event.title,
                    duration=event.lengthInMinutes,
                    durations=tuple(event.lengthInMinutesOptions or ()),
                    owner_ids=tuple(h.id for h in event.hosts)
                    or ((event.ownerId,) if event.ownerId else ()),
                    required_fields=tuple(f.slug for f in caller_fields if f.slug is not None),
                    supported=supported,
                    limitation=None
                    if supported
                    else "Only ordinary non-recurring individual event types are supported.",
                )
            )
        return tuple(result)

    async def list_bookings(
        self, status: BookingFilter | None, cursor: str | None, limit: int
    ) -> BookingPage:
        if not 1 <= limit <= 100 or (cursor is not None and (not cursor or len(cursor) > 4096)):
            raise InvalidRequest()
        params: dict[str, str | int] = {"limit": limit}
        if status:
            params["status"] = status.value
        if cursor:
            params["cursor"] = cursor
        value = parse(
            BookingListEnvelope, await self.client.request(Operation.BOOKINGS, params=params)
        )
        meta = value.pagination
        if (meta.hasMore and not meta.nextCursor) or (
            not meta.hasMore and meta.nextCursor is not None
        ):
            raise MalformedResponse()
        return BookingPage(
            mode=self.mode,
            bookings=tuple(booking(b) for b in value.data),
            complete=not meta.hasMore,
            next_cursor=meta.nextCursor,
        )

    async def get_booking(self, uid: str) -> Booking:
        return booking(
            parse(
                BookingEnvelope, await self.client.request(Operation.BOOKING, uid=safe_uid(uid))
            ).data
        )

    async def get_available_slots(self, query: AvailabilityQuery) -> tuple[AvailableSlot, ...]:
        params: dict[str, str | int] = {
            "eventTypeId": query.event_type_id,
            "start": query.window.start.isoformat(),
            "end": query.window.end.isoformat(),
            "timeZone": query.timezone,
            "format": "range",
            "duration": query.duration,
        }
        if query.booking_uid_to_reschedule:
            params["bookingUidToReschedule"] = query.booking_uid_to_reschedule
        value = parse(SlotsEnvelope, await self.client.request(Operation.SLOTS, params=params))
        try:
            return tuple(
                sorted(
                    (
                        AvailableSlot(
                            mode=self.mode,
                            event_type_id=query.event_type_id,
                            start=s.start,
                            end=s.end,
                        )
                        for slots in value.data.values()
                        for s in slots
                    ),
                    key=lambda slot: slot.start,
                )
            )
        except ValueError:
            raise MalformedResponse() from None

    async def _mutate(
        self, operation: Operation, body: dict[str, Any], uid: str | None = None
    ) -> Booking:
        value = await self.client.request(operation, body=body, uid=uid)
        try:
            return booking(parse(BookingEnvelope, value, mutation=True).data)
        except MalformedResponse:
            raise UncertainMutation() from None

    async def create_booking(
        self, request: CreateBookingRequest, *, explicit_length: bool = False
    ) -> Booking:
        body: dict[str, Any] = {
            "eventTypeId": request.event_type_id,
            "start": request.start.isoformat(),
            "attendee": {
                "name": request.attendee.name,
                "email": request.attendee.email,
                "timeZone": request.attendee.timezone,
                "language": "en",
            },
            "bookingFieldsResponses": request.fields,
        }
        if request.guests:
            body["guests"] = list(request.guests)
        if explicit_length:
            body["lengthInMinutes"] = request.duration
        return await self._mutate(Operation.CREATE, body)

    async def cancel_booking(self, request: CancelBookingRequest) -> Booking:
        return await self._mutate(
            Operation.CANCEL, {"cancellationReason": request.reason}, request.uid
        )

    async def reschedule_booking(
        self, request: RescheduleBookingRequest, *, explicit_length: bool = False
    ) -> Booking:
        body: dict[str, Any] = {
            "start": request.start.isoformat(),
            "reschedulingReason": request.reason,
        }
        if explicit_length:
            body["lengthInMinutes"] = request.duration
        return await self._mutate(Operation.RESCHEDULE, body, request.uid)
