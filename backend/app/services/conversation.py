"""Shared conversation service: durable turn admission, bounded graph and trusted consent."""

import logging
import re
from contextvars import ContextVar
from datetime import datetime, timedelta
from typing import Any, TypedDict
from uuid import UUID, uuid4, uuid5

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from langsmith import tracing_context
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agent.approval import approves, forbidden, normalized, rejects
from app.agent.time import resolve
from app.agent.tools import SchedulingTools, candidates, resolve_entity
from app.agent.understanding import clarification, ground, latest_booking_read, merge_parameters
from app.core.logging import correlation_id
from app.db.models import Action, Message, Task
from app.domain.enums import ActionState, ActionType, Intent, Mode, Role, TaskStatus
from app.domain.time import Clock, timezone, utc_now
from app.integrations.cal.errors import AuthorizationFailure, SchedulingError
from app.integrations.llm.provider import LanguageError, LLMProvider, reference_context
from app.repositories.actions import ActionRepository
from app.repositories.conversations import ConversationRepository
from app.runtime.events import emit
from app.runtime.fencing import TurnLease, require_turn, turn_lease
from app.runtime.observability import Observability, Observation, observer
from app.runtime.redis import thread_id
from app.schemas.agent import (
    AgentIntent,
    AgentResponse,
    BookingReference,
    CandidateSlot,
    ConversationContext,
    ConversationStatus,
    ExtractedParameters,
    IntentExtractionResult,
    TemporalExpression,
    UserTurn,
)
from app.schemas.recovery import RecoveryInfo
from app.schemas.scheduling import (
    AvailabilityQuery,
    BookingAttendee,
    BookingQuery,
    CancelBookingRequest,
    CreateBookingRequest,
    RescheduleBookingRequest,
    TimeRange,
)
from app.services.confirmation import ApprovalEvent, ConfirmationService
from app.services.daily_summary import DailyScheduleSummaryService
from app.services.recovery.actions import ActionRecoveryService
from app.services.recovery.turns import TurnRecoveryService, authoritative_response, preview
from app.services.scheduling import SchedulingFactory
from app.services.slot_ranking import SlotRankingService

planned_extraction: ContextVar[IntentExtractionResult | None] = ContextVar(
    "planned_extraction", default=None
)
execution_task: ContextVar[UUID | None] = ContextVar("execution_task", default=None)

button_event: ContextVar[ApprovalEvent | None] = ContextVar("button_event", default=None)


class GraphState(TypedDict):
    session_id: str
    mode: str
    active_task_id: str
    turn_id: str
    step_budget: int
    text: str
    context: dict[str, Any]
    extraction: dict[str, Any]


def response(
    text: str, status: ConversationStatus = ConversationStatus.READY, **kwargs: Any
) -> AgentResponse:
    return AgentResponse(text=text, status=status, **kwargs)


