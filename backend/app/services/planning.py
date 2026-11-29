"""Bounded sequential coordination around the existing shared single-intent workflow."""

from typing import TYPE_CHECKING
from uuid import UUID, uuid4, uuid5

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.approval import forbidden, normalized
from app.agent.understanding import ground, latest_booking_read, merge_parameters
from app.db.models import Message, Task
from app.domain.enums import ActionState, Intent, TaskStatus
from app.integrations.cal.errors import AuthorizationFailure, SchedulingError
from app.repositories.actions import ActionRepository
from app.repositories.conversations import ConversationRepository
from app.runtime.events import emit
from app.runtime.fencing import require_turn, turn_lease
from app.schemas.agent import (
    AgentIntent,
    AgentResponse,
    BookingReference,
    ConversationContext,
    ConversationStatus,
    ExtractedParameters,
    IntentExtractionResult,
    PlannedTask,
    PlanTaskResult,
    TaskPlan,
    TaskProposal,
    TemporalExpression,
    UserTurn,
)
from app.schemas.scheduling import Booking, BookingStatus

if TYPE_CHECKING:
    from app.services.conversation import ConversationService

WRITES = {AgentIntent.BOOK, AgentIntent.CANCEL, AgentIntent.RESCHEDULE}
READS = {AgentIntent.LIST, AgentIntent.SUMMARY}
TERMINAL = {"succeeded", "failed", "rejected", "skipped"}


def validate_proposals(tasks: list[TaskProposal], maximum: int) -> None:
    if not 2 <= len(tasks) <= maximum:
        raise ValueError(f"Please narrow the request to between two and {maximum} tasks.")
    for index, task in enumerate(tasks):
        if task.intent not in WRITES | READS:
            raise ValueError("Each planned task must be one supported scheduling operation.")
        if len(task.depends_on) > 1 or any(i < 0 or i >= index for i in task.depends_on):
            raise ValueError(
                "Dependencies must refer to one earlier task; cycles and "
                "forward references are unsupported."
            )
        if task.use_freed_time and (
            task.intent != AgentIntent.BOOK
            or not task.depends_on
            or tasks[task.depends_on[0]].intent != AgentIntent.CANCEL
        ):
            raise ValueError("Freed-time booking requires one earlier cancellation task.")


async def persist_children(db: AsyncSession, plan: TaskPlan) -> None:
    for item in plan.ordered_tasks:
        task = await db.get(Task, item.task_id)
        if task is None or task.session_id != plan.session_id:
            raise AuthorizationFailure()
        task.parameters = {"plan_id": str(plan.plan_id), "planned": item.model_dump(mode="json")}
        task.status = (
            TaskStatus.SUCCEEDED
            if item.status == "succeeded"
            else TaskStatus.FAILED
            if item.status in {"failed", "rejected"}
            else TaskStatus.RUNNING
            if item.status == "executing"
            else TaskStatus.PENDING
            if item.status == "pending"
            else TaskStatus.BLOCKED
        )


