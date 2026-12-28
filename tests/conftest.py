"""Shared test setup: every test gets a known, local set of settings."""

import os
from collections.abc import Iterator

import pytest

from group_support_bot.app import wiring
from group_support_bot.shared.settings import ENV_PREFIX, Settings, get_settings

LOCAL_SETTINGS = {
    "SUPPORT_ENVIRONMENT": "local",
    "SUPPORT_DATABASE_URL": (
        "postgresql+asyncpg://group_support_bot:group-support-bot-local@localhost:5432/group_support_bot"
    ),
    "SUPPORT_MODEL_URL": "http://localhost:11434",
    "SUPPORT_TOOL_SERVER_URL": "http://localhost:8100",
}
# Everything app/wiring.py builds once. Add each new factory here, or tests share its object.
CACHED_FACTORIES = (
    get_settings,
    wiring.get_engine,
    wiring.get_health_client,
    wiring.get_model_client,
    wiring.get_language_model,
    wiring.get_message_store,
    wiring.get_known_issue_repository,
    wiring.get_known_issue_source,
    wiring.get_whatsapp_client,
    wiring.get_chat_channel,
    wiring.get_channel_webhook,
)


@pytest.fixture(autouse=True)
def local_settings(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Only the variables above reach a test: not the developer's `.env` or shell."""
    for name in [name for name in os.environ if name.upper().startswith(ENV_PREFIX)]:
        monkeypatch.delenv(name)
    for name, value in LOCAL_SETTINGS.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    clear_cached_wiring()
    yield
    clear_cached_wiring()


def clear_cached_wiring() -> None:
    for cached_factory in CACHED_FACTORIES:
        cached_factory.cache_clear()
