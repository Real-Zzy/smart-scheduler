"""Application records only; scheduling facts remain owned by Cal.com."""

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.domain.enums import ActionState, ActionType, Intent, Mode, Role, TaskStatus


class Base(DeclarativeBase):
    pass


def enum_type(enum: type, name: str) -> Enum:
    return Enum(
        enum,
        name=name,
        native_enum=False,
        create_constraint=True,
        values_callable=lambda values: [v.value for v in values],
    )


class Created:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Updated(Created):
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Session(Updated, Base):
    __tablename__ = "sessions"
    __table_args__ = (UniqueConstraint("id", "mode", name="uq_session_mode"),)
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    title: Mapped[str] = mapped_column(String(200), default="New conversation")
    timezone: Mapped[str] = mapped_column(String(100))
    mode: Mapped[Mode] = mapped_column(enum_type(Mode, "session_mode"))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Message(Created, Base):
    __tablename__ = "messages"
    __table_args__ = (Index("ix_message_session_order", "session_id", "sequence"),)
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = mapped_column(ForeignKey("sessions.id", ondelete="RESTRICT"))
    sequence: Mapped[int] = mapped_column(BigInteger, Identity(), unique=True)
    role: Mapped[Role] = mapped_column(enum_type(Role, "message_role"))
    content: Mapped[str] = mapped_column(Text)
    details: Mapped[dict[str, Any]] = mapped_column("metadata", JSONB, default=dict)


class Task(Updated, Base):
    __tablename__ = "tasks"
    __table_args__ = (
        UniqueConstraint("id", "session_id", name="uq_task_session"),
        ForeignKeyConstraint(
            ["depends_on_task_id", "session_id"],
            ["tasks.id", "tasks.session_id"],
            name="fk_task_dependency_session",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "depends_on_task_id IS NULL OR depends_on_task_id <> id", name="ck_task_self"
        ),
        Index("ix_task_session_status", "session_id", "status"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = mapped_column(ForeignKey("sessions.id", ondelete="RESTRICT"))
    intent: Mapped[Intent] = mapped_column(enum_type(Intent, "task_intent"))
    parameters: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    depends_on_task_id: Mapped[UUID | None]
    status: Mapped[TaskStatus] = mapped_column(
        enum_type(TaskStatus, "task_status"), default=TaskStatus.PENDING
    )


class Action(Updated, Base):
    __tablename__ = "actions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["task_id", "session_id"],
            ["tasks.id", "tasks.session_id"],
            name="fk_action_task_owner",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["session_id", "mode"],
            ["sessions.id", "sessions.mode"],
            name="fk_action_session_mode",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("session_id", "mode", "idempotency_key", name="uq_action_idempotency"),
        CheckConstraint("length(payload_hash) = 64", name="ck_action_hash"),
        CheckConstraint("expires_at > created_at", name="ck_action_expiration"),
        CheckConstraint(
            "state NOT IN ('CONFIRMED','EXECUTING','SUCCEEDED','FAILED','UNKNOWN',"
            "'RECONCILING') OR confirmed_at IS NOT NULL",
            name="ck_action_consent",
        ),
        CheckConstraint(
            "state NOT IN ('EXECUTING','SUCCEEDED','FAILED','UNKNOWN','RECONCILING') "
            "OR claimed_at IS NOT NULL",
            name="ck_action_claim",
        ),
        Index("ix_action_owner_state", "session_id", "mode", "state"),
        Index("ix_action_stale", "state", "claimed_at"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    session_id: Mapped[UUID]
    task_id: Mapped[UUID]
    mode: Mapped[Mode] = mapped_column(enum_type(Mode, "action_mode"))
    kind: Mapped[ActionType] = mapped_column(enum_type(ActionType, "action_type"))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    payload_hash: Mapped[str] = mapped_column(String(64))
    idempotency_key: Mapped[str] = mapped_column(String(100))
    state: Mapped[ActionState] = mapped_column(
        enum_type(ActionState, "action_state"), default=ActionState.PENDING
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    confirmation_evidence: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    external_booking_uid: Mapped[str | None] = mapped_column(String(200))
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONB)


class OperationAttempt(Created, Base):
    __tablename__ = "operation_attempts"
    __table_args__ = (
        UniqueConstraint("action_id", "attempt_number", name="uq_attempt_number"),
        CheckConstraint("attempt_number > 0", name="ck_attempt_positive"),
        CheckConstraint(
            "http_status IS NULL OR http_status BETWEEN 100 AND 599", name="ck_attempt_http_status"
        ),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    action_id: Mapped[UUID] = mapped_column(ForeignKey("actions.id", ondelete="RESTRICT"))
    attempt_number: Mapped[int] = mapped_column(Integer)
    correlation_id: Mapped[str] = mapped_column(String(100))
    http_status: Mapped[int | None] = mapped_column(Integer)
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    error_code: Mapped[str | None] = mapped_column(String(100))
