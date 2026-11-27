"""User-grounded corrections preserve constraints without inventing consent."""

from datetime import UTC, datetime
from pathlib import Path

from app.agent.time import resolve
from app.agent.understanding import clarification, ground, ground_parameters, merge_parameters
from app.evaluation.contracts import load
from app.evaluation.semantic import equivalent
from app.schemas.agent import (
    AgentIntent,
    AgentResponse,
    ConversationContext,
    ExtractedParameters,
    IntentExtractionResult,
    TemporalExpression,
)


def test_primary_email_reply_keeps_known_name_time_and_never_adds_guests():
    old = ExtractedParameters(
        attendee_name="Synthetic",
        duration=30,
        temporal=TemporalExpression(day="tomorrow", time="afternoon"),
    )
    ctx = ConversationContext(
        intent=AgentIntent.BOOK,
        parameters=old,
        response=AgentResponse(text="Email?", questions=["attendee_email"]),
    )
    update = clarification(ctx, "synthetic@example.com")
    assert update and update.parameters.attendee_email == "synthetic@example.com"
    result = merge_parameters(old, update.parameters)
    assert result.attendee_name == "Synthetic" and result.temporal.time == "afternoon"
    assert result.duration == 30 and not result.guests
    assert clarification(ctx, "List tomorrow and use synthetic@example.com") is None


def test_omitted_fields_preserve_known_values_and_explicit_guest_edits_are_distinct():
    old = ExtractedParameters(
        attendee_name="Synthetic",
        attendee_email="owner@example.com",
        guests=["first@example.com"],
        chronological=True,
    )
    assert merge_parameters(old, ExtractedParameters()).model_dump() == old.model_dump()
    for text, expected in [
        ("Add guest second@example.com", ["first@example.com", "second@example.com"]),
        ("Remove guest first@example.com", []),
        ("Remove all guests", []),
    ]:
        patch = ground(IntentExtractionResult(intent=AgentIntent.MODIFY), text).parameters
        assert merge_parameters(old, patch).guests == expected
    patch = ground(
        IntentExtractionResult(intent=AgentIntent.MODIFY), "Remove primary email"
    ).parameters
    assert merge_parameters(old, patch).attendee_email is None


def test_unrequested_model_guests_and_false_missing_flags_are_not_applied():
    raw = IntentExtractionResult(
        intent=AgentIntent.BOOK,
        parameters=ExtractedParameters(
            attendee_name="Synthetic",
            guests=["Synthetic", "owner@example.com"],
            guests_unresolved=True,
        ),
    )
    guarded = ground(raw, "Book a meeting with Synthetic, owner@example.com tomorrow")
    assert not guarded.parameters.guests and guarded.parameters.guests_unresolved is None
    assert raw.parameters.guests == ["Synthetic", "owner@example.com"]


def test_reference_relative_date_and_hard_window_are_grounded_in_actual_input():
    raw = IntentExtractionResult(
        intent=AgentIntent.RESCHEDULE,
        parameters=ExtractedParameters(
            attendee_name="Synthetic",
            temporal=TemporalExpression(day="2026-11-28"),
            preferred_window="morning",
        ),
    )
    p = ground(raw, "Move my meeting with Synthetic tomorrow morning").parameters
    assert p.reference.attendee == "Synthetic" and p.temporal.day == "tomorrow"
    assert p.temporal.time == "morning" and p.preferred_window is None
    window = resolve(p.temporal, "UTC", lambda: datetime(2030, 1, 7, 8, tzinfo=UTC))
    assert window.start == datetime(2030, 1, 8, 9, tzinfo=UTC)
    soft = ground(raw, "Move my meeting with Synthetic tomorrow preferably morning").parameters
    assert soft.temporal.time is None and soft.preferred_window == "morning"


