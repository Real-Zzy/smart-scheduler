"""Application scheduling contracts, independent of provider-specific JSON envelopes."""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Annotated, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domain.enums import ActionState, ActionType, Mode
from app.domain.time import timezone, to_utc

Identifier = Annotated[int, Field(strict=True, gt=0)]
Uid = Annotated[str, Field(min_length=1, max_length=200, pattern=r"^[A-Za-z0-9_-]+$")]


class Contract(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)


class BookingStatus(StrEnum):
    ACCEPTED = "accepted"
    PENDING = "pending"
    CANCELLED = "cancelled"
    REJECTED = "rejected"
    AWAITING_HOST = "awaiting_host"


class BookingFilter(StrEnum):
    UPCOMING = "upcoming"
    PAST = "past"
    CANCELLED = "cancelled"
    UNCONFIRMED = "unconfirmed"
    RECURRING = "recurring"


class AccountProfile(Contract):
    mode: Mode
    id: Identifier
    timezone: str
    username: str | None = None

    @field_validator("timezone")
    @classmethod
    def validate_zone(cls, value: str) -> str:
        timezone(value)
        return value


class EventTypeSettings(Contract):
    title: Annotated[str, Field(min_length=1, max_length=200)]
    description: Annotated[str, Field(max_length=5000)]
    duration: Annotated[int, Field(strict=True, ge=1, le=1440)]
    durations: tuple[Annotated[int, Field(strict=True, ge=1, le=1440)], ...] = Field(
        min_length=1, max_length=20
    )

    @field_validator("title")
    @classmethod
    def nonblank_title(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("The event type name must not be blank.")
        return value.strip()

    @model_validator(mode="after")
    def default_in_options(self) -> EventTypeSettings:
        if self.duration not in self.durations or len(set(self.durations)) != len(self.durations):
            raise ValueError("Allowed durations must be unique and include the default duration.")
        object.__setattr__(self, "durations", tuple(sorted(self.durations)))
        return self


class CreateEventTypeRequest(EventTypeSettings):
    slug: Annotated[str, Field(min_length=1, max_length=100, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")]


class UpdateEventTypeRequest(EventTypeSettings):
    event_type_id: Identifier


class EventType(Contract):
    mode: Mode
    id: Identifier
    title: str
    duration: Annotated[int, Field(gt=0)]
    durations: tuple[Annotated[int, Field(gt=0)], ...] = ()
    owner_ids: tuple[int, ...] = ()
    supported: bool = True
    required_fields: tuple[str, ...] = ()
    description: str = ""
    slug: str | None = None
    owner_id: Identifier | None = None
    editable: bool = False

    def settings(self) -> EventTypeSettings:
        return EventTypeSettings(
            title=self.title,
            description=self.description,
            duration=self.duration,
            durations=self.durations or (self.duration,),
        )

    def creation_settings(self) -> CreateEventTypeRequest:
        if self.slug is None:
            raise ValueError("The event type slug could not be verified.")
        return CreateEventTypeRequest(**self.settings().model_dump(), slug=self.slug)

    limitation: str | None = None

    def supports(self, duration: int) -> bool:
        return duration in (self.durations or (self.duration,))


class BookingAttendee(Contract):
    name: Annotated[str, Field(min_length=1, max_length=200)]
    email: Annotated[str, Field(min_length=3, max_length=254)]
    timezone: str

    @field_validator("email")
    @classmethod
    def email_address(cls, value: str) -> str:
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("A valid attendee email is required.")
        return value

    @field_validator("timezone")
    @classmethod
    def valid_zone(cls, value: str) -> str:
        timezone(value)
        return value


class TimeRange(Contract):
    start: AwareDatetime
    end: AwareDatetime

    @field_validator("start", "end")
    @classmethod
    def utc(cls, value: datetime) -> datetime:
        return to_utc(value)

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if self.end <= self.start:
            raise ValueError("The end must follow the start.")
        return self

    @property
    def minutes(self) -> float:
        return (self.end - self.start).total_seconds() / 60

    def overlaps(self, other: TimeRange) -> bool:
        return self.start < other.end and self.end > other.start


class AvailableSlot(TimeRange):
    mode: Mode
    event_type_id: Identifier


class Booking(TimeRange):
    mode: Mode
    uid: Uid
    event_type_id: Identifier
    status: BookingStatus
    attendees: tuple[BookingAttendee, ...]
    guests: tuple[str, ...] = ()
    host_ids: tuple[int, ...]
    title: str = ""
    previous_uid: Uid | None = None
    replacement_uid: Uid | None = None


class BookingQuery(Contract):
    window: TimeRange | None = None
    statuses: tuple[BookingFilter, ...] = ()
    page_size: Annotated[int, Field(ge=1, le=100)] = 50
    max_pages: Annotated[int, Field(ge=1, le=100)] = 10


class BookingPage(Contract):
    mode: Mode
    bookings: tuple[Booking, ...] = ()
    complete: bool = True
    next_cursor: str | None = None
    limitation: str | None = None


class AvailabilityQuery(Contract):
    event_type_id: Identifier
    window: TimeRange
    duration: Annotated[int, Field(gt=0, le=1440)]
    timezone: str = "UTC"
    booking_uid_to_reschedule: Uid | None = None

    @field_validator("timezone")
    @classmethod
    def zone(cls, value: str) -> str:
        timezone(value)
        return value

    @model_validator(mode="after")
    def bounded(self) -> Self:
        if self.window.end - self.window.start > timedelta(days=31):
            raise ValueError("Availability queries are limited to 31 days.")
        return self


class CreateBookingRequest(Contract):
    event_type_id: Identifier
    start: AwareDatetime
    duration: Annotated[int, Field(gt=0, le=1440)]
    attendee: BookingAttendee
    fields: dict[str, str | int | bool] = Field(default_factory=dict)
    guests: tuple[str, ...] = Field(default=(), max_length=10)

    @field_validator("guests")
    @classmethod
    def valid_guests(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(
            dict.fromkeys(BookingAttendee.email_address(x.strip().casefold()) for x in values)
        )

    @model_validator(mode="after")
    def distinct_primary(self) -> Self:
        object.__setattr__(
            self, "guests", tuple(x for x in self.guests if x != self.attendee.email.casefold())
        )
        return self

    @field_validator("start")
    @classmethod
    def utc(cls, value: datetime) -> datetime:
        return to_utc(value)


class CancelBookingRequest(Contract):
    uid: Uid
    reason: Annotated[str, Field(max_length=500)] = "Requested by account owner"


class RescheduleBookingRequest(Contract):
    uid: Uid
    start: AwareDatetime
    duration: Annotated[int, Field(gt=0, le=1440)]
    reason: Annotated[str, Field(max_length=500)] = "Requested by account owner"

    @field_validator("start")
    @classmethod
    def utc(cls, value: datetime) -> datetime:
        return to_utc(value)


class PreparedOperation(Contract):
    action_id: UUID
    session_id: UUID
    mode: Mode
    kind: ActionType
    payload_hash: str
    expires_at: AwareDatetime


class SchedulingOperationResult(Contract):
    action_id: UUID
    mode: Mode
    state: ActionState
    booking: Booking | None = None
    event_type: EventType | None = None
    error_code: str | None = None


class EventTypeMatch(Contract):
    mode: Mode
    matches: tuple[EventType, ...]
    alternatives: tuple[EventType, ...]
    limitation: str | None = None
