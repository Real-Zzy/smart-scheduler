"""Interactive shared CalPilot conversation service, without an HTTP chat surface."""

import argparse
import asyncio
import json
from uuid import UUID

from app.core.config import ConfigurationError, load_settings
from app.core.resources import Resources, managed_resources
from app.schemas.agent import AgentResponse, UserTurn


def display(result: AgentResponse, zone: str) -> None:
    from datetime import datetime

    from app.domain.time import timezone

    zone = result.display_timezone or zone
    print(result.text)
    for candidate in result.bookings:
        booking = candidate.booking
        print(
            f"{candidate.ordinal}. {booking.title} | "
            f"{booking.start.astimezone(timezone(zone)).isoformat()} – "
            f"{booking.end.astimezone(timezone(zone)).isoformat()} [{zone}] | "
            f"{booking.status.value}"
        )
        print(
            "   Attendees: " + ", ".join(a.name + " <" + a.email + ">" for a in booking.attendees)
        )
    for slot in result.slots:
        print(f"{slot.ordinal}. {slot.start} – {slot.end} [{slot.timezone}]")
        if slot.recommendation:
            print("   " + slot.recommendation.explanation)
    if result.preview:
        # Material details only; internal action/session identities are not ordinary UI.
        preview = dict(result.preview)
        request = dict(preview.get("parameters", {}))
        request.pop("uid", None)
        for field in ("start",):
            if field in request:
                request[field] = (
                    datetime.fromisoformat(request[field])
                    .astimezone(timezone(preview["timezone"]))
                    .isoformat()
                )
        original = preview.get("original")
        if original:
            preview["original"] = {
                "guests": original.get("guests", []),
                "title": original["title"],
                "attendees": original.get("attendees", []),
                "start": datetime.fromisoformat(original["start"])
                .astimezone(timezone(preview["timezone"]))
                .isoformat(),
                "end": datetime.fromisoformat(original["end"])
                .astimezone(timezone(preview["timezone"]))
                .isoformat(),
            }
        preview["parameters"] = request
        print(json.dumps(preview, indent=2, ensure_ascii=False))
    for tool in result.tool_results:
        if not tool.complete:
            print("Partial provider result: " + (tool.limitation or "bounded retrieval"))
    if result.event:
        print("Event: " + result.event)
    if result.booking_status:
        print("Provider booking status: " + result.booking_status)
    if result.recovery:
        print(result.recovery)
    if result.plan:
        print("Plan:", result.plan.status)
        for i, t in enumerate(result.plan.ordered_tasks, 1):
            print(f"  {i}. {t.description}: {t.status}")
    if result.daily_summary:
        summary = result.daily_summary
        print(
            f"Daily briefing {summary.day} ({summary.timezone}): "
            f"{summary.meeting_count} known meetings, "
            f"{summary.scheduled_minutes:g} scheduled minutes, "
            f"{summary.occupied_minutes:g} unique occupied minutes"
        )
        print(summary.notice)
    if result.recovery_info:
        print("Recovery status: " + result.recovery_info.status)
        print("Safe next steps: " + ", ".join(result.recovery_info.safe_next_actions))
        if result.recovery_info.new_confirmation_required:
            print("A new explicit confirmation is required.")


async def run(identity: UUID | None) -> None:
    settings = load_settings()
    async with managed_resources(settings) as resources:
        if not isinstance(resources, Resources):
            raise RuntimeError
        service = resources.conversation()
        sid = identity or await service.create(settings.default_timezone)
        async with resources.database.sessions() as db:
            from app.repositories.conversations import ConversationRepository

            owner = await ConversationRepository(db).get(sid, settings.app_mode)
            if owner is None:
                raise ValueError
            zone = owner.timezone
        print(f"CalPilot | {settings.app_mode.value.upper()} Mode | session {sid}")
        print("Type help for examples, resume to continue an active request, or /exit.")
        while True:
            try:
                text = await asyncio.to_thread(input, "You: ")
            except EOFError:
                break
            if text.strip() in {"/exit", "/quit"}:
                break
            if text.strip():
                display(await service.turn(sid, UserTurn(text=text)), zone)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=UUID)
    args = parser.parse_args()
    try:
        asyncio.run(run(args.session))
    except KeyboardInterrupt:
        print("Conversation paused. Use --session to resume.")
    except (ConfigurationError, Exception):
        print(
            "Conversation unavailable. Check local configuration and "
            "infrastructure; private details suppressed."
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
