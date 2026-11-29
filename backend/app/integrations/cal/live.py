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
    EventTypeData,
    EventTypeEnvelope,
    EventTypesEnvelope,
    ProfileEnvelope,
    ScheduleEnvelope,
    SlotsEnvelope,
)
from app.integrations.cal.errors import (
    InvalidRequest,
    MalformedResponse,
    PermissionFailure,
    UncertainMutation,
)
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
    CreateEventTypeRequest,
    EventType,
    RescheduleBookingRequest,
    UpdateEventTypeRequest,
)
from app.schemas.working_hours import AvailabilitySchedule, DateHoursRule, WeeklyHoursRule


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

    async def get_default_schedule(self) -> AvailabilitySchedule | None:
        return self._schedule(await self.client.request(Operation.DEFAULT_SCHEDULE))

    def _schedule(self, value: dict[str, Any]) -> AvailabilitySchedule | None:
        data = parse(ScheduleEnvelope, value).data
        if data is None:
            return None
        try:
            return AvailabilitySchedule(
                id=data.id,
                owner_id=data.ownerId,
                mode=self.mode,
                name=data.name,
                timezone=data.timeZone,
                is_default=data.isDefault,
                availability=tuple(
                    WeeklyHoursRule(days=r.days, start=r.startTime, end=r.endTime)
                    for r in data.availability
                ),
                overrides=tuple(
                    DateHoursRule(date=r.date, start=r.startTime, end=r.endTime)
                    for r in data.overrides
                ),
            )
        except ValueError:
            raise MalformedResponse() from None

    async def get_event_schedule(self, identity: int) -> AvailabilitySchedule | None:
        data = parse(
            EventTypeEnvelope, await self.client.request(Operation.EVENT_TYPE, uid=str(identity))
        ).data
        event = self._event_type(data)
        if event.id != identity or not event.editable:
            raise PermissionFailure()
        # Omission is not evidence of default binding. Only explicit null selects default.
        if "scheduleId" not in data.model_fields_set:
            raise MalformedResponse()
        schedule = (
            await self.get_default_schedule()
            if data.scheduleId is None
            else self._schedule(
                await self.client.request(Operation.SCHEDULE, uid=str(data.scheduleId))
            )
        )
        if schedule is not None and (
            schedule.owner_id != event.owner_id
            or (data.scheduleId is not None and schedule.id != data.scheduleId)
            or (data.scheduleId is None and not schedule.is_default)
        ):
            raise PermissionFailure()
        return schedule

    def _event_type(self, event: EventTypeData) -> EventType:
        recurring = bool(event.recurrence) and not (event.recurrence or {}).get("disabled", False)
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
        return EventType(
            mode=self.mode,
            id=event.id,
            title=event.title,
            description=event.description or "",
            slug=event.slug,
            owner_id=event.ownerId,
            editable=bool(supported and event.ownerId and not event.teamId and not event.parentId),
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

    async def list_event_types(self) -> tuple[EventType, ...]:
        data = parse(EventTypesEnvelope, await self.client.request(Operation.EVENT_TYPES)).data
        return tuple(self._event_type(event) for event in data)

    async def get_event_type(self, identity: int) -> EventType:
        data = parse(
            EventTypeEnvelope, await self.client.request(Operation.EVENT_TYPE, uid=str(identity))
        ).data
        return self._event_type(data)

    async def update_event_type(self, request: UpdateEventTypeRequest) -> EventType:
        value = await self.client.request(
            Operation.UPDATE_EVENT_TYPE,
            uid=str(request.event_type_id),
            body={
                "title": request.title,
                "description": request.description,
                "lengthInMinutes": request.duration,
                "lengthInMinutesOptions": list(request.durations),
            },
        )
        try:
            return self._event_type(parse(EventTypeEnvelope, value, mutation=True).data)
        except ValueError:
            raise UncertainMutation() from None

    async def create_event_type(self, request: CreateEventTypeRequest) -> EventType:
        value = await self.client.request(
            Operation.CREATE_EVENT_TYPE,
            body={
                "title": request.title,
                "description": request.description,
                "slug": request.slug,
                "lengthInMinutes": request.duration,
                "lengthInMinutesOptions": list(request.durations),
            },
        )
        try:
            return self._event_type(parse(EventTypeEnvelope, value, mutation=True).data)
        except ValueError:
            raise UncertainMutation() from None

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
