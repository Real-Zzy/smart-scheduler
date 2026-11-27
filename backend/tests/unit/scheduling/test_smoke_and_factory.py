"""Diagnostic opt-in gates and centralized mock selection without external traffic."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.core.config import Settings
from app.domain.enums import ActionType, Mode
from app.integrations.cal.errors import AuthorizationFailure
from app.integrations.cal.mock import MockCalProvider
from app.schemas.scheduling import PreparedOperation
from app.services.authorization import approve_interactively
from app.services.scheduling import SchedulingFactory
from scripts.smoke_cal_lifecycle import main


@pytest.mark.parametrize("extra", [[], ["--mutate"]])
def test_live_smoke_requires_opt_in_and_terminal(monkeypatch, extra):
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    with pytest.raises(SystemExit) as stopped:
        main(
            [
                "--event-type-id",
                "1",
                "--attendee-name",
                "Synthetic",
                "--attendee-email",
                "owner@example.com",
                *extra,
            ]
        )
    assert stopped.value.code == 2


async def test_no_boolean_or_piped_approval_is_accepted(monkeypatch):
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    action = PreparedOperation(
        action_id=uuid4(),
        session_id=uuid4(),
        mode=Mode.LIVE,
        kind=ActionType.BOOK,
        payload_hash="test",
        expires_at=datetime(2030, 1, 1, tzinfo=UTC),
    )
    sessions = AsyncMock()
    with pytest.raises(AuthorizationFailure):
        await approve_interactively(action, sessions)
    sessions.assert_not_called()


async def test_mock_factory_initializes_no_http_client_and_closes_cleanly():
    selected = Settings(_env_file=None, postgres_password="unit-test-only", app_mode="mock")
    factory = SchedulingFactory(selected, MagicMock(), MagicMock())
    assert factory.client is None
    assert isinstance(factory.for_session(uuid4()).provider, MockCalProvider)
    await factory.close()


def test_cal_only_diagnostic_does_not_require_unused_openai_credential():
    from scripts.smoke_cal_lifecycle import DiagnosticSettings

    selected = DiagnosticSettings(
        _env_file=None,
        app_mode=Mode.LIVE,
        postgres_password="synthetic-db",
        cal_api_key="synthetic-cal",
        openai_api_key="",
    )
    assert selected.app_mode == Mode.LIVE
