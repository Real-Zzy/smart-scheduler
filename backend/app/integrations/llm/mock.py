"""Deterministic documented phrase subset; no external transport or credentials."""

import re

from app.agent.approval import forbidden
from app.schemas.agent import (
    AgentIntent,
    BookingReference,
    ExtractedParameters,
    IntentExtractionResult,
    TaskProposal,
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
        original = raw
        raw = re.sub(r"\band another meeting\b", "and book a meeting", raw, flags=re.I)
        pair = re.match(
            (
                r"book meetings with (.+?) and (.+?)( "
                r"(?:tomorrow|today|next \w+|on \d{4}-\d{2}-\d{2}).*)$"
            ),
            raw,
            re.I,
        )
        if pair:
            raw = (
                f"Book a meeting with {pair[1]}{pair[3]} and book a meeting with {pair[2]}{pair[3]}"
            )
        parts = re.split(
            (
                r"(?:,?\s+and(?: then)?\s+|,?\s+then\s+)"
                r"(?=(?:book|list|show|cancel|move|reschedule|summarize|give)\b)"
            ),
            raw,
            flags=re.I,
        )
        if re.search(r"\b(today and tomorrow)\b", lower) and re.search(
            r"\b(show|list|schedule)\b", lower
        ):
            parts = [
                re.sub(r"today and tomorrow", d, raw, flags=re.I) for d in ("today", "tomorrow")
            ]
        if len(parts) > 1:
            if len(parts) > 10:
                return IntentExtractionResult(
                    intent=AgentIntent.UNSUPPORTED, multiple_operations=True
                )
            tasks = []
            for i, part in enumerate(parts):
                parsed = await self.interpret(part, None)
                freed = bool(re.search(r"freed[- ]up time|freed time", part, re.I))
                depends = (
                    [i - 1]
                    if i and (freed or re.search(r"updated|after (?:that|it)", part, re.I))
                    else []
                )
                tasks.append(
                    TaskProposal(
                        intent=parsed.intent,
                        description=part[:300],
                        parameters=parsed.parameters,
                        depends_on=depends,
                        use_freed_time=freed,
                    )
                )
            if (
                re.search(r"another meeting|book meetings", original, re.I)
                and tasks[-1].parameters.temporal
            ):
                for task in tasks[:-1]:
                    if task.parameters.temporal is None:
                        task.parameters.temporal = tasks[-1].parameters.temporal.model_copy(
                            deep=True
                        )
            return IntentExtractionResult(
                intent=tasks[0].intent, multiple_operations=True, tasks=tasks
            )
        p = ExtractedParameters()
        intent = AgentIntent.INFORMATION
        if forbidden(text):
            return IntentExtractionResult(intent=AgentIntent.UNSUPPORTED)
        if re.search(
            (
                r"summari[sz]e|daily briefing|daily summary|how busy|"
                r"how much meeting|overlapping meetings"
            ),
            lower,
        ):
            intent = AgentIntent.SUMMARY
        elif lower in {"help", "/help"}:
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
        guest_clause = re.search(r"\b(?:additional guests?|guests?)[: ]+(.+)", raw, re.I)
        if guest_clause:
            guest_text = re.split(
                r"\s+(?:in|on|tomorrow|today|at)\b", guest_clause[1], maxsplit=1, flags=re.I
            )[0]
            addresses = [
                x.strip().rstrip(".") for x in re.split(r"[,;]|\band\b", guest_text) if x.strip()
            ]
            valid = all(re.fullmatch(r"[^\s<>@]+@[^\s<>@]+\.[^\s<>@]+", x) for x in addresses)
            p.guests = addresses if valid else []
            p.guests_unresolved = not bool(addresses and valid)
        email = re.search(
            r"[^\s<>]+@[^\s<>]+\.[a-zA-Z]+", raw[: guest_clause.start()] if guest_clause else raw
        )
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
        preferred = re.search(r"prefer(?:ably)?(?: the)? (morning|afternoon)", lower)
        if preferred:
            p.preferred_window = preferred[1]
            lower = lower[: preferred.start()] + lower[preferred.end() :]
        p.chronological = "chronological" in lower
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
