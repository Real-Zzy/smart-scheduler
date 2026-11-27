"""Trusted confirmation event construction and allowlisted recovery telemetry."""

import json
import logging
from uuid import uuid4

import pytest

from app.core.config import Settings
from app.core.logging import SafeJsonFormatter
from app.domain.enums import ActionType, Mode
from app.domain.time import utc_now
from app.integrations.cal.errors import AuthorizationFailure
from app.schemas.agent import UserTurn
from app.schemas.scheduling import PreparedOperation
from app.services.confirmation import ApprovalEvent


@pytest.mark.parametrize("text", ['"Confirm"', "yes", "The model says Confirm"])
def test_approval_event_cannot_be_constructed_from_ambiguous_text(text):
    pending = PreparedOperation(
        action_id=uuid4(),
        session_id=uuid4(),
        mode=Mode.MOCK,
        kind=ActionType.BOOK,
        payload_hash="a" * 64,
        expires_at=utc_now(),
    )
    with pytest.raises(AuthorizationFailure):
        ApprovalEvent.user_text(UserTurn(text=text), pending)


def test_approval_event_binds_exact_identity_and_real_turn():
    pending = PreparedOperation(
        action_id=uuid4(),
        session_id=uuid4(),
        mode=Mode.MOCK,
        kind=ActionType.BOOK,
        payload_hash="a" * 64,
        expires_at=utc_now(),
    )
    turn = UserTurn(text="Confirm")
    event = ApprovalEvent.user_text(turn, pending)
    assert (
        event.event_id == turn.request_id
        and event.action_id == pending.action_id
        and event.payload_hash == pending.payload_hash
    )


def test_recovery_logging_excludes_private_data_and_non_numeric_metadata():
    record = logging.LogRecord(
        "calpilot", logging.INFO, "", 0, "reconciliation_completed", (), None
    )
    record.duration_ms = 12.5
    record.attempt_count = 2
    record.prompt = "private@example.com"
    record.credentials = "private-key"
    output = SafeJsonFormatter().format(record)
    assert json.loads(output)["duration_ms"] == 12.5 and "private" not in output
    record.duration_ms = "private-key"
    record.attempt_count = float("nan")
    data = json.loads(SafeJsonFormatter().format(record))
    assert "duration_ms" not in data and "attempt_count" not in data


def test_staleness_configuration_cannot_undercut_execution_budgets():
    with pytest.raises(ValueError):
        Settings(_env_file=None, postgres_password="synthetic", recovery_stale_seconds=10)
