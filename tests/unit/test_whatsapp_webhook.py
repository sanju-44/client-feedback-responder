import json
from collections.abc import Iterator

import pytest
import structlog
from fastapi.testclient import TestClient

from group_support_bot.app.webhook import create_app, exit_without_secrets
from group_support_bot.app.wiring import get_message_store
from group_support_bot.shared.contracts import ChannelName, FailedDelivery
from group_support_bot.shared.errors import ReasonCode, RetryableError
from group_support_bot.shared.settings import get_settings
from tests.unit.fakes import GROUP, FakeStore
from tests.unit.whatsapp_samples import (
    APP_SECRET,
    PHONE_NUMBER_ID,
    VERIFY_TOKEN,
    notification,
    signature_of,
    text_message,
)

ADDRESS = "/webhooks/whatsapp"
WHATSAPP_GROUP = GROUP.model_copy(
    update={"channel": ChannelName.WHATSAPP, "channel_group_id": PHONE_NUMBER_ID}
)


class UnreachableStore(FakeStore):
    async def find_channel_group(self, channel: ChannelName, channel_group_id: str) -> None:
        raise RetryableError(ReasonCode.DEPENDENCY_UNAVAILABLE)


@pytest.fixture(autouse=True)
def whatsapp_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPPORT_WHATSAPP_ACCESS_TOKEN", "a-made-up-token")
    monkeypatch.setenv("SUPPORT_WHATSAPP_APP_SECRET", APP_SECRET)
    monkeypatch.setenv("SUPPORT_WHATSAPP_VERIFY_TOKEN", VERIFY_TOKEN)


@pytest.fixture(autouse=True)
def default_logging() -> Iterator[None]:
    yield
    structlog.reset_defaults()


def client_with(store: FakeStore) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_message_store] = lambda: store
    return TestClient(app)


def post_signed(store: FakeStore, body: bytes) -> int:
    headers = {"X-Hub-Signature-256": signature_of(body)}
    return client_with(store).post(ADDRESS, content=body, headers=headers).status_code


@pytest.mark.parametrize(
    ("token", "status", "text"), [(VERIFY_TOKEN, 200, "12345"), ("wrong", 403, None)]
)
def test_address_is_confirmed_only_with_the_right_token(
    token: str, status: int, text: str | None
) -> None:
    query = {"hub.mode": "subscribe", "hub.verify_token": token, "hub.challenge": "12345"}

    response = client_with(FakeStore()).get(ADDRESS, params=query)

    assert response.status_code == status
    if text is not None:
        assert response.text == text


def test_signed_message_is_saved() -> None:
    store = FakeStore(WHATSAPP_GROUP)

    assert post_signed(store, notification([text_message("It broke")])) == 200

    (saved,) = store.messages
    assert saved.text == "It broke"


@pytest.mark.parametrize("signature", [None, "", "sha256=0000"])
def test_unsigned_message_is_refused(signature: str | None) -> None:
    store = FakeStore(WHATSAPP_GROUP)
    headers = {} if signature is None else {"X-Hub-Signature-256": signature}

    response = client_with(store).post(
        ADDRESS, content=notification([text_message()]), headers=headers
    )

    assert response.status_code == 403
    assert store.messages == []


def test_too_large_body_is_refused() -> None:
    assert post_signed(FakeStore(), b"x" * (3 * 1024 * 1024 + 1)) == 413


def test_message_that_cannot_be_used_is_confirmed_so_meta_does_not_repeat_it() -> None:
    store = FakeStore(WHATSAPP_GROUP)

    assert post_signed(store, notification([text_message()], phone_number_id="another")) == 200
    assert post_signed(store, notification([text_message("  ")])) == 200

    assert store.messages == []


def test_unreachable_database_makes_meta_send_the_message_again() -> None:
    assert post_signed(UnreachableStore(), notification([text_message()])) == 503


def test_failed_delivery_is_recorded() -> None:
    store = FakeStore(WHATSAPP_GROUP)

    post_signed(store, notification(statuses=[{"id": "wamid.reply", "status": "failed"}]))

    assert store.failed_deliveries == [
        FailedDelivery(channel_group_id=PHONE_NUMBER_ID, channel_message_id="wamid.reply")
    ]


def test_nothing_else_can_be_reached() -> None:
    client = client_with(FakeStore(WHATSAPP_GROUP))

    assert client.get("/healthz").status_code == 200
    for path in ("/v1/groups/grp_test", "/simulator", "/readyz", "/docs", "/openapi.json"):
        assert client.get(path).status_code == 404


def test_webhook_does_not_start_without_every_secret(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("SUPPORT_WHATSAPP_APP_SECRET")

    with pytest.raises(SystemExit):
        exit_without_secrets(get_settings())

    (line,) = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert line["setting_name"] == "SUPPORT_WHATSAPP_APP_SECRET"
