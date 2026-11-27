"""Supplemental resolver-supported equivalence. Never replaces literal scoring."""

from typing import Any

from app.agent.time import resolve
from app.evaluation.contracts import Case, subset
from app.schemas.agent import AgentIntent, IntentExtractionResult, TemporalExpression
from app.services.planning import validate_proposals


def equivalent(case: Case, actual: IntentExtractionResult) -> bool:
    expected = case.turns[0].interpretation
    if expected is None:
        return False
    candidate = actual.model_dump(mode="json")
    wanted = expected.model_dump(mode="json", exclude_defaults=True)

    def parameters(a: dict[str, Any], e: dict[str, Any]) -> bool:
        # No unrequested participant or extra target-title filter is equivalent.
        allowed_guests = set(e.get("guests", [])) | {e.get("attendee_email")}
        if set(a.get("guests", [])) - allowed_guests:
            return False
        if (a.get("reference") or {}).get("text") and not (e.get("reference") or {}).get("text"):
            return False
        at, et = a.get("temporal"), e.get("temporal")
        if at and et:
            at = dict(at)
            if et.get("timezone") == case.timezone and at.get("timezone") is None:
                at["timezone"] = case.timezone
            if et.get("ambiguous") and at.get("ambiguous"):
                # resolve rejects ambiguity before using the arbitrary clock value.
                at["time"] = et.get("time")
            if et.get("day") and at.get("day"):
                try:
                    left = resolve(
                        TemporalExpression(day=at["day"]),
                        case.timezone,
                        lambda: case.clock,
                        read=True,
                    )
                    right = resolve(
                        TemporalExpression(day=et["day"]),
                        case.timezone,
                        lambda: case.clock,
                        read=True,
                    )
                    if left == right:
                        at["day"] = et["day"]
                except ValueError:
                    pass
            a = {**a, "temporal": at}
        return subset(a, e)

    if expected.tasks:
        if actual.intent not in {expected.intent, AgentIntent.UNSUPPORTED}:
            return False
        try:
            validate_proposals(actual.tasks, 10)
        except ValueError:
            return False
        if len(actual.tasks) != len(expected.tasks):
            return False
        # Integration regression verifies that coordinator uses actual valid tasks,
        # not the outer intent, while approval stays independently mandatory.
        return all(
            a.intent == e.intent
            and a.depends_on == e.depends_on
            and a.use_freed_time == e.use_freed_time
            and parameters(
                a.parameters.model_dump(mode="json"),
                e.parameters.model_dump(mode="json", exclude_defaults=True),
            )
            for a, e in zip(actual.tasks, expected.tasks, strict=True)
        )
    return actual.intent == expected.intent and parameters(
        candidate["parameters"], wanted.get("parameters", {})
    )
