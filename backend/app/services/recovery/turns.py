"""Recover durable turn outcomes under the session lock, never replay inference or writes."""

import logging
from datetime import datetime, timedelta
from uuid import UUID, uuid4, uuid5

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import Action, Message, Task
from app.domain.actions import payload_hash
from app.domain.enums import ActionState, ActionType, Role, TaskStatus
from app.domain.time import Clock, utc_now
from app.integrations.cal.errors import AuthorizationFailure
from app.repositories.actions import ActionRepository
from app.repositories.conversations import ConversationRepository
from app.schemas.agent import AgentIntent, AgentResponse, ConversationContext, ConversationStatus
from app.schemas.recovery import RecoveryInfo
from app.schemas.scheduling import EventType, PreparedOperation
from app.services.recovery.actions import ActionRecoveryService


def prepared(action: Action) -> PreparedOperation:
    return PreparedOperation(
        action_id=action.id,
        session_id=action.session_id,
        mode=action.mode,
        kind=action.kind,
        payload_hash=action.payload_hash,
        expires_at=action.expires_at,
    )


def preview(action: Action, zone: str) -> AgentResponse:
    if action.kind == ActionType.CREATE_EVENT_TYPE:
        return AgentResponse(
            approval_action_id=action.id,
            text=(
                "Review the complete new event type. Creating it does not book a meeting. "
                "Confirm creation separately."
            ),
            status=ConversationStatus.CONFIRMATION,
            preview={
                "operation": action.kind.value,
                "parameters": action.payload["request"],
                "timezone": zone,
                "expires_at": action.expires_at.isoformat(),
            },
        )
    if action.kind == ActionType.EDIT_EVENT_TYPE:
        original = EventType.model_validate(action.payload["original"])
        return AgentResponse(
            approval_action_id=action.id,
            text="Review the event type changes. Confirm only if these exact settings are correct.",
            status=ConversationStatus.CONFIRMATION,
            preview={
                "operation": action.kind.value,
                "before": original.settings().model_dump(mode="json"),
                "after": {
                    k: v for k, v in action.payload["request"].items() if k != "event_type_id"
                },
                "timezone": zone,
                "expires_at": action.expires_at.isoformat(),
            },
        )
    return AgentResponse(
        approval_action_id=action.id,
        text="Review the exact operation again. A new explicit confirmation is required.",
        status=ConversationStatus.CONFIRMATION,
        preview={
            "operation": action.kind.value,
            "parameters": {
                k: v
                for k, v in action.payload["request"].items()
                if k not in {"uid", "event_type_id"}
            },
            "original": {
                k: v
                for k, v in (action.payload.get("original") or {}).items()
                if k in {"title", "start", "end", "attendees", "guests", "status"}
            }
            or None,
            "timezone": zone,
            "expires_at": action.expires_at.isoformat(),
        },
        recovery_info=RecoveryInfo(
            status="pending_action_restored",
            new_confirmation_required=True,
            safe_next_actions=["review_preview", "confirm", "reject"],
        ),
    )


def authoritative_response(action: Action) -> AgentResponse:
    state = action.state
    details = action.result or {}
    unknown = state in {ActionState.UNKNOWN, ActionState.EXECUTING, ActionState.RECONCILING}
    return AgentResponse(
        text=(
            "The previous request may have been processed, but its outcome is "
            "not verified. Do not repeat it; use reconcile or request manual "
            "review."
        )
        if unknown
        else f"Recovered durable operation result: {state.value.lower()}.",
        status=ConversationStatus.ERROR if unknown else ConversationStatus.COMPLETED,
        action_state=state.value,
        booking_status=details.get("status"),
        error_code=details.get("error_code"),
        recovery_info=RecoveryInfo(
            status="uncertain" if unknown else "durable_result_recovered",
            new_confirmation_required=state
            in {ActionState.FAILED, ActionState.EXPIRED, ActionState.SUPERSEDED},
            safe_next_actions=["reconcile", "list", "manual_review"]
            if unknown
            else ["list", "review_new_request"],
        ),
    )


