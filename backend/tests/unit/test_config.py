"""Settings validation without reading the owner's environment file."""

import pytest
from pydantic import ValidationError

from app.core.config import ConfigurationError, Settings, load_settings
from app.domain.enums import Mode


def settings(**values):
    return Settings(_env_file=None, postgres_password="unit-test-only", **values)


def test_mock_requires_no_provider_keys(monkeypatch):
    monkeypatch.delenv("CAL_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert settings().app_mode == Mode.MOCK


def test_live_requires_both_credentials(monkeypatch):
    monkeypatch.delenv("CAL_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(ValidationError, match="Live Mode requires"):
        settings(app_mode="live")
    assert (
        settings(app_mode="live", cal_api_key="unit-cal", openai_api_key="unit-ai").app_mode
        == Mode.LIVE
    )


@pytest.mark.parametrize(
    "values",
    [
        {"postgres_port": 0},
        {"db_pool_size": 0},
        {"redis_url": "http://invalid"},
        {"default_timezone": "Invalid/Zone"},
        {"http_timeout_seconds": float("nan")},
        {"action_expiration_seconds": -1},
        {"log_level": "invalid"},
        {"postgres_password": ""},
    ],
)
def test_invalid_critical_settings(values):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **({"postgres_password": "unit-test-only"} | values))


def test_environment_precedence(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("APP_MODE=live\nPOSTGRES_PASSWORD=file-only\n")
    monkeypatch.setenv("APP_MODE", "mock")
    selected = Settings(_env_file=env)
    assert selected.app_mode == Mode.MOCK
    assert Settings(_env_file=env, app_mode="mock").app_mode == Mode.MOCK


def test_secret_redaction_and_reserved_url_characters():
    secret = "reserved@:/?#%test"
    selected = settings(
        cal_api_key=secret,
        openai_api_key=secret,
        redis_url="redis://user:" + "unit-token" + "@localhost:6379/0",
    )
    db = Settings(_env_file=None, postgres_password=secret)
    assert db.database_url.password == secret
    assert secret not in repr(db)
    assert secret not in str(db.database_url)
    assert secret not in repr(selected)
    assert secret not in str(selected.model_dump())
    assert "unit-token" not in repr(selected)


def test_sanitized_load_failure(monkeypatch):
    monkeypatch.setenv("CALPILOT_ENV_FILE", "/dev/null")
    monkeypatch.setenv("POSTGRES_PASSWORD", "unit-test-only")
    monkeypatch.setenv("POSTGRES_PORT", "private-value")
    with pytest.raises(ConfigurationError) as caught:
        load_settings()
    assert "postgres_port" in str(caught.value)
    assert "private-value" not in str(caught.value)
