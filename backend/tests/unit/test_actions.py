"""Domain policy includes every transition and forbids retrying uncertain writes."""

import pytest

from app.domain.actions import payload_hash, validate_transition
from app.domain.enums import ActionState


@pytest.mark.parametrize(
    "source,target",
    [
        (ActionState.PENDING, ActionState.CONFIRMED),
        (ActionState.PENDING, ActionState.REJECTED),
        (ActionState.PENDING, ActionState.EXPIRED),
        (ActionState.PENDING, ActionState.SUPERSEDED),
        (ActionState.CONFIRMED, ActionState.EXECUTING),
        (ActionState.EXECUTING, ActionState.UNKNOWN),
        (ActionState.UNKNOWN, ActionState.RECONCILING),
        (ActionState.RECONCILING, ActionState.UNKNOWN),
        (ActionState.RECONCILING, ActionState.SUCCEEDED),
        (ActionState.RECONCILING, ActionState.FAILED),
    ],
)
def test_authorized_lifecycle_transitions(source, target):
    validate_transition(source, target)


@pytest.mark.parametrize(
    "source",
    [
        ActionState.REJECTED,
        ActionState.EXPIRED,
        ActionState.SUPERSEDED,
        ActionState.SUCCEEDED,
        ActionState.FAILED,
        ActionState.UNKNOWN,
    ],
)
def test_terminal_or_uncertain_actions_cannot_be_retried(source):
    with pytest.raises(ValueError):
        validate_transition(source, ActionState.EXECUTING)


def test_payload_identity_is_deterministic_and_sensitive_to_changes():
    assert payload_hash({"a": 1, "b": 2}) == payload_hash({"b": 2, "a": 1})
    assert payload_hash({"a": 1}) != payload_hash({"a": 2})
    with pytest.raises(ValueError):
        payload_hash({"invalid": float("nan")})
