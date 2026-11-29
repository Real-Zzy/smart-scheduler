"""Read-only weekly working hours, separate from verified bookable slots."""

from datetime import date
from typing import Annotated, Literal

from pydantic import Field, field_validator, model_validator

from app.domain.enums import Mode
from app.domain.time import timezone
from app.schemas.scheduling import Contract, Identifier

Weekday = Literal["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
WEEKDAYS: tuple[Weekday, ...] = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)
ClockText = Annotated[str, Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$|^24:00$")]


class WorkingPeriod(Contract):
    start: ClockText
    end: ClockText

    @model_validator(mode="after")
    def ordered(self) -> "WorkingPeriod":
        # A zero-length midnight override contains no working period.
        if self.start >= self.end and (self.start, self.end) != ("00:00", "00:00"):
            raise ValueError("Working hours must be ordered within a local day.")
        return self


class WeeklyHoursRule(WorkingPeriod):
    days: tuple[Weekday, ...] = Field(min_length=1, max_length=7)

    @model_validator(mode="after")
    def valid_weekly_rule(self) -> "WeeklyHoursRule":
        if self.start == self.end or len(set(self.days)) != len(self.days):
            raise ValueError("Weekly hours require distinct weekdays and a nonempty interval.")
        return self


class DateHoursRule(WorkingPeriod):
    date: date


class AvailabilitySchedule(Contract):
    id: Identifier
    owner_id: Identifier
    mode: Mode
    name: str
    timezone: str
    is_default: bool
    availability: tuple[WeeklyHoursRule, ...]
    overrides: tuple[DateHoursRule, ...]

    @field_validator("timezone")
    @classmethod
    def valid_timezone(cls, value: str) -> str:
        timezone(value)
        return value


class DayWorkingHours(Contract):
    day: Weekday
    periods: tuple[WorkingPeriod, ...]


class DateWorkingHours(Contract):
    date: date
    periods: tuple[WorkingPeriod, ...]


class WorkingHoursView(Contract):
    name: str
    timezone: str
    days: tuple[DayWorkingHours, ...]
    overrides: tuple[DateWorkingHours, ...]
