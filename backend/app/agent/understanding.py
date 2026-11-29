"""Narrow user-grounded context updates; never consent or provider identity inference."""

import re

from app.agent.tools import merge
from app.schemas.agent import (
    AgentIntent,
    BookingReference,
    ConversationContext,
    ExtractedParameters,
    IntentExtractionResult,
    TemporalExpression,
)
from app.schemas.scheduling import BookingAttendee

DAYS = (
    r"today|tomorrow|yesterday|(?:this |next )?"
    r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)|this week|next week"
)
EMAIL = r"[^\s<>@,;]+@[^\s<>@,;]+\.[A-Za-z]+"


def latest_booking_read(text: str) -> bool:
    """A narrowly explicit read of verified recent context, never a write shortcut."""
    return bool(
        re.search(r"\b(?:check|verify|show|list|find|exists?)\b", text, re.I)
        and re.search(r"\bjust (?:booked|moved|rescheduled)\b", text, re.I)
        and not re.search(r"\b(?:cancel|move|reschedule|book|delete|create)\b", text, re.I)
    )


def clarification(ctx: ConversationContext, text: str) -> IntentExtractionResult | None:
    if ctx.pending or ctx.intent is None:
        return None
    raw = text.strip()
    p = ExtractedParameters()
    questions = ctx.response.questions if ctx.response else []
    if re.fullmatch(EMAIL, raw):
        email = BookingAttendee.email_address(raw)
        if "attendee_email" in questions and ctx.intent == AgentIntent.BOOK:
            p.attendee_email = email
        elif "guest email addresses" in questions and ctx.parameters.guests_unresolved:
            p.guests, p.guests_unresolved, p.guest_change = [email], False, "replace"
        else:
            return None
    elif "duration" in questions and re.fullmatch(r"\d{1,4}(?:\s*(?:minutes?|min))?", raw, re.I):
        p.duration = int(re.match(r"\d+", raw)[0])  # type: ignore[index]
    elif ctx.candidate_kind and re.fullmatch(
        r"(?:the )?(?:[1-9]\d?|first|second|third)(?: one)?", raw, re.I
    ):
        number = re.search(r"\d+", raw)
        p.selection = (
            int(number[0])
            if number
            else next(
                n
                for word, n in {"first": 1, "second": 2, "third": 3}.items()
                if word in raw.lower()
            )
        )
    elif "timezone" in questions:
        from app.domain.time import timezone

        try:
            timezone(raw)
        except ValueError:
            return None
        p.temporal = TemporalExpression(timezone=raw)
    else:
        return None
    return IntentExtractionResult(
        intent=AgentIntent.INFORMATION,
        parameters=ExtractedParameters.model_validate(p.model_dump()),
    )


