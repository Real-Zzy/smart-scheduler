"""Interactive dedicated Cal.com test lifecycle. Never part of ordinary checks or CI."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from collections.abc import Awaitable, Callable
from datetime import timedelta
from typing import Self
from uuid import UUID

from pydantic import model_validator

from app.core.config import Settings
from app.core.resources import Resources, managed_resources
from app.domain.enums import ActionState, Mode
from app.domain.time import utc_now
from app.integrations.cal.errors import SchedulingError
from app.repositories.conversations import ConversationRepository
from app.schemas.scheduling import (
    AvailabilityQuery,
    AvailableSlot,
    BookingAttendee,
    BookingStatus,
    CancelBookingRequest,
    CreateBookingRequest,
    PreparedOperation,
    RescheduleBookingRequest,
    TimeRange,
)
from app.services.authorization import approve_interactively
from app.services.scheduling import SchedulingServices


class DiagnosticSettings(Settings):
    @model_validator(mode="after")
    def required_secrets(self) -> Self:
        # This Cal-only operator diagnostic does not use an AI provider. The normal
        # application retains its existing Live Mode credential requirements.
        if not self.postgres_password.get_secret_value() or not self.cal_api_key.get_secret_value():
            raise ValueError("The diagnostic requires PostgreSQL credentials and a Cal.com key.")
        return self


class LifecycleStopped(Exception):
    pass


async def run_lifecycle(
    services: SchedulingServices,
    session_id: UUID,
    event_id: int,
    attendee: BookingAttendee,
    window: TimeRange,
    duration: int,
    choose: Callable[[tuple[AvailableSlot, ...]], AvailableSlot],
    approve: Callable[[PreparedOperation], Awaitable[bool]],
    write: Callable[[str], None] = print,
) -> None:
    """Trusted-I/O seam for mock-only tests; the real entrypoint fixes terminal approval."""
    active_uid: str | None = None
    dispatched = False
    completed = False
    try:
        await services.account.get(fresh=True)
        await services.event_types.require(event_id, duration)
        query = AvailabilityQuery(
            event_type_id=event_id, window=window, duration=duration, timezone=attendee.timezone
        )
        slot = choose(await services.availability.slots(query))
        creation = await services.mutations.prepare(
            session_id,
            CreateBookingRequest(
                event_type_id=event_id, start=slot.start, duration=duration, attendee=attendee
            ),
        )
        if not await approve(creation):
            raise LifecycleStopped()
        dispatched = True
        created = await services.mutations.execute(creation)
        if created.state != ActionState.SUCCEEDED or created.booking is None:
            write(
                json.dumps(
                    {
                        "phase": "create",
                        "state": created.state.value,
                        "error_code": created.error_code,
                    }
                )
            )
            raise LifecycleStopped()
        active_uid = created.booking.uid
        actual = await services.bookings.get(active_uid)
        write(json.dumps({"phase": "created_and_retrieved", "booking_status": actual.status.value}))
        options = await services.availability.slots(
            query.model_copy(update={"booking_uid_to_reschedule": active_uid})
        )
        slot = choose(tuple(s for s in options if s.start != actual.start))
        rescheduling = await services.mutations.prepare(
            session_id,
            RescheduleBookingRequest(uid=active_uid, start=slot.start, duration=duration),
        )
        if not await approve(rescheduling):
            raise LifecycleStopped()
        moved = await services.mutations.execute(rescheduling)
        if moved.state != ActionState.SUCCEEDED or moved.booking is None:
            write(
                json.dumps(
                    {
                        "phase": "reschedule",
                        "state": moved.state.value,
                        "error_code": moved.error_code,
                    }
                )
            )
            raise LifecycleStopped()
        active_uid = moved.booking.uid  # Follow verified replacement UID, never the old target.
        await services.bookings.get(active_uid)
        cancellation = await services.mutations.prepare(
            session_id, CancelBookingRequest(uid=active_uid)
        )
        if not await approve(cancellation):
            raise LifecycleStopped()
        cancelled = await services.mutations.execute(cancellation)
        if cancelled.state != ActionState.SUCCEEDED:
            write(
                json.dumps(
                    {
                        "phase": "cancel",
                        "state": cancelled.state.value,
                        "error_code": cancelled.error_code,
                    }
                )
            )
            raise LifecycleStopped()
        final = await services.bookings.get(active_uid)
        if final.status != BookingStatus.CANCELLED:
            raise LifecycleStopped()
        completed = True
        write(json.dumps({"status": "VERIFIED", "final_booking_status": final.status.value}))
    finally:
        if not completed and dispatched:
            write(
                "STOP: a test booking may remain active or its result may be uncertain. "
                "Inspect Cal.com and the durable action records. "
                "No automatic retry or cleanup was performed."
            )
            if active_uid:
                write("Last verified test booking UID (private operator output): " + active_uid)


def choose_slot(slots: tuple[AvailableSlot, ...]) -> AvailableSlot:
    if not slots:
        raise LifecycleStopped()
    # Show actual provider options, not fabricated or silently selected times.
    visible = slots[:20]
    for index, slot in enumerate(visible, 1):
        print(f"{index}: {slot.start.isoformat()} — {slot.end.isoformat()}")
    try:
        index = int(input("Select an actual slot number, or enter 0 to stop: "))
    except ValueError:
        raise LifecycleStopped() from None
    if not 1 <= index <= len(visible):
        raise LifecycleStopped()
    return visible[index - 1]


async def run(args: argparse.Namespace) -> None:
    selected = DiagnosticSettings(
        app_mode=Mode.LIVE, _env_file=os.getenv("CALPILOT_ENV_FILE", ".env")
    )  # type: ignore[call-arg]
    async with managed_resources(selected) as resources:
        if not isinstance(resources, Resources):
            raise LifecycleStopped()
        async with resources.database.sessions() as db, db.begin():
            session = await ConversationRepository(db).create(
                Mode.LIVE, args.timezone, "Dedicated approved API lifecycle test"
            )
            session_id = session.id
        services = resources.scheduling.for_session(session_id)

        async def approve(action: PreparedOperation) -> bool:
            return await approve_interactively(action, resources.database.sessions)

        start = utc_now() + timedelta(days=1)
        await run_lifecycle(
            services,
            session_id,
            args.event_type_id,
            BookingAttendee(
                name=args.attendee_name, email=args.attendee_email, timezone=args.timezone
            ),
            TimeRange(start=start, end=start + timedelta(days=7)),
            args.duration,
            choose_slot,
            approve,
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mutate",
        action="store_true",
        help="Explicit opt-in; still requires terminal approval before every write.",
    )
    parser.add_argument("--event-type-id", type=int, required=True)
    parser.add_argument("--attendee-name", required=True)
    parser.add_argument("--attendee-email", required=True)
    parser.add_argument("--timezone", default="UTC")
    parser.add_argument("--duration", type=int, default=30)
    args = parser.parse_args(argv)
    if not args.mutate:
        parser.error("--mutate is required; no mutation was performed.")
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        parser.error("A real interactive terminal is required; piped approval is forbidden.")
    print(
        "Cal.com may send booking, rescheduling and cancellation notifications. "
        "Use only a dedicated event type and an email address controlled by the owner."
    )
    try:
        asyncio.run(run(args))
    except (KeyboardInterrupt, LifecycleStopped, SchedulingError, ValueError):
        print(
            json.dumps(
                {
                    "status": "STOPPED",
                    "message": "Lifecycle incomplete; inspect notices and durable records.",
                }
            )
        )
        return 1
    except Exception:
        print(
            json.dumps(
                {
                    "status": "BLOCKED",
                    "message": "Infrastructure unavailable; private details suppressed.",
                }
            )
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
