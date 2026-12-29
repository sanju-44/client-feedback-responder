import pytest

from group_support_bot.app.worker import work_once
from group_support_bot.modules.intake import api as intake
from group_support_bot.shared.contracts import ChannelName, StoredMessage
from group_support_bot.shared.errors import ReasonCode, RetryableError
from group_support_bot.shared.settings import get_settings
from tests.unit.fakes import FakeCode, FakeModel, FakeSource, FakeStore, incoming_message
from tests.unit.test_reply_delivery import REPLY, FakeChannel

NO_CODE = FakeCode({})


class BrokenStore(FakeStore):
    def __init__(self, error: Exception) -> None:
        super().__init__()
        self._error = error

    async def next_waiting_message(self) -> StoredMessage | None:
        raise self._error


async def test_worker_goes_straight_on_after_a_message_and_rests_when_none_waits() -> None:
    settings = get_settings()
    store = FakeStore()
    await intake.accept_message(
        ChannelName.SIMULATOR,
        "grp_test",
        incoming_message(),
        store,
        max_characters=100,
        max_image_bytes=100,
    )

    assert await work_once(store, FakeModel("other"), FakeSource(), NO_CODE, None, settings) == 0
    assert (
        await work_once(store, FakeModel("other"), FakeSource(), NO_CODE, None, settings)
        == settings.worker_poll_seconds
    )


async def test_worker_waits_longer_after_a_failed_attempt() -> None:
    settings = get_settings()
    store = FakeStore()
    await intake.accept_message(
        ChannelName.SIMULATOR,
        "grp_test",
        incoming_message(),
        store,
        max_characters=100,
        max_image_bytes=100,
    )
    model = FakeModel(RetryableError(ReasonCode.DEPENDENCY_UNAVAILABLE))

    assert (
        await work_once(store, model, FakeSource(), NO_CODE, None, settings)
        == settings.sorting_retry_seconds
    )


@pytest.mark.parametrize(
    "error", [RetryableError(ReasonCode.DEPENDENCY_UNAVAILABLE), ValueError("a private value")]
)
async def test_worker_survives_an_error_and_does_not_log_its_text(
    error: Exception, capsys: pytest.CaptureFixture[str]
) -> None:
    settings = get_settings()

    pause = await work_once(
        BrokenStore(error), FakeModel("other"), FakeSource(), NO_CODE, None, settings
    )

    assert pause == settings.sorting_retry_seconds
    assert "a private value" not in capsys.readouterr().out


async def test_replies_wait_until_there_is_a_channel() -> None:
    settings = get_settings()
    store = FakeStore(waiting_replies=[REPLY])

    await work_once(store, FakeModel("other"), FakeSource(), NO_CODE, None, settings)
    assert store.waiting_replies == [REPLY]
    await work_once(
        store, FakeModel("other"), FakeSource(), NO_CODE, FakeChannel("wamid.1"), settings
    )

    assert store.sent_ids == ["wamid.1"]


async def test_code_is_checked_only_when_no_message_waits() -> None:
    settings = get_settings()
    store = FakeStore()
    for number in ("m1", "m2"):
        await intake.accept_message(
            ChannelName.SIMULATOR,
            "grp_test",
            incoming_message(channel_message_id=number),
            store,
            max_characters=100,
            max_image_bytes=100,
        )
    code = FakeCode({"Fee.java": "free from 10_000"})

    for _ in range(2):
        await work_once(store, FakeModel("issue"), FakeSource(), code, None, settings)
        assert code.opened == []
    pause = await work_once(store, FakeModel("1", "yes"), FakeSource(), code, None, settings)

    assert pause == 0
    assert code.opened == ["Fee.java"]
    assert [message.needs_code_check for message in store.messages] == [False, True]