class PlanCoordinator:
    def __init__(self, service: "ConversationService") -> None:
        self.s = service

    async def invoke(
        self,
        sid: UUID,
        root: UUID,
        zone: str,
        ctx: ConversationContext,
        turn: UserTurn,
        extraction: IntentExtractionResult | None = None,
        internal_task: PlannedTask | None = None,
    ) -> AgentResponse:
        from app.services.conversation import button_event, execution_task, planned_extraction

        token = planned_extraction.set(extraction)
        scope = execution_task.set(
            internal_task.task_id
            if internal_task
            else ctx.plan.active_task_id
            if ctx.plan
            else None
        )
        approval = button_event.set(None) if internal_task else None
        try:
            # This neutral internal input cannot authorize any graph resume. Actual
            # human input is used only when resuming the already active task.
            incoming = (
                turn.model_copy(update={"text": "Continue planned task."})
                if internal_task
                else turn
            )
            return await self.s._single(sid, root, zone, ctx, incoming)
        finally:
            if approval is not None:
                button_event.reset(approval)
            execution_task.reset(scope)
            planned_extraction.reset(token)

    async def turn(
        self, sid: UUID, root: UUID, zone: str, ctx: ConversationContext, turn: UserTurn
    ) -> AgentResponse:
        if ctx.plan and ctx.plan.status not in {"completed", "partial_failure"}:
            return await self.resume(sid, root, zone, ctx, turn)
        if (
            ctx.pending
            or ctx.intent
            or forbidden(turn.text)
            or normalized(turn.text) in {"recover", "reconcile", "resume"}
        ):
            return await self.invoke(sid, root, zone, ctx, turn)
        if latest_booking_read(turn.text):
            return await self.invoke(
                sid,
                root,
                zone,
                ctx,
                turn,
                IntentExtractionResult(
                    intent=AgentIntent.LIST,
                    parameters=ExtractedParameters(reference=BookingReference(pronoun=True)),
                ),
            )
        emit("status_update", phase="interpretation_started")
        extraction = ground(await self.s.llm.interpret(turn.text, None), turn.text)
        emit("status_update", phase="interpretation_completed", intent=extraction.intent.value)
        if not extraction.tasks and not extraction.multiple_operations:
            return await self.invoke(sid, root, zone, ctx, turn, extraction)
        validate_proposals(extraction.tasks, self.s.max_plan_tasks)
        async with self.s.sessions() as db, db.begin():
            await require_turn(db, turn_lease.get())
            created: list[PlannedTask] = []
            for proposal in extraction.tasks:
                row = await ConversationRepository(db).create_task(
                    sid,
                    Intent.LIST
                    if proposal.intent == AgentIntent.SUMMARY
                    else Intent(proposal.intent.value),
                    {},
                    created[proposal.depends_on[0]].task_id if proposal.depends_on else None,
                )
                created.append(
                    PlannedTask(
                        task_id=row.id,
                        intent=proposal.intent,
                        description=proposal.description,
                        parameters=proposal.parameters,
                        dependencies=[created[i].task_id for i in proposal.depends_on],
                        requires_confirmation=proposal.intent in WRITES,
                        use_freed_time=proposal.use_freed_time,
                    )
                )
            ctx.plan = TaskPlan(
                plan_id=uuid4(),
                session_id=sid,
                mode=self.s.mode.value,
                originating_request_id=turn.request_id,
                ordered_tasks=created,
            )
            owner = await db.get(Task, root)
            assert owner is not None and owner.session_id == sid
            owner.parameters = {"agent_state": ctx.model_dump(mode="json")}
            await persist_children(db, ctx.plan)
        emit("plan_created", plan_id=str(ctx.plan.plan_id), task_count=len(created))
        return await self.advance(sid, root, zone, ctx, turn)

    async def refresh(self, sid: UUID, ctx: ConversationContext) -> None:
        assert ctx.plan
        for item in ctx.plan.ordered_tasks:
            if item.status in TERMINAL:
                continue
            if (
                not item.related_action_id
                and item.requires_confirmation
                and item.status == "executing"
            ):
                async with self.s.sessions() as db:
                    message = await db.scalar(
                        select(Message)
                        .where(
                            Message.session_id == sid,
                            Message.details["plan_task_id"].astext == str(item.task_id),
                        )
                        .order_by(Message.sequence.desc())
                        .limit(1)
                    )
                    if message is not None:
                        from app.db.models import Action

                        key = "agent:" + str(uuid5(item.task_id, message.details["request_id"]))
                        action = await db.scalar(
                            select(Action).where(
                                Action.session_id == sid,
                                Action.mode == self.s.mode,
                                Action.idempotency_key == key,
                            )
                        )
                        if action is not None:
                            item.related_action_id = action.id
            if not item.related_action_id:
                continue
            async with self.s.sessions() as db:
                action = await ActionRepository(db).get(item.related_action_id, sid, self.s.mode)
                if action is None:
                    raise AuthorizationFailure()
                state = action.state
                uid = action.external_booking_uid
                original = action.payload.get("original")
                outcome = action.result or {}
            if state == ActionState.PENDING:
                if ctx.pending is None and ctx.plan.active_task_id == item.task_id:
                    from app.services.recovery.turns import prepared

                    ctx.pending = prepared(action)
                    ctx.intent = item.intent
                    ctx.graph_run = None
                item.status = "waiting_approval"
            elif state in {ActionState.SUPERSEDED, ActionState.EXPIRED}:
                item.status = "waiting_information"
                ctx.pending = None
                ctx.intent = item.intent
                ctx.parameters = item.parameters.model_copy(deep=True)
                item.error = "A fresh preview and independent approval are required."
            elif state == ActionState.SUCCEEDED:
                item.status = "succeeded"
                item.result = PlanTaskResult(
                    text="Verified durable operation result.", action_state=state.value
                )
                if (
                    item.intent == AgentIntent.CANCEL
                    and original
                    and outcome.get("status") == "cancelled"
                ):
                    item.outcome_booking = Booking.model_validate(original).model_copy(
                        update={"status": BookingStatus.CANCELLED}
                    )
                elif uid:
                    ctx.latest_uid = uid
                    try:
                        item.outcome_booking = await self.s.scheduling.for_session(
                            sid
                        ).bookings.get(uid)
                    except SchedulingError:
                        item.error = (
                            "Verified operation; current booking details require a fresh read."
                        )
                if item.outcome_booking:
                    ctx.latest = item.outcome_booking
                    ctx.latest_uid = item.outcome_booking.uid
                ctx.pending = None
                ctx.intent = None
            elif state in {ActionState.UNKNOWN, ActionState.RECONCILING, ActionState.EXECUTING}:
                item.status = "unknown"
                item.error = "Read-only reconciliation required; no mutation replay."
            elif state in {ActionState.FAILED, ActionState.REJECTED}:
                item.status = "rejected" if state == ActionState.REJECTED else "failed"
                item.result = PlanTaskResult(
                    text="Operation rejected."
                    if state == ActionState.REJECTED
                    else "Operation failed.",
                    action_state=state.value,
                )
                ctx.pending = None
                ctx.intent = None

    async def resume(
        self, sid: UUID, root: UUID, zone: str, ctx: ConversationContext, turn: UserTurn
    ) -> AgentResponse:
        assert ctx.plan
        if ctx.plan.session_id != sid or ctx.plan.mode != self.s.mode.value:
            raise AuthorizationFailure()
        await self.refresh(sid, ctx)
        active = next(
            (t for t in ctx.plan.ordered_tasks if t.task_id == ctx.plan.active_task_id), None
        )
        if normalized(turn.text) in {"reconcile", "recover"}:
            result = await self.invoke(sid, root, zone, ctx, turn)
            await self.refresh(sid, ctx)
            if any(t.status == "unknown" for t in ctx.plan.ordered_tasks):
                return await self.attach(root, ctx, result)
            return await self.advance(sid, root, zone, ctx, turn)
        # An explicit targeted update never changes a completed task or another
        # task's participant parameters. Current-task edits use the normal workflow.
        import re

        target_extraction = None
        target = re.match(r"(?:for )?task (\d+)[:,]?\s+", turn.text, re.I)
        if target:
            index = int(target[1]) - 1
            if not 0 <= index < len(ctx.plan.ordered_tasks):
                return await self.attach(
                    root, ctx, AgentResponse(text="Choose an existing task number.")
                )
            item = ctx.plan.ordered_tasks[index]
            if item.status in TERMINAL or item.status == "unknown":
                return await self.attach(
                    root,
                    ctx,
                    AgentResponse(
                        text=(
                            "Completed or uncertain tasks cannot be edited. "
                            "Review their results first."
                        )
                    ),
                )
            parsed = ground(
                await self.s.llm.interpret(turn.text[target.end() :], item.intent.value),
                turn.text[target.end() :],
            )
            if item.task_id != ctx.plan.active_task_id:
                item.parameters = merge_parameters(item.parameters, parsed.parameters)
                return await self.attach(
                    root,
                    ctx,
                    AgentResponse(
                        text=(
                            f"Updated task {index + 1}; the active task still needs its own "
                            "information or approval."
                        ),
                        preview=ctx.response.preview if ctx.pending and ctx.response else None,
                        status=ConversationStatus.CONFIRMATION
                        if ctx.pending
                        else ConversationStatus.CLARIFICATION,
                    ),
                )
            target_extraction = parsed
        if active and active.status == "executing":
            if ctx.pending:
                active.related_action_id = ctx.pending.action_id
                active.status = "waiting_approval"
            elif active.related_action_id is None:
                if normalized(turn.text) not in {"continue", "resume"}:
                    return await self.attach(
                        root,
                        ctx,
                        AgentResponse(
                            text=(
                                "The interrupted task has no verified outcome. Type continue "
                                "to review it; no mutation will be replayed."
                            )
                        ),
                    )
                active.status = "pending"
                ctx.intent = None
                return await self.advance(sid, root, zone, ctx, turn)
        if active and active.status in {"waiting_information", "waiting_approval", "executing"}:
            if not ctx.pending and ctx.intent is None and active.intent in WRITES:
                ctx.intent = active.intent
                ctx.parameters = active.parameters.model_copy(deep=True)
            if active.intent in READS and active.status == "waiting_information":
                followup = ground(
                    await self.s.llm.interpret(turn.text, active.intent.value), turn.text
                )
                active.parameters = merge_parameters(active.parameters, followup.parameters)
                target_extraction = IntentExtractionResult(
                    intent=active.intent, parameters=active.parameters
                )
            result = await self.invoke(sid, root, zone, ctx, turn, target_extraction)
            assert ctx.plan
            active = next(t for t in ctx.plan.ordered_tasks if t.task_id == active.task_id)
            # Read-only interruptions do not complete the outstanding mutation.
            if ctx.pending and result.preview is None and result.action_state is None:
                return await self.attach(root, ctx, result)
            await self.refresh(sid, ctx)
            if active.status not in {"rejected", "failed"}:
                self.record(ctx, active, result)
            if active.status in {"waiting_information", "waiting_approval", "unknown"}:
                return await self.attach(root, ctx, result)
            if result.action_state:
                emit("action_result", response=result.model_dump(mode="json"))
            return await self.advance(sid, root, zone, ctx, turn, result)
        if active and active.status == "unknown":
            return await self.attach(root, ctx, await self.invoke(sid, root, zone, ctx, turn))
        return await self.advance(sid, root, zone, ctx, turn)

    def record(self, ctx: ConversationContext, item: PlannedTask, result: AgentResponse) -> None:
        if item.intent in WRITES:
            item.parameters = ctx.parameters.model_copy(deep=True)
        item.result = PlanTaskResult(
            text=result.text, action_state=result.action_state, daily_summary=result.daily_summary
        )
        if ctx.pending:
            item.related_action_id = ctx.pending.action_id
            item.status = "waiting_approval"
        elif result.action_state in {"UNKNOWN", "EXECUTING", "RECONCILING"}:
            item.status = "unknown"
        elif result.action_state == "FAILED" or result.status == ConversationStatus.ERROR:
            item.status = "failed"
        elif result.status == ConversationStatus.CLARIFICATION:
            item.status = "waiting_information"
            item.unresolved_parameters = result.questions or [result.text]
        elif item.requires_confirmation and result.action_state != "SUCCEEDED":
            item.status = "waiting_information"
            item.error = (
                "No verified mutation result. Review the request and prepare a fresh preview."
            )
        else:
            item.status = "succeeded"
            item.unresolved_parameters = []
        if result.bookings and result.action_state == "SUCCEEDED":
            item.outcome_booking = result.bookings[0].booking
        if item.status == "succeeded":
            ctx.intent = None
        emit(
            "task_completed" if item.status in TERMINAL else "plan_updated",
            task_id=str(item.task_id),
            status=item.status,
        )

    async def advance(
        self,
        sid: UUID,
        root: UUID,
        zone: str,
        ctx: ConversationContext,
        turn: UserTurn,
        previous: AgentResponse | None = None,
    ) -> AgentResponse:
        last = previous or AgentResponse(text="Plan restored.")
        assert ctx.plan
        for _ in range(self.s.max_plan_tasks):
            plan = ctx.plan
            assert plan
            eligible = None
            for item in plan.ordered_tasks:
                if item.status in TERMINAL or item.status in {
                    "waiting_information",
                    "waiting_approval",
                    "executing",
                    "unknown",
                }:
                    continue
                dependencies = [t for t in plan.ordered_tasks if t.task_id in item.dependencies]
                uncertain = any(t.status == "unknown" for t in plan.ordered_tasks)
                failed = any(t.status in {"failed", "rejected"} for t in plan.ordered_tasks)
                if any(t.status != "succeeded" for t in dependencies) or (
                    item.requires_confirmation and (uncertain or failed)
                ):
                    item.status = "blocked"
                    item.error = "Prerequisite unverified or a previous mutation needs review."
                    emit("task_blocked", task_id=str(item.task_id))
                    continue
                item.status = "pending"
                if item.use_freed_time:
                    prior_booking = dependencies[0].outcome_booking
                    if prior_booking is None:
                        item.status = "blocked"
                        item.error = "Verified prerequisite booking details are required."
                        continue
                    local = prior_booking.start.astimezone(__import__("zoneinfo").ZoneInfo(zone))
                    item.parameters.temporal = TemporalExpression(
                        day=local.date().isoformat(), time=local.strftime("%H:%M"), timezone=zone
                    )
                    item.parameters.duration = item.parameters.duration or int(
                        prior_booking.minutes
                    )
                eligible = item
                break
            if eligible is None:
                break
            eligible.status = "executing"
            plan.active_task_id = eligible.task_id
            plan.status = "executing"
            ctx.intent = None
            ctx.parameters = ExtractedParameters()
            ctx.pending = None
            ctx.selected_uid = None
            ctx.slot_candidates = []
            ctx.booking_candidates = []
            ctx.candidate_kind = None
            await self.s._save(root, ctx)
            emit("task_started", task_id=str(eligible.task_id), intent=eligible.intent.value)
            result = await self.invoke(
                sid,
                root,
                zone,
                ctx,
                turn,
                IntentExtractionResult(intent=eligible.intent, parameters=eligible.parameters),
                eligible,
            )
            assert ctx.plan
            eligible = next(t for t in ctx.plan.ordered_tasks if t.task_id == eligible.task_id)
            self.record(ctx, eligible, result)
            last = result
            await self.s._save(root, ctx)
            if eligible.status in {"waiting_information", "waiting_approval", "unknown"}:
                return await self.attach(root, ctx, result)
            if result.action_state:
                emit("action_result", response=result.model_dump(mode="json"))
        return await self.attach(root, ctx, last)

    async def attach(
        self, root: UUID, ctx: ConversationContext, result: AgentResponse
    ) -> AgentResponse:
        assert ctx.plan
        for item in ctx.plan.ordered_tasks:
            dependencies = [t for t in ctx.plan.ordered_tasks if t.task_id in item.dependencies]
            if item.status == "pending" and any(
                t.status in {"failed", "rejected", "unknown"} for t in dependencies
            ):
                item.status = "blocked"
                item.error = "Prerequisite outcome is not verified successful."
        statuses = [t.status for t in ctx.plan.ordered_tasks]
        if "unknown" in statuses:
            ctx.plan.status = "unknown"
        elif "waiting_approval" in statuses:
            ctx.plan.status = "waiting_approval"
        elif "waiting_information" in statuses:
            ctx.plan.status = "waiting_information"
        elif all(s == "succeeded" for s in statuses):
            ctx.plan.status = "completed"
        elif all(s in TERMINAL | {"blocked"} for s in statuses):
            ctx.plan.status = "partial_failure"
        else:
            ctx.plan.status = "ready"
        ctx.plan.aggregate_result = (
            f"{statuses.count('succeeded')} succeeded, {statuses.count('failed')} failed, "
            f"{statuses.count('rejected')} rejected, {statuses.count('blocked')} blocked, "
            f"{statuses.count('unknown')} unknown."
        )
        result.plan = ctx.plan.model_copy(deep=True)
        if ctx.plan.status in {"completed", "partial_failure"}:
            result.text = "Plan finished: " + ctx.plan.aggregate_result + " " + result.text
            emit("plan_completed", status=ctx.plan.status)
        ctx.response = result
        await self.s._save(root, ctx)
        emit("plan_updated", status=ctx.plan.status, plan_id=str(ctx.plan.plan_id))
        return result
