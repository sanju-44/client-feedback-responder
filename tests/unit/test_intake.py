import pytest

from group_support_bot.modules.intake import api as intake
from group_support_bot.shared.contracts import ChannelName
from group_support_bot.shared.errors import ReasonCode, RequestRejectedError
from tests.unit.fakes import FakeStore, incoming_message

MAX_CHARACTERS = 20
SIMULATOR = ChannelName.SIMULATOR


@pytest.mark.parametrize(
    ("sender_id", "expected"), [("asha", True), ("meera", False), ("a-stranger", False)]
)
async def test_only_a_listed_member_is_marked_to_get_a_reply(
    sender_id: str, expected: bool
) -> None:
    message = incoming_message("broken", sender_id=sender_id)

    saved = await intake.accept_message(SIMULATOR, "grp_test", message, FakeStore(), MAX_CHARACTERS)

    assert saved.gets_reply is expected
    assert saved.tenant_id == "ten_test"


@pytest.mark.parametrize(
    ("group_id", "text", "reason"),
    [
        ("grp_unknown", "broken", ReasonCode.UNKNOWN_GROUP),
        ("grp_test", " \n\x00 ", ReasonCode.EMPTY_MESSAGE),
        ("grp_test", "x" * (MAX_CHARACTERS + 1), ReasonCode.MESSAGE_TOO_LONG),
    ],
)
async def test_bad_message_is_refused_with_its_reason(
    group_id: str, text: str, reason: ReasonCode
) -> None:
    store = FakeStore()

    with pytest.raises(RequestRejectedError) as raised:
        await intake.accept_message(
            SIMULATOR, group_id, incoming_message(text), store, MAX_CHARACTERS
        )

    assert raised.value.reason is reason
    assert store.messages == []


async def test_message_exactly_at_the_limit_is_accepted() -> None:
    text = "x" * MAX_CHARACTERS

    saved = await intake.accept_message(
        SIMULATOR, "grp_test", incoming_message(f"  {text}\n"), FakeStore(), MAX_CHARACTERS
    )

    assert saved.text == text


async def test_group_is_not_found_through_another_channel() -> None:
    with pytest.raises(RequestRejectedError) as raised:
        await intake.accept_message(
            ChannelName.WHATSAPP, "grp_test", incoming_message(), FakeStore(), MAX_CHARACTERS
        )

    assert raised.value.reason is ReasonCode.UNKNOWN_GROUP


async def test_listed_person_goes_by_the_name_in_the_list() -> None:
    message = incoming_message("broken").model_copy(update={"sender_name": "the boss"})

    saved = await intake.accept_message(SIMULATOR, "grp_test", message, FakeStore(), MAX_CHARACTERS)

    assert saved.sender_name == "Asha"
