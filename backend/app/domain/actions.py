"""Action integrity and transition policy; no external execution or consent inference."""

import hashlib
import json
from typing import Any

from app.domain.enums import ActionState

TRANSITIONS: dict[ActionState, frozenset[ActionState]] = {
    ActionState.PENDING: frozenset(
        {ActionState.CONFIRMED, ActionState.REJECTED, ActionState.EXPIRED, ActionState.SUPERSEDED}
    ),
    ActionState.CONFIRMED: frozenset(
        {ActionState.EXECUTING, ActionState.EXPIRED, ActionState.SUPERSEDED}
    ),
    ActionState.EXECUTING: frozenset(
        {ActionState.SUCCEEDED, ActionState.FAILED, ActionState.UNKNOWN}
    ),
    ActionState.UNKNOWN: frozenset({ActionState.RECONCILING}),
    ActionState.RECONCILING: frozenset(
        {ActionState.SUCCEEDED, ActionState.FAILED, ActionState.UNKNOWN}
    ),
}


def validate_transition(source: ActionState, target: ActionState) -> None:
    if target not in TRANSITIONS.get(source, frozenset()):
        raise ValueError("Invalid action state transition.")


def payload_hash(payload: dict[str, Any]) -> str:
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode()
    return hashlib.sha256(encoded).hexdigest()
