"""Shared conversation service: durable turn admission, bounded graph and trusted consent."""

import logging
import re
from datetime import datetime, timedelta
from typing import Any, TypedDict
from uuid import UUID

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from langsmith import tracing_context
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agent.approval import approves, forbidden, normalized, rejects
from app.agent.time import resolve
from app.agent.tools import SchedulingTools, candidates, merge, resolve_entity
from app.core.logging import correlation_id
from app.db.models import Action, Message, Task
from app.domain.enums import ActionState, Intent, Mode, Role, TaskStatus
from app.domain.time import Clock, timezone, utc_now
from app.integrations.cal.errors import SchedulingError
from app.integrations.llm.provider import LanguageError, LLMProvider
from app.repositories.actions import ActionRepository
from app.repositories.conversations import ConversationRepository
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
from app.schemas.scheduling import (
    AvailabilityQuery,
    BookingAttendee,
    CancelBookingRequest,
    CreateBookingRequest,
    RescheduleBookingRequest,
)
from app.services.scheduling import SchedulingFactory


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
    ) -> None:
        self.sessions, self.scheduling, self.llm = sessions, scheduling, llm
        self.checkpointer, self.mode, self.clock = checkpointer, mode, clock

    async def create(self, zone: str) -> UUID:
        timezone(zone)
        async with self.sessions() as db, db.begin():
            return (await ConversationRepository(db).create(self.mode, zone)).id

    async def _admit(
        self, sid: UUID, turn: UserTurn
    ) -> tuple[UUID, UUID, str, ConversationContext] | AgentResponse:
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
                    if item.content != turn.text:
                        return response(
                            "That request identity was already used for different input.",
                            ConversationStatus.ERROR,
                            error_code="request_identity_mismatch",
                        )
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
            message = await ConversationRepository(db).add_message(sid, Role.USER, turn.text)
            message.details = {"request_id": str(turn.request_id), "processing": True}
            return task.id, message.id, owner.timezone, context

    async def _save(self, task_id: UUID, context: ConversationContext) -> None:
        async with self.sessions() as db, db.begin():
            task = await db.get(Task, task_id)
            assert task is not None
            task.parameters = {"agent_state": context.model_dump(mode="json")}
            task.status = (
                TaskStatus.BLOCKED
                if context.intent
                or (context.response and context.response.action_state == "UNKNOWN")
                else TaskStatus.FAILED
                if context.response and context.response.action_state == "FAILED"
                else TaskStatus.SUCCEEDED
            )
            if context.intent in {AgentIntent.BOOK, AgentIntent.CANCEL, AgentIntent.RESCHEDULE}:
                task.intent = Intent(context.intent.value)

    async def turn(self, sid: UUID, turn: UserTurn) -> AgentResponse:
        # Graph state contains private user data too; environment-enabled tracing
        # must not export it while full observability is outside this phase.
        with tracing_context(enabled=False):
            return await self._turn(sid, turn)

    async def _turn(self, sid: UUID, turn: UserTurn) -> AgentResponse:
        admitted = await self._admit(sid, turn)
        if isinstance(admitted, AgentResponse):
            return admitted
        task_id, message_id, zone, context = admitted
        token = correlation_id.set(str(turn.request_id))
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
            correlation_id.reset(token)
        if result.display_timezone is None:
            result.display_timezone = (
                context.parameters.temporal.timezone if context.parameters.temporal else None
            ) or zone
        logging.getLogger("calpilot").info(result.status.value)
        context.response = result
        async with self.sessions() as db, db.begin():
            message = await db.get(Message, message_id)
            task = await db.get(Task, task_id)
            assert message is not None and task is not None
            message.details = {
                "request_id": str(turn.request_id),
                "processing": False,
                "response": result.model_dump(mode="json"),
            }
            assistant = await ConversationRepository(db).add_message(
                sid, Role.ASSISTANT, result.text
            )
            assistant.details = {"response": result.model_dump(mode="json")}
            task.parameters = {"agent_state": context.model_dump(mode="json")}
            task.status = (
                TaskStatus.BLOCKED
                if context.intent
                or (context.response and context.response.action_state == "UNKNOWN")
                else TaskStatus.FAILED
                if context.response and context.response.action_state == "FAILED"
                else TaskStatus.SUCCEEDED
            )
            if context.intent in {AgentIntent.BOOK, AgentIntent.CANCEL, AgentIntent.RESCHEDULE}:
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
        tools = SchedulingTools(self.scheduling.for_session(sid))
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
        if context.pending:
            if not await self._pending(sid, context):
                context.pending = None
                return response(
                    (
                        "That confirmation is expired or no longer pending. Review the "
                        "request and ask for a fresh preview."
                    ),
                    ConversationStatus.CLARIFICATION,
                )
            if rejects(turn.text):
                await self._pending(sid, context, ActionState.REJECTED)
                context.pending = None
                context.intent = None
                return response("The proposed operation was rejected. No booking was changed.")
            if approves(turn.text, str(context.pending.action_id)):
                if not await self._pending(sid, context, ActionState.CONFIRMED):
                    return response("This approval is no longer valid.", ConversationStatus.ERROR)
                graph = self._graph(sid, task_id, zone, tools)
                config = {"configurable": {"thread_id": context.graph_run}, "recursion_limit": 8}
                snapshot = await graph.aget_state(config)
                # Durable action is authoritative; missing/stale checkpoint cannot execute.
                if not snapshot.next or snapshot.values.get("context", {}).get("pending", {}).get(
                    "action_id"
                ) != str(context.pending.action_id):
                    return response(
                        (
                            "The approval checkpoint could not be verified. Manual review is "
                            "required; nothing was dispatched."
                        ),
                        ConversationStatus.ERROR,
                    )
                outcome = await graph.ainvoke(Command(resume={"approved": True}), config)
                recovered = ConversationContext.model_validate(outcome["context"])
                context.__dict__.update(recovered.__dict__)
                assert context.response is not None
                return context.response
        if normalized(turn.text) == "resume" and context.intent:
            extraction = IntentExtractionResult(intent=AgentIntent.INFORMATION)
        else:
            extraction = await self.llm.interpret(
                turn.text, context.intent.value if context.intent else None
            )
        logging.getLogger("calpilot").info("workflow_routed")
        if extraction.multiple_operations:
            return response(
                "Which independent operation should I handle first?",
                ConversationStatus.CLARIFICATION,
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
        if extraction.intent in {AgentIntent.HELP, AgentIntent.UNSUPPORTED}:
            return response(
                "I can book, list, cancel or reschedule Cal.com meetings. Provide "
                "a date, duration and attendee for booking; I will ask before "
                "every change."
            )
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
        previous = context.parameters.model_dump()
        patch = extraction.parameters.model_dump()
        temporal = extraction.parameters.temporal
        if temporal is not None:
            old_time = previous.get("temporal") or {}
            if temporal.offset_minutes is not None:
                patch["temporal"] = temporal.model_dump()
                previous["temporal"] = {"timezone": old_time.get("timezone")}
            elif temporal.day is not None or temporal.time is not None:
                old_time["offset_minutes"] = None
                old_time["relative_to_booking"] = False
                if temporal.time is None and not temporal.ambiguous:
                    patch["temporal"]["ambiguous"] = old_time.get("ambiguous", False)
                previous["temporal"] = old_time
        if "different attendee" in turn.text.lower():
            previous["attendee_name"] = None
            previous["attendee_email"] = None
        context.parameters = ExtractedParameters.model_validate(merge(previous, patch))
        if extraction.parameters.temporal is not None:
            context.slot_candidates = []
        context.graph_run = thread_id(self.mode, sid) + ":turn:" + str(turn.request_id)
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

    def _graph(self, sid: UUID, task_id: UUID, zone: str, tools: SchedulingTools) -> Any:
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
            tools.start("execute_authorized")
            result = await tools.services.mutations.execute(context.pending)
            tools.record("execute_authorized", 1)
            context.pending = None
            if result.booking:
                context.latest = result.booking
                context.previous_uid = result.booking.previous_uid
            else:
                context.latest = None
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
            context.response = response(
                text,
                ConversationStatus.COMPLETED,
                action_state=result.state.value,
                booking_status=result.booking.status.value if result.booking else None,
                event=event,
                bookings=candidates([result.booking]) if result.booking else [],
                error_code=result.error_code,
            )
            await self._save(task_id, context)
            return {"context": context.model_dump(mode="json")}

        graph = StateGraph(GraphState)
        graph.add_node("workflow", workflow)
        graph.add_node("await_approval", approval)
        graph.add_node("execute_authorized", execute)
        graph.add_edge(START, "workflow")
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
            else "No matching Cal.com bookings were returned."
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
            if p.selection:
                reference = reference.model_copy(update={"ordinal": p.selection})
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
                if len(choices) > 1 or (
                    partial and not reference.pronoun and not reference.ordinal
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
            if len(choices_events) != 1:
                titles = ", ".join(
                    e.title + f" ({e.duration} minutes)" for e in matches.alternatives
                )
                return response(
                    "Choose a supported event type by its title. Available options: " + titles,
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
            return response(
                (
                    "No available slot was returned for that window. Please provide "
                    "another date or time window."
                ),
                ConversationStatus.CLARIFICATION,
            )
        chosen = None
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
            visible = slots[: p.candidate_count or 3]
            context.slot_candidates = [
                {"start": s.start.isoformat(), "end": s.end.isoformat()} for s in visible
            ]
            context.candidate_kind = "slot"
            context.candidates_expire_at = (self.clock() + timedelta(minutes=5)).isoformat()
            return response(
                "Choose an available slot by number.",
                ConversationStatus.CLARIFICATION,
                slots=[
                    CandidateSlot(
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
            sid, request, idempotency_key="agent:" + str(context.graph_run).split(":")[-1]
        )
        context.pending = pending
        async with self.sessions() as db:
            action = await ActionRepository(db).get(pending.action_id, sid, self.mode)
            assert action is not None
            preview = {
                "operation": pending.kind.value,
                "parameters": {
                    k: v
                    for k, v in action.payload["request"].items()
                    if k not in {"uid", "event_type_id"}
                },
                "original": {
                    k: v
                    for k, v in (action.payload.get("original") or {}).items()
                    if k in {"title", "start", "end", "attendees", "status"}
                }
                or None,
                "timezone": zone,
                "expires_at": pending.expires_at.isoformat(),
            }
        tools.record("prepare_" + pending.kind.value)
        return response(
            (
                "Review this operation. Say Confirm to approve this exact "
                "preview, No to reject, or describe a change."
            ),
            ConversationStatus.CONFIRMATION,
            preview=preview,
        )
