import pytest
from pydantic import ValidationError

from group_support_bot.shared.settings import Environment, Settings, get_settings


def test_settings_load_from_environment_variables() -> None:
    settings = get_settings()

    assert settings.environment is Environment.LOCAL
    assert settings.database_pool_size == 5


def test_missing_required_setting_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SUPPORT_DATABASE_URL")

    with pytest.raises(ValidationError, match="database_url"):
        Settings()


def test_unknown_setting_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPPORT_DATABSE_URL", "a mistyped name")

    with pytest.raises(ValidationError, match="databse_url"):
        Settings()
