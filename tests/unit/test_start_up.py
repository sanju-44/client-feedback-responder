import json
import logging
from collections.abc import Iterator

import pytest
import structlog
from fastapi.testclient import TestClient

from group_support_bot.app.main import create_app, load_settings_or_exit
from group_support_bot.shared.logging import configure_logging


@pytest.fixture(autouse=True)
def default_logging() -> Iterator[None]:
    yield
    structlog.reset_defaults()


def logged_lines(capsys: pytest.CaptureFixture[str]) -> list[dict[str, str]]:
    return [json.loads(line) for line in capsys.readouterr().out.splitlines()]


def test_invalid_setting_logs_start_failed_with_its_name_only_and_exits(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("SUPPORT_DATABASE_POOL_SIZE", "a-secret-value")

    with pytest.raises(SystemExit) as raised:
        load_settings_or_exit()

    assert raised.value.code == 1
    (line,) = logged_lines(capsys)
    assert line["event"] == "service.start_failed"
    assert line["setting_name"] == "SUPPORT_DATABASE_POOL_SIZE"
    assert "a-secret-value" not in json.dumps(line)


def test_service_logs_start_request_and_stop_as_json(capsys: pytest.CaptureFixture[str]) -> None:
    with TestClient(create_app()) as client:
        response = client.get("/healthz")

    lines = logged_lines(capsys)
    assert [line["event"] for line in lines if "logger" not in line] == [
        "service.started",
        "api.request",
        "service.stopping",
    ]
    (request_line,) = [line for line in lines if line["event"] == "api.request"]
    assert request_line["request_id"] == response.headers["X-Request-Id"]


@pytest.mark.parametrize("logger_name", ["httpx", "httpx2", "uvicorn.access"])
def test_full_addresses_are_not_logged(logger_name: str) -> None:
    """Meta sends the verify token in the address of its first call."""
    configure_logging("INFO")

    assert not logging.getLogger(logger_name).isEnabledFor(logging.INFO)
