"""Minimal Action Controller boundary: durable consent/claim, fresh facts, one dispatch."""

import asyncio
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.logging import correlation_id
from app.db.models import Action, OperationAttempt
from app.domain.enums import ActionState, ActionType, Intent
from app.domain.time import Clock, utc_now
from app.integrations.cal.errors import (
    AuthorizationFailure,
    InvalidRequest,
    MalformedResponse,
    NetworkTimeout,
    ProviderUnavailable,
    SchedulingError,
    UncertainMutation,
)
from app.integrations.cal.provider import SchedulingProvider
from app.repositories.actions import ActionRepository
from app.repositories.conversations import ConversationRepository
from app.runtime.fencing import TurnLease, require_turn
from app.schemas.scheduling import (
    AvailabilityQuery,
    Booking,
    BookingStatus,
    CancelBookingRequest,
    CreateBookingRequest,
    CreateEventTypeRequest,
    EventType,
    PreparedOperation,
    RescheduleBookingRequest,
    SchedulingOperationResult,
    TimeRange,
    UpdateEventTypeRequest,
)
from app.services.availability import AvailabilityService
from app.services.bookings import BookingService
from app.services.cancellation import CancellationService
from app.services.rescheduling import RescheduleService

Request = (
    CreateBookingRequest
    | CancelBookingRequest
    | RescheduleBookingRequest
    | UpdateEventTypeRequest
    | CreateEventTypeRequest
)


