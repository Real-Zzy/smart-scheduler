"""Typed settings with sanitized startup failures and no import-time I/O."""

import os
from enum import StrEnum
from typing import Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, SecretStr, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

from app.domain.enums import Mode


class Environment(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"


class ConfigurationError(Exception):
    """Contains field names only, never settings values."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    web_origins: str = (
        "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173"
    )
    app_mode: Mode = Mode.MOCK
    app_env: Environment = Environment.DEVELOPMENT
    postgres_host: str = "localhost"
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_db: str = "calpilot"
    postgres_user: str = "calpilot"
    postgres_password: SecretStr = Field(default=SecretStr(""), repr=False)
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_max_overflow: int = Field(default=5, ge=0, le=50)
    redis_url: SecretStr = Field(default=SecretStr("redis://localhost:6379/0"), repr=False)
    default_timezone: str = "America/New_York"
    action_expiration_seconds: int = Field(default=600, ge=1, le=86400)
    max_plan_tasks: int = Field(default=5, ge=2, le=10)
    working_start_hour: int = Field(default=9, ge=0, le=22)
    working_end_hour: int = Field(default=17, ge=1, le=23)
    slot_buffer_minutes: int = Field(default=15, ge=1, le=120)
    recovery_stale_seconds: int = Field(default=900, ge=600, le=86400)
    http_timeout_seconds: float = Field(default=15, gt=0, le=120, allow_inf_nan=False)
    readiness_timeout_seconds: float = Field(default=2, gt=0, le=15, allow_inf_nan=False)
    log_level: str = "INFO"
    cal_api_key: SecretStr = Field(default=SecretStr(""), repr=False)
    cal_api_base_url: str = "https://api.cal.com/v2"
    openai_api_key: SecretStr = Field(default=SecretStr(""), repr=False)
    openai_model: str = ""
    calpilot_sanitized_tracing: bool = False
    langsmith_tracing: bool = False
    langsmith_api_key: SecretStr = Field(default=SecretStr(""), repr=False)
    langsmith_project: str = "calpilot-local"

    @field_validator("default_timezone")
    @classmethod
    def timezone_exists(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("Use a valid IANA timezone.") from None
        return value

    @field_validator("log_level")
    @classmethod
    def valid_level(cls, value: str) -> str:
        if value.upper() not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("Unsupported logging level.")
        return value.upper()

    @field_validator("redis_url")
    @classmethod
    def valid_redis(cls, value: SecretStr) -> SecretStr:
        from urllib.parse import urlsplit

        try:
            parsed = urlsplit(value.get_secret_value())
            if parsed.scheme not in {"redis", "rediss"} or not parsed.hostname:
                raise ValueError
            if parsed.port is not None and not 1 <= parsed.port <= 65535:
                raise ValueError
        except ValueError:
            raise ValueError("Use a valid Redis URL.") from None
        return value

    @model_validator(mode="after")
    def required_secrets(self) -> Self:
        if self.working_start_hour >= self.working_end_hour:
            raise ValueError("Working hours must be an increasing local window.")
        if not self.postgres_password.get_secret_value():
            raise ValueError("POSTGRES_PASSWORD is required.")
        if self.app_mode == Mode.LIVE and (
            not self.cal_api_key.get_secret_value() or not self.openai_api_key.get_secret_value()
        ):
            raise ValueError("Live Mode requires Cal.com and OpenAI credentials.")
        return self

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+asyncpg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


def load_settings() -> Settings:
    try:
        return Settings(_env_file=os.getenv("CALPILOT_ENV_FILE", ".env"))  # type: ignore[call-arg]
    except ValidationError as error:
        fields = sorted(
            {
                str(item["loc"][0]) if item["loc"] else "required_configuration"
                for item in error.errors(include_input=False, include_url=False)
            }
        )
        raise ConfigurationError("Invalid configuration: " + ", ".join(fields)) from None