def ground_parameters(
    p: ExtractedParameters, intent: AgentIntent, text: str
) -> ExtractedParameters:
    p = p.model_copy(deep=True)
    lower = text.lower()
    for field in ("attendee_name", "attendee_email"):
        value = getattr(p, field)
        if value and not re.search(re.escape(value), text, re.I):
            setattr(p, field, None)
    # Only an explicit guest clause can introduce/change additional participants.
    guest = re.search(r"\b(?:additional guests?|guests?)\b[: ]*(.*)", text, re.I)
    p.guest_change, p.clear_fields = "unchanged", []
    if re.search(r"\b(?:no guests|(?:remove|clear|drop) all guests)\b", lower):
        p.guests, p.guests_unresolved, p.guest_change = [], False, "replace"
    elif guest:
        clause = re.split(
            r"\s+(?:in|on|tomorrow|today|at)\b|\s+(?:and|then)\s+(?:book|list|cancel|move)\b",
            guest[1],
            maxsplit=1,
            flags=re.I,
        )[0]
        addresses = [x.strip().rstrip(".") for x in re.split(r"[,;]|\band\b", clause) if x.strip()]
        try:
            emails = [BookingAttendee.email_address(x) for x in addresses]
        except ValueError:
            emails = []
        p.guests = emails
        p.guests_unresolved = not bool(emails)
        p.guest_change = (
            "remove"
            if re.search(r"\b(?:remove|drop)\b", lower[: guest.start()])
            else "add"
            if re.search(r"\badd\b", lower[: guest.start()])
            else "replace"
        )
    else:
        p.guests, p.guests_unresolved = [], None
    for field, phrase in [
        ("attendee_email", r"(?:attendee |primary )?email"),
        ("attendee_name", r"(?:attendee |primary )?name"),
        ("preferred_window", r"(?:time )?preference"),
        ("duration", r"(?:meeting )?duration"),
        ("temporal", r"(?:date and time|scheduling window)"),
    ]:
        if re.search(r"\b(?:clear|remove|forget) (?:the )?" + phrase + r"\b", lower):
            p.clear_fields.append(field)  # type: ignore[arg-type]
    days = {m[0].lower() for m in re.finditer(r"\b(?:" + DAYS + r")\b", text, re.I)}
    explicit_dates = re.findall(r"\b\d{4}-\d{2}-\d{2}\b", text)
    if (
        p.temporal is None
        and len(days) == 1
        and intent
        in {AgentIntent.BOOK, AgentIntent.RESCHEDULE, AgentIntent.LIST, AgentIntent.SUMMARY}
    ):
        p.temporal = TemporalExpression(day=next(iter(days)))
    if p.temporal and p.temporal.offset_minutes is None and len(days) == 1 and not explicit_dates:
        p.temporal.day = next(iter(days))
    if (
        p.temporal
        and len(days) > 1
        and not explicit_dates
        and p.temporal.day
        and p.temporal.day.lower() not in days
    ):
        raise ValueError("Clarify which requested day belongs to each task.")
    windows = set(re.findall(r"\b(morning|afternoon)\b", lower))
    if intent in {AgentIntent.BOOK, AgentIntent.RESCHEDULE} and len(windows) == 1:
        window = next(iter(windows))
        flexible = bool(re.search(r"\bprefer|if possible|any time works|flexible", lower))
        if not flexible and (p.temporal is None or p.temporal.offset_minutes is None):
            p.temporal = p.temporal or TemporalExpression(
                day=next(iter(days)) if len(days) == 1 else None
            )
            explicit_clock = bool(re.search(r"\b(?:at|to|after)\s+\d", lower))
            if not explicit_clock:
                p.temporal.time = window
            elif p.temporal.time and re.fullmatch(r"\d{2}:\d{2}", p.temporal.time):
                hour = int(p.temporal.time[:2])
                if not (9 <= hour < 12 if window == "morning" else 12 <= hour < 17):
                    p.temporal.ambiguous = True
            else:
                p.temporal.ambiguous = True
            p.preferred_window = None
    clock = re.search(r"\b(?:at|to) (\d{1,2})(?::([0-5]\d))?(?![\d:])\b", lower)
    if (
        clock
        and 1 <= int(clock[1]) <= 12
        and not (clock[2] is not None and clock[1].startswith("0"))
        and not re.match(r"\s*(?:am|pm)\b", lower[clock.end() :])
        and not re.search(r"\b(?:morning|afternoon|evening|noon|midnight)\b", lower)
        and intent in {AgentIntent.BOOK, AgentIntent.RESCHEDULE, AgentIntent.MODIFY}
        and (p.temporal is None or p.temporal.offset_minutes is None)
    ):
        # An explicit unqualified clock cannot acquire an AM/PM from the model.
        p.temporal = p.temporal or TemporalExpression()
        p.temporal.ambiguous = True
    after = re.search(r"\bafter (\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", lower)
    if (
        after
        and intent in {AgentIntent.BOOK, AgentIntent.RESCHEDULE}
        and not re.search(r"\bprefer|if possible|flexible", lower)
    ):
        if not 1 <= int(after[1]) <= 12 or int(after[2] or 0) > 59:
            p.temporal = p.temporal or TemporalExpression()
            p.temporal.ambiguous = True
            return p
        hour = int(after[1]) % 12 + (12 if after[3] == "pm" else 0)
        p.temporal = p.temporal or TemporalExpression()
        p.temporal.time = f"after {hour:02}:{int(after[2] or 0):02}"
        p.preferred_window = None
    if intent in {AgentIntent.CANCEL, AgentIntent.RESCHEDULE}:
        reference = p.reference or BookingReference()
        if (
            p.attendee_name
            and re.search(
                r"\b(?:meeting|appointment|interview) with " + re.escape(p.attendee_name) + r"\b",
                text,
                re.I,
            )
            and not reference.attendee
        ):
            reference.attendee = p.attendee_name
        if re.search(
            r"\b(?:cancel|move|reschedule) "
            r"(?:it|that meeting|the meeting (?:we|I) just (?:booked|moved))\b",
            text,
            re.I,
        ):
            reference.pronoun = True
        # text is a literal title filter, never a duplicate generic target phrase.
        title = reference.text or ""
        generic = bool(
            re.fullmatch(
                r"(?:it|that meeting|(?:the|my) meeting (?:we|I) just (?:booked|moved)|"
                r"(?:the )?(?:first|second|third|[1-9]\d?)(?: one)?|"
                r"(?:my |the )?(?:meeting|appointment|interview) with "
                + re.escape(reference.attendee or "<none>")
                + r")",
                title,
                re.I,
            )
        )
        if generic and (reference.pronoun or reference.ordinal or reference.attendee):
            reference.text = None
        p.reference = reference
    return p


def ground(extraction: IntentExtractionResult, text: str) -> IntentExtractionResult:
    result = extraction.model_copy(deep=True)
    result.parameters = ground_parameters(result.parameters, result.intent, text)
    for task in result.tasks:
        task.parameters = ground_parameters(task.parameters, task.intent, text)
        name = task.parameters.attendee_name
        if name and len(result.tasks) > 1:
            anchor = re.search(r"\bwith " + re.escape(name) + r"\b", text, re.I)
            if anchor:
                tail = text[anchor.start() :]
                boundary = re.search(
                    r"\s+(?:and|then)\s+(?:book|cancel|move|list)\b|\s+with\b",
                    tail[len(anchor[0]) :],
                    re.I,
                )
                scope = tail[: len(anchor[0]) + boundary.start()] if boundary else tail
                task.parameters = ground_parameters(task.parameters, task.intent, scope)
    return result


def merge_parameters(old: ExtractedParameters, patch: ExtractedParameters) -> ExtractedParameters:
    if patch.attendee_email is not None:
        BookingAttendee.email_address(patch.attendee_email)
    previous, values = old.model_dump(), patch.model_dump(exclude_defaults=True)
    for field in patch.clear_fields:
        previous[field] = None
    if patch.guest_change != "unchanged":
        if patch.guest_change == "add":
            guests = list(dict.fromkeys(old.guests + patch.guests))
        elif patch.guest_change == "remove":
            guests = [
                e for e in old.guests if e.casefold() not in {x.casefold() for x in patch.guests}
            ]
        else:
            guests = patch.guests
        previous["guests"] = guests
        values.pop("guests", None)
    values.pop("guest_change", None)
    values.pop("clear_fields", None)
    return ExtractedParameters.model_validate(merge(previous, values)).model_copy(
        update={"guest_change": "unchanged", "clear_fields": []}
    )