def test_semantics_do_not_rescore_wrong_entities_dates_guests_or_softened_windows():
    cases = {c.id: c for c in load(Path("evals/datasets/scheduling-v1.jsonl"))}
    c = cases["time-next-weekday"]
    a = c.turns[0].interpretation.model_copy(deep=True)
    a.parameters.temporal.day = "next Friday"
    assert equivalent(c, a)
    a.parameters.temporal.day = "2026-11-28"
    assert not equivalent(c, a)
    c = cases["time-am-pm"]
    a = c.turns[0].interpretation.model_copy(deep=True)
    a.parameters.temporal.time = "14:00"
    assert equivalent(c, a)
    c = cases["time-hard-morning"]
    a = c.turns[0].interpretation.model_copy(deep=True)
    a.parameters.temporal.time = None
    a.parameters.preferred_window = "morning"
    assert not equivalent(c, a)
    c = cases["core-book"]
    a = c.turns[0].interpretation.model_copy(deep=True)
    a.parameters.guests = ["invented@example.com"]
    assert not equivalent(c, a)


def test_numeric_duration_timezone_and_exact_clock_do_not_weaken_constraints():
    ctx = ConversationContext(
        intent=AgentIntent.BOOK, response=AgentResponse(text="Duration?", questions=["duration"])
    )
    assert clarification(ctx, "30 minutes").parameters.duration == 30
    ctx.response.questions = ["timezone"]
    assert clarification(ctx, "America/New_York").parameters.temporal.timezone == "America/New_York"
    raw = IntentExtractionResult(
        intent=AgentIntent.BOOK,
        parameters=ExtractedParameters(temporal=TemporalExpression(day="tomorrow", time="15:00")),
    )
    assert ground(raw, "Book tomorrow morning").parameters.temporal.time == "morning"
    exact = ground(
        raw.model_copy(
            update={
                "parameters": ExtractedParameters(
                    temporal=TemporalExpression(day="tomorrow", time="10:00")
                )
            }
        ),
        "Book tomorrow morning at 10 AM",
    )
    assert exact.parameters.temporal.time == "10:00"
    assert ground(raw, "Book tomorrow morning at 3 PM").parameters.temporal.ambiguous


def test_separate_task_emails_are_not_copied_from_another_participant_clause():
    from app.schemas.agent import TaskProposal

    p = IntentExtractionResult(
        intent=AgentIntent.BOOK,
        tasks=[
            TaskProposal(
                intent=AgentIntent.BOOK,
                description="First",
                parameters=ExtractedParameters(
                    attendee_name="Morgan", attendee_email="jamie@example.com"
                ),
            ),
            TaskProposal(
                intent=AgentIntent.BOOK,
                description="Second",
                parameters=ExtractedParameters(
                    attendee_name="Jamie", attendee_email="morgan@example.com"
                ),
            ),
        ],
    )
    result = ground(
        p, "Book with Morgan, morgan@example.com and book with Jamie, jamie@example.com tomorrow"
    )
    assert all(t.parameters.attendee_email is None for t in result.tasks)


def test_generic_reference_phrase_is_not_a_literal_title_filter():
    from app.schemas.agent import BookingReference

    for reference in [
        BookingReference(text="the first one", ordinal=1),
        BookingReference(text="the meeting we just moved", pronoun=True),
        BookingReference(text="my meeting with Morgan", attendee="Morgan"),
    ]:
        result = ground_parameters(
            ExtractedParameters(reference=reference), AgentIntent.RESCHEDULE, "Move it"
        )
        assert result.reference.text is None
    actual = ground_parameters(
        ExtractedParameters(reference=BookingReference(text="Project Review", attendee="Morgan")),
        AgentIntent.RESCHEDULE,
        'Move the "Project Review" with Morgan',
    )
    assert actual.reference.text == "Project Review"


def test_unqualified_user_clock_cannot_gain_model_invented_am_pm():
    proposed = ExtractedParameters(temporal=TemporalExpression(day="tomorrow", time="14:00"))
    assert ground_parameters(proposed, AgentIntent.BOOK, "Book tomorrow at 2").temporal.ambiguous
    for text in ["Book tomorrow at 2 PM", "Book tomorrow at 02:00", "Book tomorrow afternoon at 2"]:
        assert not ground_parameters(proposed, AgentIntent.BOOK, text).temporal.ambiguous
