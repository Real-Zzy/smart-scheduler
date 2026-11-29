"""Finite language-understanding and grounded conversation contracts."""

from enum import StrEnum
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.advanced import DailySummary, SlotRecommendation
from app.schemas.recovery import RecoveryInfo
from app.schemas.scheduling import (
    Booking,
    BookingFilter,
    CreateEventTypeRequest,
    EventTypeSettings,
    PreparedOperation,
    UpdateEventTypeRequest,
)


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class AgentIntent(StrEnum):
    CREATE_EVENT_TYPE = "create_event_type"
    EDIT_EVENT_TYPE = "edit_event_type"
    SUMMARY = "daily_summary"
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
    day: str | None = Field(
        default=None,
        description=(
            "Keep relative user expressions (tomorrow, next friday) relative. ISO date "
            "only when explicitly supplied."
        ),
    )
    time: str | None = Field(
        default=None,
        description=(
            "Hard requested clock/window: HH:MM, morning, afternoon, after HH:MM, HH:MM- "
            "HH:MM. Unqualified windows are hard."
        ),
    )
    offset_minutes: int | None = Field(default=None, ge=-10080, le=10080)
    relative_to_booking: bool = False
    timezone: str | None = None
    ambiguous: bool = False


class BookingReference(Model):
    text: str | None = Field(
        default=None,
        description="Literal title only; null for participant, pronoun or ordinal references.",
    )
    attendee: str | None = Field(
        default=None,
        description="Existing participant identifying cancellation or rescheduling target.",
    )
    ordinal: int | None = Field(default=None, ge=1, le=100)
    pronoun: bool = False
    time: str | None = None
    day: str | None = None


class BookingFieldValue(Model):
    name: str
    value: str | int | bool


class ExtractedParameters(Model):
    guest_change: Literal["unchanged", "replace", "add", "remove"] = Field(
        default="unchanged",
        description="Explicit guest change only; missing information stays unchanged.",
    )
    clear_fields: list[
        Literal["attendee_name", "attendee_email", "duration", "temporal", "preferred_window"]
    ] = Field(
        default_factory=list,
        max_length=5,
        description="Explicitly removed fields only, never unknown or omitted information.",
    )
    guests: list[str] = Field(
        default_factory=list,
        max_length=10,
        description=(
            "Explicit additional guest email addresses only. Empty unless additional "
            "guests were requested. Never names or the primary attendee email."
        ),
    )
    guests_unresolved: bool | None = None
    preferred_window: str | None = None
    chronological: bool = False
    attendee_name: str | None = Field(
        default=None,
        description=(
            "Primary booking attendee name, not an additional guest. Null means not "
            "supplied or unchanged."
        ),
    )
    attendee_email: str | None = Field(
        default=None,
        description="Primary email; pending primary-email replies belong here, never in guests.",
    )
    statuses: list[BookingFilter] = Field(default_factory=list)
    candidate_count: int | None = Field(default=None, ge=1, le=10)
    duration: int | None = Field(default=None, ge=1, le=1440)
    temporal: TemporalExpression | None = None
    reference: BookingReference | None = None
    event_preference: str | None = None
    selection: int | None = Field(default=None, ge=1, le=100)
    reason: str | None = None
    fields: list[BookingFieldValue] = Field(default_factory=list)


class TaskProposal(Model):
    intent: AgentIntent
    description: str = Field(min_length=1, max_length=300)
    parameters: ExtractedParameters = Field(default_factory=ExtractedParameters)
    depends_on: list[int] = Field(default_factory=list, max_length=1)
    use_freed_time: bool = False


class IntentExtractionResult(Model):
    intent: AgentIntent
    parameters: ExtractedParameters = Field(default_factory=ExtractedParameters)
    multiple_operations: bool = False
    tasks: list[TaskProposal] = Field(default_factory=list, max_length=10)
    target_task: int | None = Field(default=None, ge=1, le=10)


class PlanTaskResult(Model):
    text: str
    action_state: str | None = None
    daily_summary: DailySummary | None = None


class PlannedTask(Model):
    task_id: UUID
    intent: AgentIntent
    description: str
    parameters: ExtractedParameters
    dependencies: list[UUID] = Field(default_factory=list)
    use_freed_time: bool = False
    requires_confirmation: bool
    status: Literal[
        "pending",
        "executing",
        "succeeded",
        "failed",
        "rejected",
        "blocked",
        "unknown",
        "skipped",
        "waiting_information",
        "waiting_approval",
    ] = "pending"
    unresolved_parameters: list[str] = Field(default_factory=list)
    related_action_id: UUID | None = None
    result: PlanTaskResult | None = None
    outcome_booking: Booking | None = None
    error: str | None = None


class TaskPlan(Model):
    plan_id: UUID
    session_id: UUID
    mode: str
    originating_request_id: UUID
    status: Literal[
        "ready",
        "executing",
        "waiting_approval",
        "waiting_information",
        "completed",
        "partial_failure",
        "unknown",
    ] = "ready"
    ordered_tasks: list[PlannedTask]
    active_task_id: UUID | None = None
    aggregate_result: str | None = None


class UserTurn(Model):
    event_type_edit: UpdateEventTypeRequest | None = None
    event_type_create: CreateEventTypeRequest | None = None
    request_id: UUID = Field(default_factory=uuid4)
    text: str = Field(min_length=1, max_length=4000)

    @model_validator(mode="after")
    def one_configuration_draft(self) -> "UserTurn":
        if self.event_type_edit is not None and self.event_type_create is not None:
            raise ValueError("Submit only one event type operation at a time.")
        return self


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
    recommendation: SlotRecommendation | None = None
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
    event_type: CreateEventTypeRequest | EventTypeSettings | None = None
    approval_action_id: UUID | None = None
    plan: TaskPlan | None = None
    daily_summary: DailySummary | None = None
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
    plan: TaskPlan | None = None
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
