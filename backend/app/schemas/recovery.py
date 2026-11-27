"""Conservative recovery outcomes; desired state is distinct from causal proof."""

from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.domain.enums import ActionState
from app.schemas.scheduling import Booking


class RecoveryOutcome(StrEnum):
    VERIFIED_SUCCESS = "verified_success"
    VERIFIED_FAILURE = "verified_failure"
    INCONCLUSIVE = "inconclusive"
    PROVIDER_UNAVAILABLE = "provider_unavailable"
    NOT_APPLICABLE = "not_applicable"


class RecoveryResult(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    action_id: UUID
    state: ActionState
    outcome: RecoveryOutcome
    reason: str
    causal_proof: bool = False
    booking: Booking | None = None
    candidate_uids: list[str] = Field(default_factory=list)
    new_confirmation_required: bool = False


class RecoveryInfo(BaseModel):
    status: str
    safe_next_actions: list[str] = Field(default_factory=list)
    new_confirmation_required: bool = False
    retryable_read: bool = False
    causal_proof: bool = False
