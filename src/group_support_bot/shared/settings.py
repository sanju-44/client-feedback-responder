"""Typed settings, loaded from SUPPORT_* environment variables and checked at start-up.

Environment variables win over `.env`, which exists only on a developer's machine. A SUPPORT_
variable that matches no setting stops the service; variables without the prefix are untouched.
"""

import os
from enum import StrEnum
from functools import lru_cache
from typing import Any

from pydantic import PositiveFloat, PositiveInt, SecretStr, ValidationError
from pydantic.fields import FieldInfo
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

ENV_PREFIX = "SUPPORT_"


class Environment(StrEnum):
    LOCAL = "local"
    STAGING = "staging"
    PRODUCTION = "production"


class LogLevel(StrEnum):
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


class _UnknownEnvironmentVariables(PydanticBaseSettingsSource):
    """Hands over SUPPORT_ environment variables that match no setting, so the model refuses them.

    The stock environment source only looks up known settings and would drop a mistyped name.
    """

    def get_field_value(self, field: FieldInfo, field_name: str) -> tuple[Any, str, bool]:
        return None, field_name, False

    def __call__(self) -> dict[str, Any]:
        prefix = ENV_PREFIX.lower()
        setting_names = (
            name.lower().removeprefix(prefix)
            for name in os.environ
            if name.lower().startswith(prefix)
        )
        return {name: "" for name in setting_names if name not in self.settings_cls.model_fields}


class Settings(BaseSettings):
    """Every setting of the service. Add one together with the first code that reads it."""

    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX,
        env_file=".env",
        dotenv_filtering="match_prefix",
        env_ignore_empty=True,
        extra="forbid",
        frozen=True,
    )

    environment: Environment = Environment.LOCAL
    log_level: LogLevel = LogLevel.INFO

    database_url: str
    database_pool_size: PositiveInt = 5
    # Each database connect, statement and wait for a free connection.
    database_timeout_seconds: PositiveFloat = 5

    # The model server (Ollama) and the MCP server, without a path or a closing slash.
    model_url: str
    model_name: str = "qwen3.5:4b"
    tool_server_url: str
    readiness_timeout_seconds: PositiveFloat = 2
    tool_timeout_seconds: PositiveFloat = 10
    # Long, because the first answer includes loading the model, which took 95 s on a full laptop.
    model_timeout_seconds: PositiveFloat = 300
    model_context_tokens: PositiveInt = 8192

    message_max_characters: PositiveInt = 4096
    message_page_size: PositiveInt = 100
    image_max_bytes: PositiveInt = 5_242_880  # 5 MB, as in WhatsApp
    # The model's words about one image. What it says beyond this is cut off.
    image_description_max_tokens: PositiveInt = 160

    # What the model sees of the messages that a reply answers.
    thread_max_messages: PositiveInt = 5
    thread_message_max_characters: PositiveInt = 500

    # A person who reports the same known issue again within this time gets a person, not the same
    # solution once more.
    repeated_solution_days: PositiveInt = 7

    # The code check: how many files the model may open for one issue, how much of each it sees, and
    # how long its explanation may be. All of it has to fit into `model_context_tokens`.
    code_max_files: PositiveInt = 4
    code_file_max_characters: PositiveInt = 5000
    code_explanation_max_tokens: PositiveInt = 200

    sorting_max_attempts: PositiveInt = 3
    sorting_retry_seconds: PositiveFloat = 10
    worker_poll_seconds: PositiveFloat = 1

    # WhatsApp. Without the three secrets the webhook does not start and no reply is sent.
    whatsapp_access_token: SecretStr | None = None
    whatsapp_app_secret: SecretStr | None = None
    whatsapp_verify_token: SecretStr | None = None
    whatsapp_api_url: str = "https://graph.facebook.com/v27.0"
    whatsapp_timeout_seconds: PositiveFloat = 15

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """Environment first, then `.env`; unknown SUPPORT_ variables are passed on and refused."""
        return (
            init_settings,
            env_settings,
            _UnknownEnvironmentVariables(settings_cls),
            dotenv_settings,
        )


def invalid_setting_names(error: ValidationError) -> list[str]:
    """The SUPPORT_ variables a failed load complains about. Names only: a value may be a secret."""
    return sorted(
        {
            f"{ENV_PREFIX}{name}".upper()
            for field_error in error.errors(include_url=False, include_input=False)
            for name in field_error["loc"][:1]
        }
    )


@lru_cache
def get_settings() -> Settings:
    """The settings for this process, read once."""
    return Settings()
