"""Versioned browser contracts. Domain results stay in their existing typed schema."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.domain.enums import ActionState, Mode
from app.schemas.agent import AgentResponse, Model, UserTurn
from app.schemas.scheduling import EventTypeSettings, PreparedOperation


class NewSession(Model):
    timezone: str = "America/New_York"


class RenameSession(Model):
    title: str = Field(min_length=1, max_length=200)


class SessionView(Model):
    id: UUID
    title: str
    timezone: str
    mode: Mode
    updated_at: datetime
    archived: bool = False
    pending: PreparedOperation | None = None
    expired_pending: PreparedOperation | None = None
    candidate_set: str | None = None


class MessageView(Model):
    id: UUID
    sequence: int
    role: str
    content: str
    response: AgentResponse | None = None


class ChatRequest(UserTurn):
    session_id: UUID
    candidate_id: str | None = None
    candidate_set: str | None = None


class ActionRequest(Model):
    session_id: UUID
    request_id: UUID
    mode: Mode
    payload_hash: str = Field(min_length=64, max_length=64)
    expires_at: datetime


class ActionView(Model):
    pending: PreparedOperation
    state: ActionState
    response: AgentResponse


class BrowserConfig(Model):
    mode: Mode
    timezone: str
    model: str | None
    cal_configured: bool
    model_configured: bool
    csrf: str
    provider: Literal["simulated", "configured", "unconfigured"]


class EditableEventType(EventTypeSettings):
    id: int
