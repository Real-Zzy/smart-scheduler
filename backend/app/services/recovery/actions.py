"""Fenced, on-demand read-only reconciliation. No mutation method is called here."""

import logging
import time
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.logging import correlation_id
from app.db.models import Action, OperationAttempt, Task
from app.domain.actions import payload_hash
from app.domain.enums import ActionState, ActionType
from app.domain.time import Clock, utc_now
from app.integrations.cal.errors import AuthorizationFailure, BookingNotFound, SchedulingError
from app.repositories.actions import ActionRepository
from app.repositories.conversations import ConversationRepository
from app.schemas.recovery import RecoveryOutcome, RecoveryResult
from app.schemas.scheduling import Booking, BookingAttendee, BookingQuery, BookingStatus, TimeRange
from app.services.scheduling import SchedulingServices


class ActionRecoveryService:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        services: SchedulingServices,
        session_id: UUID,
        clock: Clock = utc_now,
        stale_seconds: int = 900,
    ) -> None:
        if stale_seconds < 1:
            raise ValueError("Recovery staleness must be positive.")
        self.sessions, self.services, self.sid = sessions, services, session_id
        self.mode, self.clock, self.stale_seconds = services.provider.mode, clock, stale_seconds

    async def owned(self, db: AsyncSession, action_id: UUID) -> Action:
        owner = await ConversationRepository(db).get(self.sid, self.mode)
        if owner is None or owner.archived_at:
            raise AuthorizationFailure()
        action = await db.scalar(
            select(Action)
            .where(Action.id == action_id, Action.session_id == self.sid, Action.mode == self.mode)
            .with_for_update()
        )
        if action is None or payload_hash(action.payload) != action.payload_hash:
            raise AuthorizationFailure()
        return action

    async def stale_locked(self, db: AsyncSession, action: Action) -> None:
        now = self.clock()
        stamp = (action.result or {}).get("execution_started_at")
        started = datetime.fromisoformat(stamp) if stamp else action.claimed_at
        if (
            action.state != ActionState.EXECUTING
            or started is None
            or now - started < timedelta(seconds=self.stale_seconds)
        ):
            return
        attempt = await db.scalar(
            select(OperationAttempt).where(
                OperationAttempt.action_id == action.id, OperationAttempt.attempt_number == 1
            )
        )
        known_unsent = (action.result or {}).get("execution_protocol") == 2 and attempt is None
        target = ActionState.FAILED if known_unsent else ActionState.UNKNOWN
        if await ActionRepository(db).transition(
            action.id, self.sid, self.mode, ActionState.EXECUTING, target
        ):
            action.result = {
                **(action.result or {}),
                "state": target.value,
                "dispatched": False if known_unsent else None,
                "error_code": "recovered_before_dispatch"
                if known_unsent
                else "stale_execution_uncertain",
                "recovery": {
                    "kind": "stale_execution",
                    "at": now.isoformat(),
                    "definitively_unsent": known_unsent,
                },
            }
            logging.getLogger("calpilot").info("stale_execution_recovered")

    async def inspect(self, action_id: UUID) -> RecoveryResult:
        async with self.sessions() as db, db.begin():
            action = await self.owned(db, action_id)
            await self.stale_locked(db, action)
        async with self.sessions() as db:
            found = await ActionRepository(db).get(action_id, self.sid, self.mode)
            assert found is not None
            action = found
            known = (action.result or {}).get("error_code") == "recovered_before_dispatch"
            return RecoveryResult(
                action_id=action.id,
                state=action.state,
                outcome=RecoveryOutcome.VERIFIED_FAILURE
                if known
                else RecoveryOutcome.NOT_APPLICABLE,
                reason="definitively_not_dispatched" if known else "authoritative_state",
                new_confirmation_required=known,
            )

    async def reconcile(self, action_id: UUID) -> RecoveryResult:
        started_at = time.monotonic()
        await self.inspect(action_id)
        token = uuid4().hex
        async with self.sessions() as db, db.begin():
            action = await self.owned(db, action_id)
            if action.state == ActionState.RECONCILING:
                started = (action.result or {}).get("reconciliation_started_at")
                if not started or self.clock() - datetime.fromisoformat(started) < timedelta(
                    seconds=self.stale_seconds
                ):
                    return RecoveryResult(
                        action_id=action.id,
                        state=action.state,
                        outcome=RecoveryOutcome.NOT_APPLICABLE,
                        reason="reconciliation_in_progress",
                    )
                await ActionRepository(db).transition(
                    action.id, self.sid, self.mode, ActionState.RECONCILING, ActionState.UNKNOWN
                )
                await db.refresh(action)
            if action.state != ActionState.UNKNOWN:
                return RecoveryResult(
                    action_id=action.id,
                    state=action.state,
                    outcome=RecoveryOutcome.NOT_APPLICABLE,
                    reason="authoritative_state",
                )
            assert await ActionRepository(db).transition(
                action.id, self.sid, self.mode, ActionState.UNKNOWN, ActionState.RECONCILING
            )
            action.result = {
                **(action.result or {}),
                "reconciliation_token": token,
                "reconciliation_started_at": self.clock().isoformat(),
            }
            number = (
                await db.scalar(
                    select(func.max(OperationAttempt.attempt_number)).where(
                        OperationAttempt.action_id == action.id
                    )
                )
                or 0
            ) + 1
            row = await ActionRepository(db).record_attempt(
                action.id, number, correlation_id.get() or uuid4().hex
            )
            row.details = {"kind": "reconciliation", "dispatch_intent": False, "token": token}
            payload, kind = action.payload, action.kind
            dispatch = await db.scalar(
                select(OperationAttempt).where(
                    OperationAttempt.action_id == action.id, OperationAttempt.attempt_number == 1
                )
            )
            receipt = dict((dispatch.details if dispatch else {}).get("verified_response") or {})
        logging.getLogger("calpilot").info("reconciliation_started")
        try:
            result = await self._read(action_id, kind, payload, receipt)
        except BookingNotFound:
            result = RecoveryResult(
                action_id=action_id,
                state=ActionState.UNKNOWN,
                outcome=RecoveryOutcome.INCONCLUSIVE,
                reason="not_found_is_not_proof",
            )
        except SchedulingError as error:
            result = RecoveryResult(
                action_id=action_id,
                state=ActionState.UNKNOWN,
                outcome=RecoveryOutcome.PROVIDER_UNAVAILABLE,
                reason=error.code,
            )
        except Exception:
            result = RecoveryResult(
                action_id=action_id,
                state=ActionState.UNKNOWN,
                outcome=RecoveryOutcome.INCONCLUSIVE,
                reason="evidence_could_not_be_validated",
            )
        # A unique claim token fences a late reader after stale-claim recovery.
        async with self.sessions() as db, db.begin():
            action = await self.owned(db, action_id)
            if (
                action.state != ActionState.RECONCILING
                or (action.result or {}).get("reconciliation_token") != token
            ):
                return RecoveryResult(
                    action_id=action.id,
                    state=action.state,
                    outcome=RecoveryOutcome.NOT_APPLICABLE,
                    reason="reconciliation_claim_lost",
                )
            target = (
                ActionState.SUCCEEDED
                if result.outcome == RecoveryOutcome.VERIFIED_SUCCESS
                else ActionState.UNKNOWN
            )
            assert await ActionRepository(db).transition(
                action.id, self.sid, self.mode, ActionState.RECONCILING, target
            )
            evidence = {
                "kind": "reconciliation",
                "outcome": result.outcome.value,
                "reason": result.reason,
                "causal_proof": result.causal_proof,
                "candidate_uids": result.candidate_uids[:5],
                "at": self.clock().isoformat(),
                "duration_ms": round((time.monotonic() - started_at) * 1000, 3),
                "read_attempt_number": number,
            }
            action.result = {**(action.result or {}), "state": target.value, "recovery": evidence}
            if result.booking:
                action.external_booking_uid = result.booking.uid
                action.result = {
                    **action.result,
                    "uid": result.booking.uid,
                    "status": result.booking.status.value,
                    "previous_uid": result.booking.previous_uid,
                    "replacement_uid": result.booking.replacement_uid,
                }
            if result.booking:
                tasks = list(
                    await db.scalars(
                        select(Task)
                        .where(Task.session_id == self.sid, Task.parameters.has_key("agent_state"))
                        .limit(20)
                        .with_for_update()
                    )
                )
                for task in tasks:
                    ctx = dict(task.parameters["agent_state"])
                    pointer = (ctx.get("pending") or {}).get("action_id") or ctx.get(
                        "recovery_action_id"
                    )
                    if pointer == str(action.id):
                        ctx.update(
                            {
                                "pending": None,
                                "intent": None,
                                "recovery_action_id": None,
                                "latest": result.booking.model_dump(mode="json"),
                                "latest_uid": result.booking.uid,
                                "previous_uid": result.booking.previous_uid,
                                "booking_candidates": [],
                                "slot_candidates": [],
                            }
                        )
                        task.parameters = {"agent_state": ctx}
            finished_row = await db.scalar(
                select(OperationAttempt).where(
                    OperationAttempt.action_id == action.id,
                    OperationAttempt.attempt_number == number,
                )
            )
            assert finished_row is not None
            finished_row.details = {**finished_row.details, **evidence, "dispatch_intent": False}
        logging.getLogger("calpilot").info(
            "reconciliation_completed_" + result.outcome.value,
            extra={
                "duration_ms": round((time.monotonic() - started_at) * 1000, 3),
                "attempt_count": number,
            },
        )
        return result.model_copy(update={"state": target})

    async def _read(
        self, identity: UUID, kind: ActionType, payload: dict[str, Any], receipt: dict[str, Any]
    ) -> RecoveryResult:
        if kind in {ActionType.EDIT_EVENT_TYPE, ActionType.CREATE_EVENT_TYPE}:
            return RecoveryResult(
                action_id=identity,
                state=ActionState.UNKNOWN,
                outcome=RecoveryOutcome.INCONCLUSIVE,
                reason="event_type_creation_requires_manual_review"
                if kind == ActionType.CREATE_EVENT_TYPE
                else "event_type_edit_requires_manual_review",
            )
        profile = await self.services.account.get(fresh=True)
        if profile.id != payload["account_id"]:
            raise AuthorizationFailure()
        req = payload["request"]

        def result(
            reason: str, booking: Booking | None = None, causal: bool = False
        ) -> RecoveryResult:
            return RecoveryResult(
                action_id=identity,
                state=ActionState.SUCCEEDED if booking else ActionState.UNKNOWN,
                outcome=RecoveryOutcome.VERIFIED_SUCCESS
                if booking
                else RecoveryOutcome.INCONCLUSIVE,
                reason=reason,
                booking=booking,
                causal_proof=causal,
            )

        def target(
            b: Booking,
            attendee: tuple[BookingAttendee, ...],
            event: int,
            guests: tuple[str, ...] = (),
        ) -> bool:
            return (
                b.event_type_id == event
                and b.attendees == attendee
                and set(b.guests) == set(guests)
                and b.start == datetime.fromisoformat(req["start"])
                and b.minutes == req["duration"]
                and b.status in {BookingStatus.ACCEPTED, BookingStatus.PENDING}
            )

        if kind == ActionType.BOOK:
            attendee = (BookingAttendee.model_validate(req["attendee"]),)
            if receipt.get("uid"):
                b = await self.services.bookings.get(receipt["uid"])
                return (
                    result("verified_dispatch_receipt", b, True)
                    if target(b, attendee, req["event_type_id"], tuple(req.get("guests", [])))
                    else result("receipt_identity_changed")
                )
            start = datetime.fromisoformat(req["start"])
            page = await self.services.bookings.list(
                BookingQuery(
                    window=TimeRange(start=start, end=start + timedelta(minutes=req["duration"])),
                    max_pages=3,
                )
            )
            plausible = [
                b.uid
                for b in page.bookings
                if target(b, attendee, req["event_type_id"], tuple(req.get("guests", [])))
            ]
            return result(
                "missing_operation_correlation" if page.complete else "incomplete_provider_results"
            ).model_copy(update={"candidate_uids": plausible[:5]})
        original = Booking.model_validate(payload["original"])
        current = await self.services.bookings.get(req["uid"])
        if (
            current.event_type_id != original.event_type_id
            or current.attendees != original.attendees
            or set(current.guests) != set(original.guests)
        ):
            return result("target_identity_changed")
        if kind == ActionType.CANCEL:
            if current.start != original.start or current.end != original.end:
                return result("target_identity_changed")
            return (
                result("desired_cancelled_state_verified", current)
                if current.status == BookingStatus.CANCELLED
                else result("target_not_yet_cancelled")
            )
        if current.uid == original.uid and target(
            current, original.attendees, original.event_type_id, original.guests
        ):
            return result(
                "desired_rescheduled_state_verified",
                current,
                bool(receipt.get("uid") == current.uid),
            )
        replacement_uid = current.replacement_uid or receipt.get("uid")
        if not replacement_uid or replacement_uid == current.uid:
            return result("replacement_link_not_available")
        replacement = await self.services.bookings.get(replacement_uid)
        if replacement.previous_uid != original.uid or not target(
            replacement, original.attendees, original.event_type_id, original.guests
        ):
            return result("replacement_relationship_conflicts")
        if current.replacement_uid and current.replacement_uid != replacement.uid:
            return result("replacement_relationship_conflicts")
        return result(
            "linked_replacement_verified", replacement, bool(receipt.get("uid") == replacement.uid)
        )