class MutationExecutionService:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        provider: SchedulingProvider,
        bookings: BookingService,
        availability: AvailabilityService,
        cancellation: CancellationService,
        rescheduling: RescheduleService,
        clock: Clock = utc_now,
        expiration: int = 600,
        session_id: UUID | None = None,
    ) -> None:
        self.sessions, self.provider = sessions, provider
        self.bookings, self.availability = bookings, availability
        self.cancellation, self.rescheduling = cancellation, rescheduling
        self.clock, self.expiration = clock, expiration
        self.session_id = session_id

    async def _validate(self, request: Request) -> tuple[int, Booking | EventType | None, bool]:
        original = None
        explicit_length = False
        if isinstance(request, CreateEventTypeRequest):
            account_id = (await self.bookings.account.get(fresh=True)).id
            events = await self.bookings.events.list(fresh=True)
            if any(e.slug == request.slug and e.owner_id == account_id for e in events):
                raise ValueError(
                    "This slug is already in use. Choose another slug and review a new preview."
                )
            return account_id, None, False
        if isinstance(request, UpdateEventTypeRequest):
            account_id, event = await self.bookings.events.owned(request.event_type_id)
            if event.settings().model_dump() == request.model_dump(exclude={"event_type_id"}):
                raise ValueError("No event type settings have changed.")
            return account_id, event, False
        if isinstance(request, CreateBookingRequest):
            account_id, event = await self.bookings.validate_create(request)
            explicit_length = bool(event.durations)
            await self.availability.require_slot(
                AvailabilityQuery(
                    event_type_id=request.event_type_id,
                    window=TimeRange(
                        start=request.start, end=request.start + timedelta(minutes=request.duration)
                    ),
                    duration=request.duration,
                    timezone=request.attendee.timezone,
                )
            )
        else:
            original = (
                await self.cancellation.validate(request)
                if isinstance(request, CancelBookingRequest)
                else await self.rescheduling.validate(request)
            )
            account_id = (await self.bookings.account.get(fresh=True)).id
            if isinstance(request, RescheduleBookingRequest):
                event = await self.bookings.events.supported(original.event_type_id)
                explicit_length = bool(event.durations)
        return account_id, original, explicit_length

    async def prepare(
        self,
        session_id: UUID,
        request: Request,
        *,
        idempotency_key: str | None = None,
        turn_owner: TurnLease | None = None,
    ) -> PreparedOperation:
        if self.session_id is None or session_id != self.session_id:
            raise AuthorizationFailure()
        # Check durable ownership before querying a session-selected provider.
        async with self.sessions() as db:
            owner = await ConversationRepository(db).get(session_id, self.provider.mode)
            if owner is None or owner.archived_at is not None:
                raise AuthorizationFailure()
            if idempotency_key:
                saved = await db.scalar(
                    select(Action).where(
                        Action.session_id == session_id,
                        Action.mode == self.provider.mode,
                        Action.idempotency_key == idempotency_key,
                    )
                )
                if saved is not None:
                    if type(request).model_validate(saved.payload["request"]).model_dump(
                        mode="json"
                    ) != request.model_dump(mode="json"):
                        raise InvalidRequest()
                    return self._prepared(saved)
        account_id, original, _ = await self._validate(request)
        kind = (
            ActionType.CREATE_EVENT_TYPE
            if isinstance(request, CreateEventTypeRequest)
            else ActionType.EDIT_EVENT_TYPE
            if isinstance(request, UpdateEventTypeRequest)
            else ActionType.BOOK
            if isinstance(request, CreateBookingRequest)
            else ActionType.CANCEL
            if isinstance(request, CancelBookingRequest)
            else ActionType.RESCHEDULE
        )
        payload = {
            "kind": kind.value,
            "request": request.model_dump(mode="json"),
            "account_id": account_id,
            "original": original.model_dump(mode="json") if original else None,
        }
        async with self.sessions() as db, db.begin():
            owner = await ConversationRepository(db).get(session_id, self.provider.mode)
            if owner is None or owner.archived_at:
                raise AuthorizationFailure()
            await db.refresh(owner, with_for_update=True)
            await require_turn(db, turn_owner)
            if idempotency_key:
                saved = await db.scalar(
                    select(Action).where(
                        Action.session_id == session_id,
                        Action.mode == self.provider.mode,
                        Action.idempotency_key == idempotency_key,
                    )
                )
                if saved is not None:
                    if type(request).model_validate(saved.payload["request"]).model_dump(
                        mode="json"
                    ) != request.model_dump(mode="json"):
                        raise InvalidRequest()
                    return self._prepared(saved)
            task = await ConversationRepository(db).create_task(session_id, Intent(kind.value), {})
            action = await ActionRepository(db).prepare(
                task.id,
                session_id,
                self.provider.mode,
                kind,
                payload,
                self.clock() + timedelta(seconds=self.expiration),
                idempotency_key or uuid4().hex,
            )
            return PreparedOperation(
                action_id=action.id,
                session_id=session_id,
                mode=action.mode,
                kind=kind,
                payload_hash=action.payload_hash,
                expires_at=action.expires_at,
            )

    @staticmethod
    def _prepared(action: Action) -> PreparedOperation:
        return PreparedOperation(
            action_id=action.id,
            session_id=action.session_id,
            mode=action.mode,
            kind=action.kind,
            payload_hash=action.payload_hash,
            expires_at=action.expires_at,
        )

    async def execute(self, prepared: PreparedOperation) -> SchedulingOperationResult:
        if (
            prepared.mode != self.provider.mode
            or self.session_id is None
            or prepared.session_id != self.session_id
        ):
            raise AuthorizationFailure()
        # The sole winner commits its EXECUTING claim BEFORE any revalidation or HTTP.
        async with self.sessions() as db, db.begin():
            repo = ActionRepository(db)
            action = await repo.get(prepared.action_id, prepared.session_id, self.provider.mode)
            owner = await ConversationRepository(db).get(prepared.session_id, self.provider.mode)
            if (
                action is None
                or owner is None
                or owner.archived_at is not None
                or action.payload_hash != prepared.payload_hash
                or action.kind != prepared.kind
                or action.expires_at <= self.clock()
                or not await repo.claim(
                    action.id, prepared.session_id, self.provider.mode, action.payload
                )
            ):
                raise AuthorizationFailure()
            action.result = {
                "execution_protocol": 2,
                "execution_started_at": self.clock().isoformat(),
            }
            payload = action.payload
        token = correlation_id.set(correlation_id.get() or uuid4().hex)
        try:
            return await self._execute_claimed(prepared, payload)
        finally:
            correlation_id.reset(token)

    async def _execute_claimed(
        self, prepared: PreparedOperation, payload: dict[str, Any]
    ) -> SchedulingOperationResult:
        dispatched = False
        verification_started = False
        try:
            request: Request
            if prepared.kind == ActionType.CREATE_EVENT_TYPE:
                request = CreateEventTypeRequest.model_validate(payload["request"])
            elif prepared.kind == ActionType.EDIT_EVENT_TYPE:
                request = UpdateEventTypeRequest.model_validate(payload["request"])
            elif prepared.kind == ActionType.BOOK:
                request = CreateBookingRequest.model_validate(payload["request"])
            elif prepared.kind == ActionType.CANCEL:
                request = CancelBookingRequest.model_validate(payload["request"])
            else:
                request = RescheduleBookingRequest.model_validate(payload["request"])
            account_id, current, explicit_length = await self._validate(request)
            if (
                account_id != payload["account_id"]
                or (current.model_dump(mode="json") if current else None) != payload["original"]
            ):
                raise InvalidRequest()
            async with self.sessions() as db, db.begin():
                # Row lock fences dispatch intent against stale recovery. Recovery
                # that wins first makes this worker permanently ineligible to send.
                active = await db.scalar(
                    select(Action)
                    .where(
                        Action.id == prepared.action_id,
                        Action.session_id == prepared.session_id,
                        Action.mode == self.provider.mode,
                    )
                    .with_for_update()
                )
                if active is None or active.state != ActionState.EXECUTING:
                    raise AuthorizationFailure()
                attempt = await ActionRepository(db).record_attempt(
                    prepared.action_id, 1, correlation_id.get() or uuid4().hex
                )
                attempt.details = {"kind": "mutation", "dispatch_intent": True}
            dispatched = True
            result: Booking | EventType
            if isinstance(request, CreateEventTypeRequest):
                result = await self.provider.create_event_type(request)
                self._validate_result(request, result, account_id, current)
                # Save the actual response identity before a separate verification read.
                async with self.sessions() as db, db.begin():
                    receipt = await db.scalar(
                        select(OperationAttempt).where(
                            OperationAttempt.action_id == prepared.action_id,
                            OperationAttempt.attempt_number == 1,
                        )
                    )
                    assert receipt is not None
                    receipt.details = {
                        **receipt.details,
                        "verified_response": {"event_type_id": result.id},
                    }
                verification_started = True
                _, result = await self.bookings.events.owned(result.id)
            elif isinstance(request, UpdateEventTypeRequest):
                result = await self.provider.update_event_type(request)
                self._validate_result(request, result, account_id, current)
                # Verify the saved settings through a fresh read, never a cached receipt.
                verification_started = True
                _, result = await self.bookings.events.owned(request.event_type_id)
            elif isinstance(request, CreateBookingRequest):
                result = await self.provider.create_booking(
                    request, explicit_length=explicit_length
                )
            elif isinstance(request, CancelBookingRequest):
                result = await self.provider.cancel_booking(request)
            else:
                result = await self.provider.reschedule_booking(
                    request, explicit_length=explicit_length
                )
            self._validate_result(request, result, account_id, current)
            # A verified receipt survives failure of final outcome persistence. It
            # supplies actual operation identity, unlike a similar-looking booking.
            async with self.sessions() as db, db.begin():
                receipt_attempt = await db.scalar(
                    select(OperationAttempt).where(
                        OperationAttempt.action_id == prepared.action_id,
                        OperationAttempt.attempt_number == 1,
                    )
                )
                assert receipt_attempt is not None
                receipt_attempt.details = {
                    **receipt_attempt.details,
                    "verified_response": {"event_type_id": result.id}
                    if isinstance(result, EventType)
                    else {
                        k: v
                        for k, v in result.model_dump(mode="json").items()
                        if k
                        in {
                            "uid",
                            "status",
                            "start",
                            "end",
                            "event_type_id",
                            "previous_uid",
                            "replacement_uid",
                        }
                    },
                }
        except UncertainMutation as error:
            return await self._finish(prepared, ActionState.UNKNOWN, None, error, dispatched)
        except (SchedulingError, ValueError, ValidationError) as error:
            failure = error if isinstance(error, SchedulingError) else InvalidRequest()
            uncertain = dispatched and (
                verification_started
                or isinstance(failure, (NetworkTimeout, MalformedResponse, ProviderUnavailable))
            )
            if uncertain:
                failure = UncertainMutation(http_status=failure.http_status)
            return await self._finish(
                prepared,
                ActionState.UNKNOWN if uncertain else ActionState.FAILED,
                None,
                failure,
                dispatched,
            )
        except asyncio.CancelledError:
            # A cancelled worker keeps its committed claim; stale recovery must not redispatch.
            raise
        except Exception:
            return await self._finish(
                prepared,
                ActionState.UNKNOWN if dispatched else ActionState.FAILED,
                None,
                UncertainMutation() if dispatched else InvalidRequest(),
                dispatched,
            )
        return await self._finish(prepared, ActionState.SUCCEEDED, result, None, dispatched)

    def _validate_result(
        self,
        request: Request,
        result: Booking | EventType,
        account_id: int,
        original: Booking | EventType | None,
    ) -> None:
        if isinstance(request, (CreateEventTypeRequest, UpdateEventTypeRequest)):
            try:
                valid_event = (
                    isinstance(result, EventType)
                    and result.mode == self.provider.mode
                    and result.owner_id == account_id
                    and result.editable
                    and result.supported
                    and (
                        result.id == request.event_type_id
                        if isinstance(request, UpdateEventTypeRequest)
                        else result.slug == request.slug
                    )
                    and (
                        result.settings().model_dump()
                        == request.model_dump(exclude={"event_type_id"})
                        if isinstance(request, UpdateEventTypeRequest)
                        else result.creation_settings().model_dump() == request.model_dump()
                    )
                )
            except ValueError:
                raise UncertainMutation() from None
            if not valid_event:
                raise UncertainMutation()
            return
        if not isinstance(result, Booking) or (
            original is not None and not isinstance(original, Booking)
        ):
            raise UncertainMutation()
        valid = result.mode == self.provider.mode and account_id in result.host_ids
        if isinstance(request, CancelBookingRequest):
            valid &= result.uid == request.uid and result.status == BookingStatus.CANCELLED
        else:
            valid &= (
                result.start == request.start
                and result.minutes == request.duration
                and result.status in {BookingStatus.ACCEPTED, BookingStatus.PENDING}
            )
            if isinstance(request, CreateBookingRequest):
                valid &= (
                    result.event_type_id == request.event_type_id
                    and request.attendee in result.attendees
                    and set(result.guests) == set(request.guests)
                )
            else:
                valid &= (
                    original is not None
                    and result.event_type_id == original.event_type_id
                    and result.attendees == original.attendees
                    and set(result.guests) == set(original.guests)
                    and (result.uid == request.uid or result.previous_uid == request.uid)
                )
        if not valid:
            raise UncertainMutation()

    async def _finish(
        self,
        prepared: PreparedOperation,
        state: ActionState,
        booking: Booking | EventType | None,
        error: SchedulingError | None,
        dispatched: bool,
    ) -> SchedulingOperationResult:
        # Only allowlisted audit data; approved request payload is stored separately.
        details: dict[str, Any] = {
            "dispatched": dispatched,
            "state": state.value,
            "error_code": error.code if error else None,
        }
        if isinstance(booking, EventType):
            details["event_type_id"] = booking.id
        if isinstance(booking, Booking):
            details.update(
                {
                    "uid": booking.uid,
                    "status": booking.status.value,
                    "previous_uid": booking.previous_uid,
                    "replacement_uid": booking.replacement_uid,
                }
            )
        async with self.sessions() as db, db.begin():
            repo = ActionRepository(db)
            changed = await repo.transition(
                prepared.action_id,
                prepared.session_id,
                self.provider.mode,
                ActionState.EXECUTING,
                state,
            )
            if not changed:
                raise AuthorizationFailure()
            action = await repo.get(prepared.action_id, prepared.session_id, self.provider.mode)
            assert action is not None
            action.result = details
            action.external_booking_uid = booking.uid if isinstance(booking, Booking) else None
            attempt = await db.scalar(
                select(OperationAttempt).where(
                    OperationAttempt.action_id == action.id, OperationAttempt.attempt_number == 1
                )
            )
            if attempt is None:
                attempt = await repo.record_attempt(
                    action.id, 1, correlation_id.get() or uuid4().hex
                )
            attempt.http_status = error.http_status if error else None
            attempt.error_code = error.code if error else None
            attempt.details = {**attempt.details, **details, "kind": "mutation"}
        return SchedulingOperationResult(
            action_id=prepared.action_id,
            mode=self.provider.mode,
            state=state,
            booking=booking if isinstance(booking, Booking) else None,
            event_type=booking if isinstance(booking, EventType) else None,
            error_code=error.code if error else None,
        )