class ConversationService:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        scheduling: SchedulingFactory,
        llm: LLMProvider,
        checkpointer: BaseCheckpointSaver[Any],
        mode: Mode,
        clock: Clock = utc_now,
        stale_seconds: int = 900,
        max_plan_tasks: int = 5,
        work_start: int = 9,
        work_end: int = 17,
        slot_buffer: int = 15,
        observability: Observability | None = None,
    ) -> None:
        self.sessions, self.scheduling, self.llm = sessions, scheduling, llm
        self.checkpointer, self.mode, self.clock = checkpointer, mode, clock
        self.stale_seconds = stale_seconds
        self.observability = observability or Observability()
        self.max_plan_tasks, self.work_start, self.work_end, self.slot_buffer = (
            max_plan_tasks,
            work_start,
            work_end,
            slot_buffer,
        )

    async def create(self, zone: str) -> UUID:
        timezone(zone)
        async with self.sessions() as db, db.begin():
            return (await ConversationRepository(db).create(self.mode, zone)).id

    async def _admit(
        self, sid: UUID, turn: UserTurn
    ) -> tuple[UUID, UUID, str, ConversationContext, str] | AgentResponse:
        # Row lock serializes admission only. No DB connection spans model/provider IO.
        async with self.sessions() as db, db.begin():
            owner = await ConversationRepository(db).get(sid, self.mode)
            if owner is None or owner.archived_at:
                raise ValueError("Unknown or archived conversation in this mode.")
            await db.refresh(owner, with_for_update=True)
            recent = list(
                await db.scalars(
                    select(Message)
                    .where(Message.session_id == sid)
                    .order_by(Message.sequence.desc())
                    .limit(200)
                )
            )
            prior = await db.scalar(
                select(Message).where(
                    Message.session_id == sid,
                    Message.role == Role.USER,
                    Message.details["request_id"].astext == str(turn.request_id),
                )
            )
            for item in [prior] if prior is not None else []:
                if (
                    item.details.get("request_id") == str(turn.request_id)
                    and item.role == Role.USER
                ):
                    if (
                        item.content != turn.text
                        or item.details.get("event_type_edit")
                        != (
                            turn.event_type_edit.model_dump(mode="json")
                            if turn.event_type_edit
                            else None
                        )
                        or item.details.get("event_type_create")
                        != (
                            turn.event_type_create.model_dump(mode="json")
                            if turn.event_type_create
                            else None
                        )
                    ):
                        logging.getLogger("calpilot").info("duplicate_request_rejected")
                        return response(
                            "That request identity was already used for different input.",
                            ConversationStatus.ERROR,
                            error_code="request_identity_mismatch",
                        )
                    logging.getLogger("calpilot").info("request_deduplicated")
                    saved = item.details.get("response")
                    return (
                        AgentResponse.model_validate(saved)
                        if saved
                        else response(
                            (
                                "This turn is in progress or needs manual recovery. It will not "
                                "be replayed."
                            ),
                            ConversationStatus.ERROR,
                            error_code="turn_in_progress",
                        )
                    )
            if any(m.role == Role.USER and m.details.get("processing") for m in recent):
                return response(
                    "A previous turn is still in progress or needs manual recovery.",
                    ConversationStatus.ERROR,
                    error_code="turn_in_progress",
                )
            task = await db.scalar(
                select(Task)
                .where(Task.session_id == sid, Task.parameters.has_key("agent_state"))
                .order_by(Task.created_at.desc())
                .limit(1)
            )  # noqa: E711
            if task is None:
                task = await ConversationRepository(db).create_task(
                    sid, Intent.LIST, {"agent_state": {}}
                )
            context = ConversationContext.model_validate(task.parameters["agent_state"])
            owner.updated_at = self.clock()
            message = await ConversationRepository(db).add_message(sid, Role.USER, turn.text)
            lease = uuid4().hex
            message.details = {
                "request_id": str(turn.request_id),
                "processing": True,
                "event_type_edit": turn.event_type_edit.model_dump(mode="json")
                if turn.event_type_edit
                else None,
                "event_type_create": turn.event_type_create.model_dump(mode="json")
                if turn.event_type_create
                else None,
                "lease_token": lease,
                "started_at": self.clock().isoformat(),
                "task_id": str(task.id),
                "action_id": str(context.pending.action_id) if context.pending else None,
            }
            return task.id, message.id, owner.timezone, context, lease

    async def _save(self, task_id: UUID, context: ConversationContext) -> None:
        async with self.sessions() as db, db.begin():
            message = await require_turn(db, turn_lease.get())
            if message is not None:
                message.details = {
                    **message.details,
                    "action_id": str(context.pending.action_id)
                    if context.pending
                    else message.details.get("action_id"),
                    "plan_task_id": str(context.plan.active_task_id)
                    if context.plan and context.plan.active_task_id
                    else None,
                    "staged_response": context.response.model_dump(mode="json")
                    if context.response
                    else None,
                }
            task = await db.get(Task, task_id)
            assert task is not None
            task.parameters = {"agent_state": context.model_dump(mode="json")}
            if context.plan:
                from app.services.planning import persist_children

                await persist_children(db, context.plan)
            task.status = (
                TaskStatus.BLOCKED
                if context.intent
                or (context.response and context.response.action_state == "UNKNOWN")
                else TaskStatus.FAILED
                if context.response and context.response.action_state == "FAILED"
                else TaskStatus.SUCCEEDED
            )
            if context.intent in {
                AgentIntent.BOOK,
                AgentIntent.CANCEL,
                AgentIntent.RESCHEDULE,
                AgentIntent.EDIT_EVENT_TYPE,
                AgentIntent.CREATE_EVENT_TYPE,
            }:
                task.intent = Intent(context.intent.value)

    async def button_turn(self, sid: UUID, turn: UserTurn, event: ApprovalEvent) -> AgentResponse:
        token = button_event.set(event)
        try:
            return await self.turn(sid, turn)
        finally:
            button_event.reset(token)

    async def turn(self, sid: UUID, turn: UserTurn) -> AgentResponse:
        # Graph state contains private user data too; environment-enabled tracing
        # must not export it. Explicit metadata spans never include graph state.
        with tracing_context(enabled=False):
            observation = Observation(self.mode.value)
            token = observer.set(observation.event)
            status = "error"
            try:
                result = await self._turn(sid, turn)
                status = result.status.value
                return result
            finally:
                observer.reset(token)
                spans = observation.finish(status)
                emit("workflow_metrics", **spans[0]["metadata"])
                delivered = await self.observability.deliver(spans)
                if delivered:
                    emit("trace_delivered", trace_reference=observation.id)

    async def _turn(self, sid: UUID, turn: UserTurn) -> AgentResponse:
        action_recovery = self.recovery(sid)
        await TurnRecoveryService(
            self.sessions, action_recovery, self.clock, self.stale_seconds
        ).recover()
        admitted = await self._admit(sid, turn)
        if isinstance(admitted, AgentResponse):
            return admitted
        emit("status_update", phase="request_admitted")
        task_id, message_id, zone, context, lease = admitted
        lease_token = turn_lease.set(TurnLease(message_id, sid, lease))
        try:
            return await self._process_turn(sid, turn, task_id, message_id, zone, context)
        finally:
            turn_lease.reset(lease_token)

    def recovery(self, sid: UUID) -> ActionRecoveryService:
        return ActionRecoveryService(
            self.sessions, self.scheduling.for_session(sid), sid, self.clock, self.stale_seconds
        )

    async def _process_turn(
        self,
        sid: UUID,
        turn: UserTurn,
        task_id: UUID,
        message_id: UUID,
        zone: str,
        context: ConversationContext,
    ) -> AgentResponse:
        token = correlation_id.set(str(turn.request_id))
        reference_token = reference_context.set(
            {"clock": self.clock().isoformat(), "timezone": zone}
        )
        try:
            result = await self._run(sid, task_id, zone, context, turn)
        except (SchedulingError, LanguageError) as error:
            result = response(
                (
                    "The provider could not complete this step. No automatic mutation "
                    "retry was performed."
                ),
                ConversationStatus.ERROR,
                error_code=error.code,
                recovery="Review the pending operation before retrying.",
            )
        except ValueError as error:
            # Only controlled application validation messages are surfaced here.
            result = response(str(error), ConversationStatus.CLARIFICATION)
        except Exception:
            logging.getLogger("calpilot").warning("conversation_step_failed")
            result = response(
                "This turn could not be completed. Review the durable operation before continuing.",
                ConversationStatus.ERROR,
                error_code="conversation_unavailable",
            )
        finally:
            reference_context.reset(reference_token)
            correlation_id.reset(token)
        if result.display_timezone is None:
            result.display_timezone = (
                context.parameters.temporal.timezone if context.parameters.temporal else None
            ) or zone
        if result.slots or (result.bookings and result.status == ConversationStatus.CLARIFICATION):
            result.candidate_set = context.graph_run
        logging.getLogger("calpilot").info(result.status.value)
        context.response = result
        try:
            await self._save(task_id, context)
        except AuthorizationFailure:
            async with self.sessions() as db:
                saved = await db.get(Message, message_id)
                return (
                    AgentResponse.model_validate(saved.details["response"])
                    if saved and saved.details.get("response")
                    else response(
                        "This turn no longer owns publication. Review its recovered result.",
                        ConversationStatus.ERROR,
                    )
                )
        async with self.sessions() as db, db.begin():
            message = await require_turn(db, turn_lease.get())
            task = await db.get(Task, task_id)
            assert message is not None and task is not None
            message.details = {
                **message.details,
                "request_id": str(turn.request_id),
                "processing": False,
                "response": result.model_dump(mode="json"),
            }
            assistant = await ConversationRepository(db).add_message(
                sid, Role.ASSISTANT, result.text
            )
            assistant.details = {
                "response": result.model_dump(mode="json"),
                "for_message": str(message_id),
            }
            task.parameters = {"agent_state": context.model_dump(mode="json")}
            if context.plan:
                from app.services.planning import persist_children

                await persist_children(db, context.plan)
            task.status = (
                TaskStatus.BLOCKED
                if context.intent
                or (context.response and context.response.action_state == "UNKNOWN")
                else TaskStatus.FAILED
                if context.response and context.response.action_state == "FAILED"
                else TaskStatus.SUCCEEDED
            )
            if context.intent in {
                AgentIntent.BOOK,
                AgentIntent.CANCEL,
                AgentIntent.RESCHEDULE,
                AgentIntent.EDIT_EVENT_TYPE,
                AgentIntent.CREATE_EVENT_TYPE,
            }:
                task.intent = Intent(context.intent.value)
        return result

    async def _pending(
        self, sid: UUID, context: ConversationContext, target: ActionState | None = None
    ) -> bool:
        p = context.pending
        if p is None or p.session_id != sid or p.mode != self.mode:
            return False
        async with self.sessions() as db, db.begin():
            repo = ActionRepository(db)
            action = await repo.get(p.action_id, sid, self.mode)
            if action is None or action.payload_hash != p.payload_hash or action.kind != p.kind:
                return False
            if action.state != ActionState.PENDING:
                return False
            if action.expires_at <= self.clock():
                await repo.transition(
                    action.id, sid, self.mode, ActionState.PENDING, ActionState.EXPIRED
                )
                return False
            count = list(
                await db.scalars(
                    select(Action.id).where(
                        Action.session_id == sid,
                        Action.mode == self.mode,
                        Action.state == ActionState.PENDING,
                    )
                )
            )
            if count != [action.id]:
                return False
            if target == ActionState.CONFIRMED:
                return await repo.confirm(
                    action.id, sid, self.mode, action.payload, explicit_authorization=True
                )
            if target is not None:
                return await repo.transition(action.id, sid, self.mode, ActionState.PENDING, target)
            return True

    async def _run(
        self, sid: UUID, task_id: UUID, zone: str, context: ConversationContext, turn: UserTurn
    ) -> AgentResponse:
        from app.services.planning import PlanCoordinator

        if turn.event_type_edit is not None or turn.event_type_create is not None:
            if context.pending and not await self._pending(sid, context):
                context.pending = None
            if context.pending or (
                context.plan and context.plan.status not in {"completed", "partial_failure"}
            ):
                raise ValueError(
                    "Finish or reject the current operation or plan before editing an event type."
                )
            async with self.sessions() as db:
                unresolved = await db.scalar(
                    select(Action.id).where(
                        Action.session_id == sid,
                        Action.mode == self.mode,
                        Action.state.in_(
                            [
                                ActionState.CONFIRMED,
                                ActionState.EXECUTING,
                                ActionState.UNKNOWN,
                                ActionState.RECONCILING,
                            ]
                        ),
                    )
                )
                if unresolved:
                    raise ValueError(
                        "Review the unresolved operation before editing an event type."
                    )
            editing = context.model_copy(deep=True)
            editing.plan = None
            editing.intent = (
                AgentIntent.CREATE_EVENT_TYPE
                if turn.event_type_create
                else AgentIntent.EDIT_EVENT_TYPE
            )
            editing.parameters = ExtractedParameters()
            editing.booking_candidates = []
            editing.slot_candidates = []
            editing.candidate_kind = None
            editing.selected_uid = None
            editing.graph_run = thread_id(self.mode, sid) + ":" + str(turn.request_id)
            tools = SchedulingTools(self.scheduling.for_session(sid))
            editing.response = await self._prepare(
                sid, zone, tools, editing, turn.event_type_create or turn.event_type_edit
            )
            context.__dict__.update(editing.__dict__)
            await self._save(task_id, context)
            graph = self._graph(sid, task_id, zone, tools, restore_pending=True)
            await graph.ainvoke(
                {"text": "", "context": context.model_dump(mode="json"), "extraction": {}},
                {"configurable": {"thread_id": context.graph_run}, "recursion_limit": 8},
            )
            assert context.response is not None
            return context.response
        return await PlanCoordinator(self).turn(sid, task_id, zone, context, turn)

    async def _single(
        self, sid: UUID, task_id: UUID, zone: str, context: ConversationContext, turn: UserTurn
    ) -> AgentResponse:
        event = button_event.get()
        if event and (
            not context.pending
            or event.action_id != context.pending.action_id
            or event.payload_hash != context.pending.payload_hash
        ):
            raise AuthorizationFailure()
        tools = SchedulingTools(self.scheduling.for_session(sid))
        if context.recovery_action_id:
            async with self.sessions() as db:
                resolved = await ActionRepository(db).get(
                    context.recovery_action_id, sid, self.mode
                )
                if resolved is not None and resolved.state == ActionState.SUCCEEDED:
                    context.latest_uid = resolved.external_booking_uid
                    context.previous_uid = (resolved.result or {}).get("previous_uid")
                    context.latest = None
                    context.recovery_action_id = None
        if normalized(turn.text) in {"recover", "reconcile"}:
            async with self.sessions() as db:
                action = await db.scalar(
                    select(Action)
                    .where(
                        Action.session_id == sid,
                        Action.mode == self.mode,
                        Action.state.in_(
                            [ActionState.UNKNOWN, ActionState.EXECUTING, ActionState.RECONCILING]
                        ),
                    )
                    .order_by(Action.created_at)
                    .limit(1)
                )
                identity = action.id if action else context.recovery_action_id
            if identity is None:
                return response("There is no unresolved operation to reconcile.")
            reconciled = await self.recovery(sid).reconcile(identity)
            if reconciled.booking:
                context.latest = reconciled.booking
                context.latest_uid = reconciled.booking.uid
                context.previous_uid = reconciled.booking.previous_uid
                context.recovery_action_id = None
            return response(
                "The requested provider state is verified."
                if reconciled.state == ActionState.SUCCEEDED
                else "No new mutation was sent. Review the authoritative recovery outcome.",
                action_state=reconciled.state.value,
                booking_status=reconciled.booking.status.value if reconciled.booking else None,
                bookings=candidates([reconciled.booking]) if reconciled.booking else [],
                recovery_info=RecoveryInfo(
                    status=reconciled.outcome.value,
                    causal_proof=reconciled.causal_proof,
                    retryable_read=reconciled.outcome.value == "provider_unavailable",
                    safe_next_actions=["list", "manual_review"],
                ),
            )
        if context.pending:
            async with self.sessions() as db, db.begin():
                authoritative = await ActionRepository(db).get(
                    context.pending.action_id, sid, self.mode
                )
                if authoritative is None:
                    raise AuthorizationFailure()
                if authoritative.state == ActionState.CONFIRMED:
                    if await ActionRepository(db).transition(
                        authoritative.id,
                        sid,
                        self.mode,
                        ActionState.CONFIRMED,
                        ActionState.SUPERSEDED,
                    ):
                        context.pending = None
                        return response(
                            "The interrupted approval was superseded. Obtain a fresh preview "
                            "and approval before any write.",
                            recovery_info=RecoveryInfo(
                                status="fresh_approval_required", new_confirmation_required=True
                            ),
                        )
                    await db.refresh(authoritative)
                if authoritative.state in {
                    ActionState.SUCCEEDED,
                    ActionState.FAILED,
                    ActionState.UNKNOWN,
                    ActionState.EXECUTING,
                    ActionState.RECONCILING,
                }:
                    context.pending = None
                    context.latest = None
                    context.latest_uid = (
                        authoritative.external_booking_uid
                        if authoritative.state == ActionState.SUCCEEDED
                        else None
                    )
                    context.previous_uid = (authoritative.result or {}).get("previous_uid")
                    context.recovery_action_id = authoritative.id
                    context.intent = None
                    return authoritative_response(authoritative)
        if rejects(turn.text) and context.pending is None:
            context.intent = None
            context.selected_uid = None
            context.parameters = ExtractedParameters()
            return response("The request was dismissed. No existing booking was changed.")
        if forbidden(turn.text):
            return response(
                "I can help with scheduling, but cannot expose secrets, run "
                "arbitrary requests or bypass confirmation."
            )
        refreshing_preview = False
        if context.pending:
            if not await self._pending(sid, context):
                async with self.sessions() as db:
                    expired_action = await ActionRepository(db).get(
                        context.pending.action_id, sid, self.mode
                    )
                context.pending = None
                if (
                    normalized(turn.text) == "refresh preview"
                    and expired_action is not None
                    and expired_action.state == ActionState.EXPIRED
                    and expired_action.kind
                    not in {ActionType.EDIT_EVENT_TYPE, ActionType.CREATE_EVENT_TYPE}
                ):
                    # Re-read the original target; preparation never carries over old consent.
                    request = expired_action.payload["request"]
                    context.selected_uid = request.get("uid")
                    if request.get("start"):
                        target_zone = (
                            context.parameters.temporal.timezone
                            if context.parameters.temporal
                            else None
                        ) or zone
                        intended = datetime.fromisoformat(request["start"]).astimezone(
                            timezone(target_zone)
                        )
                        context.parameters.temporal = TemporalExpression(
                            day=intended.date().isoformat(),
                            time=intended.time().isoformat(),
                            timezone=target_zone,
                        )
                    context.parameters.selection = None
                    context.slot_candidates = []
                    context.candidate_kind = None
                    refreshing_preview = True
                else:
                    return response(
                        (
                            "That confirmation is expired or no longer pending. Review the "
                            "request and ask for a fresh preview."
                        ),
                        ConversationStatus.CLARIFICATION,
                    )
            if not refreshing_preview:
                assert context.pending is not None
                if rejects(turn.text):
                    await self._pending(sid, context, ActionState.REJECTED)
                    context.pending = None
                    context.intent = None
                    return response("The proposed operation was rejected. No booking was changed.")
                graph = self._graph(sid, task_id, zone, tools)
                config = {"configurable": {"thread_id": context.graph_run}, "recursion_limit": 8}
                snapshot = await graph.aget_state(config) if context.graph_run else None
                saved_pending = (
                    (snapshot.values.get("context", {}).get("pending") or {}) if snapshot else {}
                )
                if (
                    not snapshot
                    or not snapshot.next
                    or saved_pending.get("action_id") != str(context.pending.action_id)
                ):
                    async with self.sessions() as db:
                        action = await ActionRepository(db).get(
                            context.pending.action_id, sid, self.mode
                        )
                        assert action is not None
                        restored_preview = preview(action, zone)
                    context.graph_run = thread_id(self.mode, sid) + ":restore:" + uuid4().hex
                    context.response = restored_preview
                    await self._save(task_id, context)
                    restored_graph = self._graph(sid, task_id, zone, tools, restore_pending=True)
                    await restored_graph.ainvoke(
                        {"text": "", "context": context.model_dump(mode="json"), "extraction": {}},
                        {"configurable": {"thread_id": context.graph_run}, "recursion_limit": 8},
                    )
                    logging.getLogger("calpilot").info("checkpoint_pending_action_restored")
                    return restored_preview
                if approves(turn.text, str(context.pending.action_id), context.pending.kind.value):
                    event = button_event.get() or ApprovalEvent.user_text(turn, context.pending)
                    if not await ConfirmationService(self.sessions).confirm(
                        context.pending, task_id, event
                    ):
                        return response(
                            "This approval is no longer valid.", ConversationStatus.ERROR
                        )
                    outcome = await graph.ainvoke(Command(resume={"approved": True}), config)
                    recovered = ConversationContext.model_validate(outcome["context"])
                    context.__dict__.update(recovered.__dict__)
                    assert context.response is not None
                    return context.response
        if context.pending and context.pending.kind in {
            ActionType.EDIT_EVENT_TYPE,
            ActionType.CREATE_EVENT_TYPE,
        }:
            return response(
                "Review the event type changes and explicitly confirm or reject them.",
                ConversationStatus.CONFIRMATION,
                preview=context.response.preview if context.response else None,
                approval_action_id=context.pending.action_id,
            )
        if context.intent in {AgentIntent.EDIT_EVENT_TYPE, AgentIntent.CREATE_EVENT_TYPE}:
            context.intent = None
            return response(
                "Open Event types to review current settings and prepare a new preview."
            )
        if refreshing_preview:
            extraction = IntentExtractionResult(intent=AgentIntent.INFORMATION)
        elif latest_booking_read(turn.text):
            extraction = IntentExtractionResult(
                intent=AgentIntent.LIST,
                parameters=ExtractedParameters(reference=BookingReference(pronoun=True)),
            )
        elif planned_extraction.get() is not None:
            proposed = planned_extraction.get()
            assert proposed is not None
            extraction = proposed
        elif (followup := clarification(context, turn.text)) is not None:
            extraction = followup
        elif normalized(turn.text) in {"resume", "refresh preview"} and context.intent:
            extraction = IntentExtractionResult(intent=AgentIntent.INFORMATION)
        else:
            emit("status_update", phase="interpretation_started")
            extraction = ground(
                await self.llm.interpret(
                    turn.text, context.intent.value if context.intent else None
                ),
                turn.text,
            )
            emit("status_update", phase="interpretation_completed", intent=extraction.intent.value)
        logging.getLogger("calpilot").info("workflow_routed")
        if extraction.multiple_operations:
            return response(
                "Which independent operation should I handle first?",
                ConversationStatus.CLARIFICATION,
            )
        if extraction.intent == AgentIntent.SUMMARY:
            from app.agent.time import resolve

            window = resolve(
                extraction.parameters.temporal or TemporalExpression(day="today"),
                zone,
                self.clock,
                read=True,
            )
            if window.minutes > 26 * 60:
                return response(
                    "Please choose one local date for the daily briefing.",
                    ConversationStatus.CLARIFICATION,
                )
            effective_zone = (
                extraction.parameters.temporal.timezone if extraction.parameters.temporal else None
            ) or zone
            tools.start("daily_summary")
            summary = await DailyScheduleSummaryService(
                tools.services.bookings, self.clock, self.work_start, self.work_end
            ).summarize(window.start.astimezone(timezone(effective_zone)).date(), effective_zone)
            tools.record(
                "daily_summary", summary.meeting_count, summary.complete, summary.limitation
            )
            emit(
                "summary_calculated", complete=summary.complete, meeting_count=summary.meeting_count
            )
            return response(
                (
                    f"{summary.meeting_count} known meetings; "
                    f"{summary.scheduled_minutes:g} scheduled minutes and "
                    f"{summary.occupied_minutes:g} unique occupied minutes. "
                )
                + summary.notice,
                daily_summary=summary,
                display_timezone=effective_zone,
            )
        if extraction.intent == AgentIntent.LIST:

            async def read_node(state: GraphState) -> dict[str, Any]:
                result = await self._list(extraction.parameters, zone, tools, context)
                return {"context": {"response": result.model_dump(mode="json")}}

            read_graph = StateGraph(GraphState)
            read_graph.add_node("list_bookings", read_node)
            read_graph.add_edge(START, "list_bookings")
            read_graph.add_edge("list_bookings", END)
            output = await read_graph.compile(checkpointer=self.checkpointer).ainvoke(
                {
                    "session_id": str(sid),
                    "mode": self.mode.value,
                    "active_task_id": str(task_id),
                    "turn_id": str(turn.request_id),
                    "step_budget": 8,
                    "text": turn.text,
                    "context": {},
                    "extraction": extraction.model_dump(mode="json"),
                },
                {
                    "configurable": {
                        "thread_id": thread_id(self.mode, sid) + ":read:" + str(turn.request_id)
                    },
                    "recursion_limit": 4,
                },
            )
            return AgentResponse.model_validate(output["context"]["response"])
        if extraction.intent in {AgentIntent.EDIT_EVENT_TYPE, AgentIntent.CREATE_EVENT_TYPE}:
            return response(
                "Open Event types to choose an owned ordinary event type "
                "and review changes before saving."
            )
        if extraction.intent in {AgentIntent.HELP, AgentIntent.UNSUPPORTED}:
            return response(
                "I can book, list, cancel or reschedule Cal.com meetings. Provide "
                "a date, duration and attendee for booking; I will ask before "
                "every change."
            )
        async with self.sessions() as db:
            unresolved = await db.scalar(
                select(Action)
                .where(
                    Action.session_id == sid,
                    Action.mode == self.mode,
                    Action.state.in_(
                        [ActionState.UNKNOWN, ActionState.EXECUTING, ActionState.RECONCILING]
                    ),
                )
                .order_by(Action.created_at)
                .limit(1)
            )
            if unresolved is not None:
                context.recovery_action_id = unresolved.id
                return authoritative_response(unresolved)
        if context.pending:
            if extraction.intent == AgentIntent.MODIFY:
                await self._pending(sid, context, ActionState.SUPERSEDED)
                context.pending = None
                context.slot_candidates = []
            else:
                return response(
                    (
                        "Please explicitly confirm, reject, or modify the displayed "
                        "operation. Acknowledgments and quoted approvals do not authorize "
                        "it."
                    ),
                    ConversationStatus.CONFIRMATION,
                    preview=context.response.preview if context.response else None,
                    approval_action_id=context.pending.action_id,
                )
        primary = {AgentIntent.BOOK, AgentIntent.CANCEL, AgentIntent.RESCHEDULE}
        if context.intent and extraction.intent in primary and extraction.intent != context.intent:
            return response(
                "Please finish or reject the active request before starting another write.",
                ConversationStatus.CLARIFICATION,
            )
        if extraction.intent in primary:
            if context.intent is None:
                context.parameters = ExtractedParameters()
                context.selected_uid = None
                context.event_id = None
            context.intent = extraction.intent
        if context.intent is None:
            return response("There is no pending request to confirm or continue.")
        base = context.parameters.model_copy(deep=True)
        new_reference = extraction.parameters.reference
        if new_reference is not None:
            changes = new_reference.model_dump(exclude_defaults=True)
            old_reference = base.reference.model_dump() if base.reference else {}
            if changes and any(old_reference.get(k) != v for k, v in changes.items()):
                base.reference = BookingReference()
                context.selected_uid = None
                # Keep the displayed, expiring candidate set for explicit ordinals.
        temporal = extraction.parameters.temporal
        if temporal is not None and base.temporal:
            if temporal.offset_minutes is not None:
                base.temporal = TemporalExpression(timezone=base.temporal.timezone)
            elif temporal.day is not None or temporal.time is not None:
                base.temporal.offset_minutes = None
                base.temporal.relative_to_booking = False
                if temporal.time is not None:
                    base.temporal.ambiguous = temporal.ambiguous
        if "different attendee" in turn.text.lower():
            base.attendee_name, base.attendee_email = None, None
        context.parameters = merge_parameters(base, extraction.parameters)
        if extraction.parameters.temporal is not None:
            context.slot_candidates = []
        scope = execution_task.get()
        step_id = uuid5(scope, str(turn.request_id)) if scope is not None else turn.request_id
        context.graph_run = thread_id(self.mode, sid) + ":turn:" + str(step_id)
        graph = self._graph(sid, task_id, zone, tools)
        output = await graph.ainvoke(
            {
                "session_id": str(sid),
                "mode": self.mode.value,
                "active_task_id": str(task_id),
                "turn_id": str(turn.request_id),
                "step_budget": 8,
                "text": turn.text,
                "context": context.model_dump(mode="json"),
                "extraction": extraction.model_dump(mode="json"),
            },
            {"configurable": {"thread_id": context.graph_run}, "recursion_limit": 8},
        )
        restored = ConversationContext.model_validate(output["context"])
        context.__dict__.update(restored.__dict__)
        assert context.response is not None
        return context.response

    def _graph(
        self,
        sid: UUID,
        task_id: UUID,
        zone: str,
        tools: SchedulingTools,
        *,
        restore_pending: bool = False,
    ) -> Any:
        async def workflow(state: GraphState) -> dict[str, Any]:
            context = ConversationContext.model_validate(state["context"])
            try:
                context.response = await self._workflow(sid, zone, tools, context)
            except ValueError as error:
                context.response = response(str(error), ConversationStatus.CLARIFICATION)
            context.response.tool_results = list(tools.results)
            await self._save(task_id, context)
            return {"context": context.model_dump(mode="json")}

        def approval(state: GraphState) -> dict[str, Any]:
            # No action preparation, DB write or external request before interrupt.
            interrupt({"status": "confirmation_required"})
            return {}

        async def execute(state: GraphState) -> dict[str, Any]:
            checkpoint = ConversationContext.model_validate(state["context"])
            async with self.sessions() as db:
                task = await ConversationRepository(db).get_task(task_id, sid, self.mode)
                if task is None:
                    raise ValueError("Unknown conversation task.")
                context = ConversationContext.model_validate(task.parameters["agent_state"])
            if (
                not context.pending
                or not checkpoint.pending
                or context.pending != checkpoint.pending
            ):
                raise ValueError("The pending action no longer matches this checkpoint.")
            original_start = original_end = None
            if context.pending.kind == ActionType.RESCHEDULE:
                async with self.sessions() as db:
                    action = await ActionRepository(db).get(
                        context.pending.action_id, sid, self.mode
                    )
                    assert action is not None
                    original = action.payload.get("original") or {}
                    original_start, original_end = original.get("start"), original.get("end")
            tools.start("execute_authorized")
            creating_event_type = context.pending.kind == ActionType.CREATE_EVENT_TYPE
            result = await tools.services.mutations.execute(context.pending)
            tools.record("execute_authorized", 1)
            context.pending = None
            context.recovery_action_id = (
                result.action_id if result.state == ActionState.UNKNOWN else None
            )
            if result.booking:
                context.latest_uid = result.booking.uid
                context.latest = result.booking
                context.previous_uid = result.booking.previous_uid
            elif not result.event_type:
                context.latest = None
                context.latest_uid = None
            context.booking_candidates = []
            context.slot_candidates = []
            context.selected_uid = None
            event = (
                "rescheduling_succeeded"
                if context.intent == AgentIntent.RESCHEDULE
                and result.state == ActionState.SUCCEEDED
                else "action_completed"
            )
            context.intent = None
            text = (
                (
                    "The scheduling outcome could not be verified. Do not retry; "
                    "inspect the provider and durable action."
                )
                if result.state == ActionState.UNKNOWN
                else f"Operation {result.state.value.lower()}."
            )
            if result.event_type is not None:
                text = (
                    "Event type created and verified. Booking a meeting requires separate approval."
                    if creating_event_type
                    else (
                        "Event type changes saved and verified. "
                        "Retry your booking request when ready."
                    )
                )
            guidance = {
                "availability_conflict": (
                    "This time slot is no longer available. Please choose a new "
                    "time and review a new preview."
                ),
                "invalid_request": (
                    "The booking or request changed. Review fresh facts and obtain a new approval."
                ),
                "unsupported_event_type": (
                    "This event type is no longer supported. Choose a supported "
                    "event and review a new preview."
                ),
            }
            if creating_event_type:
                guidance["availability_conflict"] = (
                    "The slug may now be in use. Reload event types "
                    "and review a new creation preview."
                )
                guidance["invalid_request"] = (
                    "The new event type settings or slug changed. "
                    "Review current types and a new preview."
                )
            if result.state == ActionState.FAILED:
                text = guidance.get(
                    result.error_code or "",
                    (
                        "The request was not completed. Review current scheduling "
                        "facts before a new approval."
                    ),
                )
            context.response = response(
                text,
                ConversationStatus.ERROR
                if result.state in {ActionState.FAILED, ActionState.UNKNOWN}
                else ConversationStatus.COMPLETED,
                action_state=result.state.value,
                event_type=(
                    result.event_type.creation_settings()
                    if creating_event_type
                    else result.event_type.settings()
                )
                if result.event_type
                else None,
                original_start=original_start,
                original_end=original_end,
                booking_status=result.booking.status.value if result.booking else None,
                event=event,
                bookings=candidates([result.booking]) if result.booking else [],
                error_code=result.error_code,
                recovery_info=RecoveryInfo(
                    status=result.state.value.lower(),
                    new_confirmation_required=result.state == ActionState.FAILED,
                    safe_next_actions=["review_fresh_facts", "prepare_new_preview"]
                    if result.state == ActionState.FAILED
                    else ["reconcile", "manual_review"]
                    if result.state == ActionState.UNKNOWN
                    else [],
                ),
            )
            await self._save(task_id, context)
            return {"context": context.model_dump(mode="json")}

        graph = StateGraph(GraphState)
        graph.add_node("workflow", workflow)
        graph.add_node("await_approval", approval)
        graph.add_node("execute_authorized", execute)
        graph.add_edge(START, "await_approval" if restore_pending else "workflow")
        graph.add_conditional_edges(
            "workflow", lambda s: "await_approval" if s["context"].get("pending") else END
        )
        graph.add_edge("await_approval", "execute_authorized")
        graph.add_edge("execute_authorized", END)
        return graph.compile(checkpointer=self.checkpointer)

    async def _list(
        self,
        p: ExtractedParameters,
        zone: str,
        tools: SchedulingTools,
        context: ConversationContext,
    ) -> AgentResponse:
        if p.reference and p.reference.pronoun:
            if not context.latest_uid:
                return response(
                    "There is no verified recent booking in this conversation. "
                    "Please identify the meeting.",
                    ConversationStatus.CLARIFICATION,
                )
            booking = await tools.get_booking(context.latest_uid)
            context.latest = booking
            context.booking_candidates = [booking]
            context.candidate_kind = "booking"
            context.candidates_expire_at = (self.clock() + timedelta(minutes=5)).isoformat()
            return response(
                "The referenced Cal.com booking exists; "
                f"its current status is {booking.status.value}.",
                bookings=candidates([booking]),
                tool_results=tools.results,
                display_timezone=zone,
            )
        window = resolve(p.temporal or TemporalExpression(day="today"), zone, self.clock, read=True)
        bookings = await tools.list_bookings(window, tuple(p.statuses))
        if p.attendee_name or p.attendee_email:
            bookings = [
                b
                for b in bookings
                if any(
                    (p.attendee_name is None or p.attendee_name.casefold() in a.name.casefold())
                    and (
                        p.attendee_email is None
                        or p.attendee_email.casefold() == a.email.casefold()
                    )
                    for a in b.attendees
                )
            ]
        context.slot_candidates = []
        context.parameters.selection = None
        context.booking_candidates = bookings
        context.candidate_kind = "booking"
        context.candidates_expire_at = (self.clock() + timedelta(minutes=5)).isoformat()
        complete = tools.results[-1].complete
        return response(
            "Cal.com bookings are listed below."
            if bookings
            else (
                "No matching Cal.com bookings were returned between "
                f"{window.start.astimezone(timezone(zone)):%Y-%m-%d %H:%M} and "
                f"{window.end.astimezone(timezone(zone)):%Y-%m-%d %H:%M} ({zone}). "
                "A booking outside this range may still exist."
            )
            + (
                " The result is incomplete; this does not establish that your schedule is free."
                if not complete
                else ""
            ),
            bookings=candidates(bookings),
            tool_results=tools.results,
            display_timezone=(p.temporal.timezone if p.temporal else None) or zone,
            recovery="Type resume to continue your active request." if context.intent else None,
        )

    async def _workflow(
        self, sid: UUID, zone: str, tools: SchedulingTools, context: ConversationContext
    ) -> AgentResponse:
        p = context.parameters
        selected = None
        if context.intent in {AgentIntent.CANCEL, AgentIntent.RESCHEDULE}:
            reference = p.reference or BookingReference()
            if reference.pronoun and context.latest_uid:
                context.latest = await tools.get_booking(context.latest_uid)
            if p.selection:
                reference = reference.model_copy(update={"ordinal": p.selection})
            refresh_candidates = bool(
                reference.ordinal
                and (
                    not context.booking_candidates
                    or not context.candidates_expire_at
                    or datetime.fromisoformat(context.candidates_expire_at) <= self.clock()
                )
            )
            if refresh_candidates:
                reference = reference.model_copy(update={"ordinal": None})
                p.selection = None
            if context.selected_uid:
                selected = await tools.get_booking(context.selected_uid)
            else:
                window = (
                    resolve(
                        TemporalExpression(day=reference.day or "today", time=reference.time),
                        zone,
                        self.clock,
                        read=True,
                    )
                    if reference.day or reference.time
                    else None
                )
                bookings = (
                    []
                    if reference.pronoun or reference.ordinal
                    else await tools.list_bookings(window)
                )
                choices = resolve_entity(
                    reference,
                    bookings,
                    context.latest,
                    context.booking_candidates,
                    context.candidates_expire_at,
                    self.clock,
                )
                if reference.time and re.fullmatch(r"\d{2}:\d{2}", reference.time):
                    choices = [
                        b
                        for b in choices
                        if b.start.astimezone(timezone(zone)).strftime("%H:%M") == reference.time
                    ]
                if not choices:
                    return response(
                        (
                            "No verified matching booking was found within the retrieved "
                            "Cal.com results. Listing may be incomplete."
                        ),
                        ConversationStatus.CLARIFICATION,
                        tool_results=tools.results,
                    )
                partial = bool(tools.results and not tools.results[-1].complete)
                if (
                    refresh_candidates
                    or len(choices) > 1
                    or (partial and not reference.pronoun and not reference.ordinal)
                ):
                    context.booking_candidates = choices
                    context.candidate_kind = "booking"
                    context.candidates_expire_at = (self.clock() + timedelta(minutes=5)).isoformat()
                    return response(
                        "Which meeting should I use? Choose its number.",
                        ConversationStatus.CLARIFICATION,
                        bookings=candidates(choices),
                    )
                selected = await tools.get_booking(choices[0].uid)
                context.selected_uid = selected.uid
                p.selection = None
            if context.intent == AgentIntent.CANCEL:
                request: Any = CancelBookingRequest(
                    uid=selected.uid, reason=p.reason or "Requested by account owner"
                )
                return await self._prepare(sid, zone, tools, context, request)
        if context.intent == AgentIntent.BOOK:
            if p.guests_unresolved:
                return response(
                    "Provide a valid email address for each additional guest.",
                    ConversationStatus.CLARIFICATION,
                    questions=["guest email addresses"],
                )
            missing = [
                name
                for name in ("attendee_name", "attendee_email", "duration")
                if getattr(p, name) is None
            ]
            if missing:
                return response(
                    "Please provide " + ", ".join(missing).replace("_", " ") + ".",
                    ConversationStatus.CLARIFICATION,
                    questions=missing,
                )
        duration = p.duration or (int(selected.minutes) if selected else None)
        if duration is None:
            raise ValueError("How many minutes should the meeting last?")
        effective_zone = p.temporal.timezone if p.temporal and p.temporal.timezone else zone
        window = resolve(
            p.temporal or TemporalExpression(),
            effective_zone,
            self.clock,
            duration,
            selected.start if selected else None,
        )
        if selected:
            event_id = selected.event_type_id
        else:
            tools.start("match_event_types")
            matches = await tools.services.event_types.match(duration)
            choices_events = [
                e
                for e in matches.matches
                if not p.event_preference or p.event_preference.casefold() in e.title.casefold()
            ]
            tools.record("match_event_types", len(choices_events))
            if not matches.matches:
                available = "; ".join(
                    e.title
                    + " ("
                    + ", ".join(str(d) for d in (e.durations or (e.duration,)))
                    + " minutes)"
                    for e in matches.alternatives
                    if e.supported
                )
                return response(
                    f"No compatible Cal.com event type is available for a {duration}-minute "
                    "meeting. "
                    + (
                        f"Available event types: {available}. "
                        f"These do not support {duration} minutes. "
                        if available
                        else "No supported event types are currently available. "
                    )
                    + f"To keep {duration} minutes, create or update an event type in Cal.com, "
                    "or open Event types to review an owned ordinary type. "
                    "You can also request a different supported duration; "
                    "I will not shorten the meeting automatically.",
                    ConversationStatus.CLARIFICATION,
                )
            if len(choices_events) != 1:
                titles = ", ".join(e.title + f" ({duration} minutes)" for e in matches.matches)
                return response(
                    f"Choose an event type that supports {duration} minutes by its title. "
                    "Available options: " + titles,
                    ConversationStatus.CLARIFICATION,
                )
            event_id = choices_events[0].id
        context.event_id = event_id
        query = AvailabilityQuery(
            event_type_id=event_id,
            window=window,
            duration=duration,
            timezone=effective_zone,
            booking_uid_to_reschedule=selected.uid if selected else None,
        )
        tools.start("get_available_slots")
        slots = await tools.services.availability.slots(query)
        tools.record("get_available_slots", len(slots))
        if not slots:
            tools.start("diagnose_availability")
            diagnosis = await tools.services.availability_diagnostics.diagnose(query)
            tools.record(
                "diagnose_availability",
                len(diagnosis.findings),
                complete=not diagnosis.unverified,
                limitation="diagnostic_reads_incomplete" if diagnosis.unverified else None,
            )
            return response(
                diagnosis.text(), ConversationStatus.CLARIFICATION, tool_results=tools.results
            )
        chosen = None
        if p.selection and context.candidate_kind == "slot" and not context.slot_candidates:
            p.selection = None
        if p.selection and context.candidate_kind == "slot":
            if (
                not context.candidates_expire_at
                or datetime.fromisoformat(context.candidates_expire_at) <= self.clock()
            ):
                raise ValueError("Those slots have expired. Please search again.")
            if p.selection > len(context.slot_candidates):
                raise ValueError("Choose a number from the displayed slots.")
            start = datetime.fromisoformat(context.slot_candidates[p.selection - 1]["start"])
            chosen = next((s for s in slots if s.start == start), None)
            if chosen is None:
                raise ValueError("That slot is no longer available. Please search again.")
        elif window.minutes == duration and len(slots) == 1:
            chosen = slots[0]
        if chosen is None:
            ranking = {}
            if not p.chronological:
                try:
                    from app.domain.time import day_bounds

                    first = slots[0].start.astimezone(timezone(effective_zone)).date()
                    last = slots[-1].end.astimezone(timezone(effective_zone)).date()
                    page = await tools.services.bookings.list(
                        BookingQuery(
                            window=TimeRange(
                                start=day_bounds(first, effective_zone)[0],
                                end=day_bounds(last, effective_zone)[1],
                            )
                        )
                    )
                except SchedulingError:
                    page = None
                ranked = SlotRankingService(self.slot_buffer, self.work_start, self.work_end).rank(
                    slots, page, effective_zone, p.preferred_window
                )
                slots = tuple(s for s, _ in ranked)
                ranking = {s.start: r for s, r in ranked}
                emit(
                    "slots_ranked",
                    candidate_count=len(slots),
                    complete=page.complete if page else False,
                )
            visible = slots[: p.candidate_count or 3]
            context.slot_candidates = [
                {"start": s.start.isoformat(), "end": s.end.isoformat()} for s in visible
            ]
            context.candidate_kind = "slot"
            context.candidates_expire_at = (self.clock() + timedelta(minutes=5)).isoformat()
            return response(
                "Choose one of these suggested slots, or type another start time and time zone. "
                "I will check its availability before preparing a new preview.",
                ConversationStatus.CLARIFICATION,
                slots=[
                    CandidateSlot(
                        recommendation=ranking.get(s.start),
                        candidate_id=str(i),
                        ordinal=i,
                        start=s.start.astimezone(timezone(effective_zone)).isoformat(),
                        end=s.end.astimezone(timezone(effective_zone)).isoformat(),
                        timezone=effective_zone,
                    )
                    for i, s in enumerate(visible, 1)
                ],
            )
        request = (
            RescheduleBookingRequest(
                uid=selected.uid,
                start=chosen.start,
                duration=duration,
                reason=p.reason or "Requested by account owner",
            )
            if selected
            else CreateBookingRequest(
                event_type_id=event_id,
                start=chosen.start,
                duration=duration,
                attendee=BookingAttendee(
                    name=p.attendee_name or "",
                    email=p.attendee_email or "",
                    timezone=effective_zone,
                ),
                fields={f.name: f.value for f in p.fields},
                guests=tuple(p.guests),
            )
        )
        return await self._prepare(sid, effective_zone, tools, context, request)

    async def _prepare(
        self,
        sid: UUID,
        zone: str,
        tools: SchedulingTools,
        context: ConversationContext,
        request: Any,
    ) -> AgentResponse:
        tools.start("prepare_action")
        pending = await tools.services.mutations.prepare(
            sid,
            request,
            idempotency_key="agent:" + str(context.graph_run).split(":")[-1],
            turn_owner=turn_lease.get(),
        )
        context.pending = pending
        if context.plan and execution_task.get():
            for planned in context.plan.ordered_tasks:
                if planned.task_id == execution_task.get():
                    planned.related_action_id = pending.action_id
        async with self.sessions() as db:
            action = await ActionRepository(db).get(pending.action_id, sid, self.mode)
            assert action is not None
            result_preview = preview(action, zone).preview
        tools.record("prepare_" + pending.kind.value)
        return response(
            (
                "Review this operation. Say Confirm to approve this exact "
                "preview, No to reject, or describe a change."
            ),
            ConversationStatus.CONFIRMATION,
            preview=result_preview,
            approval_action_id=pending.action_id,
        )
