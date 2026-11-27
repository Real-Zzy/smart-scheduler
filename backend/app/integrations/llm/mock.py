"""Deterministic documented phrase subset; no external transport or credentials."""

import re

from app.agent.approval import forbidden
from app.schemas.agent import (
    AgentIntent,
    BookingReference,
    ExtractedParameters,
    IntentExtractionResult,
    TemporalExpression,
)
from app.schemas.scheduling import BookingFilter

NUMBERS = {"one": 1, "two": 2, "three": 3, "first": 1, "second": 2, "third": 3}


def clock_time(text: str) -> tuple[str | None, bool]:
    if text.strip() == "noon":
        return "12:00", False
    found = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", text)
    if not found:
        return None, True
    hour, minute, marker = int(found[1]), int(found[2] or 0), found[3]
    ambiguous = marker is None and found[2] is None and hour <= 12
    if marker:
        if not 1 <= hour <= 12:
            return None, True
        hour = hour % 12 + (12 if marker == "pm" else 0)
    if hour > 23 or minute > 59:
        return None, True
    return f"{hour:02}:{minute:02}", ambiguous


class MockLLMProvider:
    async def interpret(self, text: str, active_intent: str | None) -> IntentExtractionResult:
        raw, lower = text.strip(), text.strip().lower()
        p = ExtractedParameters()
        intent = AgentIntent.INFORMATION
        if forbidden(text):
            return IntentExtractionResult(intent=AgentIntent.UNSUPPORTED)
        if lower in {"help", "/help"}:
            intent = AgentIntent.HELP
        elif re.search(r"\b(reschedule|move)\b", lower):
            intent = AgentIntent.RESCHEDULE
        elif re.search(r"\b(cancel|delete)\b", lower):
            intent = AgentIntent.CANCEL
        elif re.search(r"\b(book|schedule a|create a)\b", lower):
            intent = AgentIntent.BOOK
        elif re.search(r"\b(list|show|what meetings|my schedule|do i have)\b", lower):
            intent = AgentIntent.LIST
        elif lower.startswith(("actually", "make it", "use a different", "instead")):
            intent = AgentIntent.MODIFY
        elif lower in {"confirm", "yes, confirm it", "go ahead", "yes, book that time"}:
            intent = AgentIntent.CONFIRM
        elif lower in {"no", "don't book it", "cancel that request"}:
            intent = AgentIntent.REJECT
        elif not active_intent:
            intent = AgentIntent.UNSUPPORTED
        ordinal = re.search(r"\b(first|second|third)\b", lower)
        selected = re.fullmatch(r"(?:option |slot |meeting |choose )?(\d+)", lower)
        if ordinal or selected:
            p.selection = int(selected[1]) if selected else NUMBERS[ordinal[1]] if ordinal else None
            if intent == AgentIntent.INFORMATION:
                intent = AgentIntent.SELECT
        email = re.search(r"[^\s<>]+@[^\s<>]+\.[a-zA-Z]+", raw)
        if email:
            p.attendee_email = email[0].rstrip(".,")
        name = re.search(
            (
                r"(?:name is |named |name: |with )([\w "
                r"-]+?)(?=\s+(?:at|for|tomorrow|today|on|email|in)\b|[,;]|$)"
            ),
            raw,
            re.I,
        )
        if name:
            p.attendee_name = name[1].strip()
        duration = re.search(r"\b(\d+)\s*(?:-?minute|min)\b", lower)
        if duration:
            p.duration = int(duration[1])
        day = re.search(
            (
                r"\b(\d{4}-\d{2}-\d{2}|today|tomorrow|yesterday|(?:this |next "
                r")?(?:monday|tuesday|wednesday|thursday|f"
                r"riday|saturday|sunday)|this week|next week)\b"
            ),
            lower,
        )
        temporal = TemporalExpression(day=day[0] if day else None)
        zone = re.search(r"\b(?:[A-Z][a-z_]+/[A-Za-z_]+|UTC)\b", raw)
        if zone:
            temporal.timezone = zone[0]
        relative = re.search(
            r"\bin (one|two|three|\d+)\s*(hour|minute)s?\b(?:\s*(later|earlier))?", lower
        ) or re.search(r"\b(one|two|three|\d+)\s*(hour|minute)s?\s*(later|earlier)\b", lower)
        if relative:
            number = NUMBERS.get(relative[1]) or int(relative[1])
            temporal.offset_minutes = (
                number
                * (60 if relative[2] == "hour" else 1)
                * (-1 if relative[3] == "earlier" else 1)
            )
            temporal.relative_to_booking = not relative[0].startswith("in ")
        if "morning" in lower:
            temporal.time = "morning"
        elif "afternoon" in lower:
            temporal.time = "afternoon"
        else:
            interval = re.search(r"between (.+?) and (noon|\d{1,2}(?::\d{2})?\s*(?:am|pm)?)", lower)
            exact = re.search(
                r"(?:at|after|make it|to|my)\s+(\d{1,2}(?::\d{2})?\s*(?:am|pm)?)", lower
            )
            if interval:
                start, a = clock_time(interval[1])
                end, b = clock_time(interval[2])
                temporal.time = f"{start}-{end}" if start and end else None
                temporal.ambiguous = a or b
            elif exact:
                temporal.time, temporal.ambiguous = clock_time(exact[1])
                if temporal.time and exact[0].startswith("after"):
                    temporal.time = "after " + temporal.time
        if any(
            [
                temporal.day,
                temporal.time,
                temporal.offset_minutes is not None,
                temporal.timezone,
                temporal.ambiguous,
            ]
        ):
            p.temporal = temporal
        if "cancelled" in lower:
            p.statuses = [BookingFilter.CANCELLED]
        elif "upcoming" in lower:
            p.statuses = [BookingFilter.UPCOMING]
        count = re.search(r"(?:show|give|offer) (\d+) (?:available )?slots", lower)
        if count:
            p.candidate_count = int(count[1])
        event = re.search(r"event type (?:is |named )?(.+)$", raw, re.I)
        if event:
            p.event_preference = event[1].strip()
        if intent in {AgentIntent.CANCEL, AgentIntent.RESCHEDULE}:
            p.reference = BookingReference(
                pronoun=bool(re.search(r"\b(it|that meeting|just booked|just moved)\b", lower)),
                ordinal=p.selection,
                attendee=p.attendee_name,
                day=temporal.day if intent == AgentIntent.CANCEL else None,
                time=temporal.time if intent == AgentIntent.CANCEL else None,
                text="interview" if "interview" in lower else None,
            )
            if intent == AgentIntent.CANCEL:
                p.temporal = None
        operations = re.findall(r"\b(book|list|cancel|reschedule)\b", lower)
        return IntentExtractionResult(
            intent=intent,
            parameters=p,
            multiple_operations=len(set(operations)) > 1 and " and " in lower,
        )

    async def close(self) -> None:
        pass
