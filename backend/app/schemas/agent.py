"""Finite language-understanding and grounded conversation contracts."""

from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.recovery import RecoveryInfo
from app.schemas.scheduling import Booking, BookingFilter, PreparedOperation


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class AgentIntent(StrEnum):
    BOOK = "book"
    LIST = "list"
    CANCEL = "cancel"
    RESCHEDULE = "reschedule"
    SELECT = "select_candidate"
    INFORMATION = "provide_information"
    CONFIRM = "confirm"
    REJECT = "reject"
    MODIFY = "modify_request"
    HELP = "help"
    UNSUPPORTED = "unsupported"


class TemporalExpression(Model):
    day: str | None = None  # ISO date, today/tomorrow/yesterday, weekday, this/next week.
    time: str | None = None  # HH:MM, morning, afternoon, after HH:MM, HH:MM-HH:MM.
    offset_minutes: int | None = Field(default=None, ge=-10080, le=10080)
    relative_to_booking: bool = False
    timezone: str | None = None
    ambiguous: bool = False


class BookingReference(Model):
    text: str | None = None
    attendee: str | None = None
    ordinal: int | None = Field(default=None, ge=1, le=100)
    pronoun: bool = False
    time: str | None = None
    day: str | None = None


class BookingFieldValue(Model):
    name: str
    value: str | int | bool


class ExtractedParameters(Model):
    attendee_name: str | None = None
    attendee_email: str | None = None
    statuses: list[BookingFilter] = Field(default_factory=list)
    candidate_count: int | None = Field(default=None, ge=1, le=10)
    duration: int | None = Field(default=None, ge=1, le=1440)
    temporal: TemporalExpression | None = None
    reference: BookingReference | None = None
    event_preference: str | None = None
    selection: int | None = Field(default=None, ge=1, le=100)
    reason: str | None = None
    fields: list[BookingFieldValue] = Field(default_factory=list)


class IntentExtractionResult(Model):
    intent: AgentIntent
    parameters: ExtractedParameters = Field(default_factory=ExtractedParameters)
    multiple_operations: bool = False


class UserTurn(Model):
    request_id: UUID = Field(default_factory=uuid4)
    text: str = Field(min_length=1, max_length=4000)


class ConversationStatus(StrEnum):
    READY = "ready"
    CLARIFICATION = "clarification_required"
    CONFIRMATION = "confirmation_required"
    COMPLETED = "completed"
    ERROR = "error"


class CandidateBooking(Model):
    candidate_id: str
    ordinal: int
    booking: Booking


class CandidateSlot(Model):
    candidate_id: str
    ordinal: int
    start: str
    end: str
    timezone: str


class ToolResult(Model):
    name: str
    complete: bool = True
    limitation: str | None = None
    count: int = 0


class AgentResponse(Model):
    candidate_set: str | None = None
    original_start: str | None = None
    original_end: str | None = None
    text: str
    status: ConversationStatus = ConversationStatus.READY
    questions: list[str] = Field(default_factory=list)
    bookings: list[CandidateBooking] = Field(default_factory=list)
    slots: list[CandidateSlot] = Field(default_factory=list)
    preview: dict[str, Any] | None = None
    action_state: str | None = None
    booking_status: str | None = None
    event: str | None = None
    display_timezone: str | None = None
    error_code: str | None = None
    recovery: str | None = None
    recovery_info: RecoveryInfo | None = None
    tool_results: list[ToolResult] = Field(default_factory=list)


class ConversationContext(Model):
    intent: AgentIntent | None = None
    parameters: ExtractedParameters = Field(default_factory=ExtractedParameters)
    pending: PreparedOperation | None = None
    latest: Booking | None = None
    latest_uid: str | None = None
    recovery_action_id: UUID | None = None
    previous_uid: str | None = None
    booking_candidates: list[Booking] = Field(default_factory=list)
    slot_candidates: list[dict[str, str]] = Field(default_factory=list)
    candidates_expire_at: str | None = None
    candidate_kind: str | None = None
    selected_uid: str | None = None
    event_id: int | None = None
    graph_run: str | None = None
    response: AgentResponse | None = None
