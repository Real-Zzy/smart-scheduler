"""Minimal external transport schemas. Extra Cal.com fields are deliberately ignored."""

from datetime import date
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, PositiveInt

from app.schemas.scheduling import BookingStatus
from app.schemas.working_hours import ClockText, Weekday


class External(BaseModel):
    model_config = ConfigDict(extra="ignore", hide_input_in_errors=True)


class ProfileData(External):
    id: PositiveInt
    username: str | None = None
    timeZone: str | None = None


class ProfileEnvelope(External):
    status: Literal["success"]
    data: ProfileData


class HostData(External):
    id: PositiveInt


class FieldData(External):
    field: str = "custom"
    slug: str | None = None
    required: bool = False
    hidden: bool = False


class EventTypeData(External):
    scheduleId: PositiveInt | None = None
    slug: str | None = None
    id: PositiveInt
    title: str
    lengthInMinutes: PositiveInt
    lengthInMinutesOptions: list[PositiveInt] | None = None
    ownerId: int | None = None
    description: str | None = None
    teamId: int | None = None
    parentId: int | None = None
    hosts: list[HostData] = Field(default_factory=list)
    bookingFields: list[FieldData] = Field(default_factory=list)
    recurrence: dict[str, object] | None = None
    seats: dict[str, object] | None = None
    schedulingType: str | None = None
    isInstantEvent: bool = False
    requiresBookerEmailVerification: bool = False
    price: int = 0


class EventTypeEnvelope(External):
    status: Literal["success"]
    data: EventTypeData


class EventTypesEnvelope(External):
    status: Literal["success"]
    data: list[EventTypeData]


class AttendeeData(External):
    name: str
    email: str
    timeZone: str


class BookingData(External):
    uid: str
    eventTypeId: PositiveInt
    status: BookingStatus
    start: AwareDatetime
    end: AwareDatetime
    attendees: list[AttendeeData]
    guests: list[str] = Field(default_factory=list)
    hosts: list[HostData]
    title: str = ""
    rescheduledFromUid: str | None = None
    rescheduledToUid: str | None = None


class BookingEnvelope(External):
    status: Literal["success"]
    data: BookingData


class CursorMeta(External):
    hasMore: bool = Field(strict=True)
    nextCursor: str | None


class BookingListEnvelope(External):
    status: Literal["success"]
    data: list[BookingData]
    pagination: CursorMeta


class SlotData(External):
    start: AwareDatetime
    end: AwareDatetime


class SlotsEnvelope(External):
    status: Literal["success"]
    data: dict[str, list[SlotData]]


class ScheduleRuleData(External):
    days: tuple[Weekday, ...]
    startTime: ClockText
    endTime: ClockText


class ScheduleOverrideData(External):
    date: date
    startTime: ClockText
    endTime: ClockText


class ScheduleData(External):
    id: PositiveInt
    ownerId: PositiveInt
    name: str
    timeZone: str
    isDefault: bool = Field(strict=True)
    availability: list[ScheduleRuleData]
    overrides: list[ScheduleOverrideData]


class ScheduleEnvelope(External):
    status: Literal["success"]
    data: ScheduleData | None