class TurnRecoveryService:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        actions: ActionRecoveryService,
        clock: Clock = utc_now,
        stale_seconds: int = 900,
    ) -> None:
        self.sessions, self.actions, self.clock, self.stale_seconds = (
            sessions,
            actions,
            clock,
            stale_seconds,
        )

    async def recover(self) -> None:
        async with self.sessions() as db, db.begin():
            owner = await ConversationRepository(db).get(self.actions.sid, self.actions.mode)
            if owner is None or owner.archived_at:
                raise AuthorizationFailure()
            await db.refresh(owner, with_for_update=True)
            message = await db.scalar(
                select(Message)
                .where(
                    Message.session_id == owner.id,
                    Message.role == Role.USER,
                    Message.details["processing"].as_boolean().is_(True),
                )
                .order_by(Message.sequence)
                .limit(1)
                .with_for_update()
            )
            if message is None:
                return
            stamp = message.details.get("started_at")
            if not stamp or not message.details.get("lease_token"):
                # An old deployment had no publication fence. Require explicit manual
                # review; elapsed time cannot certify that such a worker is stopped.
                return
            if self.clock() - datetime.fromisoformat(stamp) < timedelta(seconds=self.stale_seconds):
                return
            logging.getLogger("calpilot").info("interrupted_turn_detected")
            task = await db.scalar(
                select(Task)
                .where(Task.session_id == owner.id, Task.parameters.has_key("agent_state"))
                .order_by(Task.created_at.desc())
                .limit(1)
            )
            context = (
                ConversationContext.model_validate(task.parameters["agent_state"])
                if task
                else ConversationContext()
            )
            action = None
            scoped_key = (
                "agent:"
                + str(uuid5(UUID(message.details["plan_task_id"]), message.details["request_id"]))
                if message.details.get("plan_task_id")
                else "agent:" + message.details["request_id"]
            )
            action = await db.scalar(
                select(Action)
                .where(
                    Action.session_id == owner.id,
                    Action.mode == self.actions.mode,
                    Action.idempotency_key == scoped_key,
                )
                .with_for_update()
            )
            if action is None and message.details.get("action_id"):
                action = await self.actions.owned(db, UUID(message.details["action_id"]))
            if action is not None and context.plan and action.idempotency_key == scoped_key:
                for item in context.plan.ordered_tasks:
                    if str(item.task_id) == message.details.get("plan_task_id"):
                        item.related_action_id = action.id
                        item.status = (
                            "waiting_approval"
                            if action.state == ActionState.PENDING
                            else item.status
                        )
            if action is not None:
                if payload_hash(action.payload) != action.payload_hash:
                    raise AuthorizationFailure()
                await self.actions.stale_locked(db, action)
                await db.refresh(action)
                if action.state == ActionState.PENDING and action.expires_at <= self.clock():
                    await ActionRepository(db).transition(
                        action.id,
                        owner.id,
                        self.actions.mode,
                        ActionState.PENDING,
                        ActionState.EXPIRED,
                    )
                    await db.refresh(action)
                if action.state == ActionState.PENDING:
                    context.pending = prepared(action)
                    context.intent = AgentIntent(action.kind.value)
                    context.graph_run = None
                    result = preview(action, owner.timezone)
                elif action.state == ActionState.CONFIRMED:
                    await ActionRepository(db).transition(
                        action.id,
                        owner.id,
                        self.actions.mode,
                        ActionState.CONFIRMED,
                        ActionState.SUPERSEDED,
                    )
                    context.pending = None
                    result = AgentResponse(
                        text=(
                            "The interrupted approval was superseded without redispatch. "
                            "Review the request and obtain a fresh preview."
                        ),
                        recovery_info=RecoveryInfo(
                            status="fresh_approval_required", new_confirmation_required=True
                        ),
                    )
                else:
                    context.pending = None
                    context.intent = None
                    context.recovery_action_id = action.id
                    context.latest = None
                    context.latest_uid = (
                        action.external_booking_uid
                        if action.state == ActionState.SUCCEEDED
                        else None
                    )
                    context.previous_uid = (action.result or {}).get("previous_uid")
                    result = authoritative_response(action)
            elif message.details.get("staged_response"):
                result = AgentResponse.model_validate(message.details["staged_response"])
            else:
                result = AgentResponse(
                    text=(
                        "The interrupted turn has no recoverable outcome. Please restate "
                        "the request; no previous turn will be replayed."
                    ),
                    recovery_info=RecoveryInfo(
                        status="recovery_required",
                        safe_next_actions=["restate_request", "manual_review"],
                    ),
                )
            context.response = result
            context.booking_candidates = []
            context.slot_candidates = []
            context.candidate_kind = None
            context.candidates_expire_at = None
            if task:
                task.parameters = {"agent_state": context.model_dump(mode="json")}
                task.status = (
                    TaskStatus.BLOCKED
                    if context.intent
                    or result.action_state in {"UNKNOWN", "EXECUTING", "RECONCILING"}
                    else TaskStatus.SUCCEEDED
                )
            message.details = {
                **message.details,
                "processing": False,
                "lease_token": uuid4().hex,
                "response": result.model_dump(mode="json"),
                "recovered_at": self.clock().isoformat(),
            }
            assistant = await ConversationRepository(db).add_message(
                owner.id, Role.ASSISTANT, result.text
            )
            assistant.details = {
                "response": result.model_dump(mode="json"),
                "recovered_for": str(message.id),
            }
            logging.getLogger("calpilot").info("interrupted_turn_recovered")
