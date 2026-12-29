import pytest

from group_support_bot.modules.intake import api as intake
from group_support_bot.shared.contracts import (
    ChannelName,
    ImageType,
    IncomingMessage,
    StoredMessage,
)
from group_support_bot.shared.errors import ReasonCode, RequestRejectedError
from tests.unit.fakes import (
    GROUP,
    JPEG_IMAGE,
    PNG_IMAGE,
    FakeStore,
    incoming_message,
)

MAX_CHARACTERS = 20
MAX_IMAGE_BYTES = 30
SIMULATOR = ChannelName.SIMULATOR


@pytest.mark.parametrize(
    ("sender_id", "expected"), [("asha", True), ("meera", False), ("a-stranger", False)]
)
async def test_only_a_listed_member_is_marked_to_get_a_reply(
    sender_id: str, expected: bool
) -> None:
    message = incoming_message("broken", sender_id=sender_id)

    saved = await intake.accept_message(
        SIMULATOR, "grp_test", message, FakeStore(), MAX_CHARACTERS, MAX_IMAGE_BYTES
    )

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
            SIMULATOR, group_id, incoming_message(text), store, MAX_CHARACTERS, MAX_IMAGE_BYTES
        )

    assert raised.value.reason is reason
    assert store.messages == []


async def test_messages_of_a_real_group_are_not_deleted_through_the_simulator() -> None:
    whatsapp_group = GROUP.model_copy(update={"channel": ChannelName.WHATSAPP})
    store = FakeStore(whatsapp_group)
    message = await store.save_message(whatsapp_group, incoming_message(), gets_reply=True)

    with pytest.raises(RequestRejectedError) as raised:
        await intake.delete_messages(SIMULATOR, "grp_test", store)

    assert raised.value.reason is ReasonCode.UNKNOWN_GROUP
    assert store.messages == [message]


async def test_message_exactly_at_the_limit_is_accepted() -> None:
    text = "x" * MAX_CHARACTERS

    saved = await intake.accept_message(
        SIMULATOR,
        "grp_test",
        incoming_message(f"  {text}\n"),
        FakeStore(),
        MAX_CHARACTERS,
        MAX_IMAGE_BYTES,
    )

    assert saved.text == text


async def test_group_is_not_found_through_another_channel() -> None:
    with pytest.raises(RequestRejectedError) as raised:
        await intake.accept_message(
            ChannelName.WHATSAPP,
            "grp_test",
            incoming_message(),
            FakeStore(),
            MAX_CHARACTERS,
            MAX_IMAGE_BYTES,
        )

    assert raised.value.reason is ReasonCode.UNKNOWN_GROUP


async def test_listed_person_goes_by_the_name_in_the_list() -> None:
    message = incoming_message("broken").model_copy(update={"sender_name": "the boss"})

    saved = await intake.accept_message(
        SIMULATOR, "grp_test", message, FakeStore(), MAX_CHARACTERS, MAX_IMAGE_BYTES
    )

    assert saved.sender_name == "Asha"


async def accept(message: IncomingMessage, store: FakeStore) -> StoredMessage:
    return await intake.accept_message(
        SIMULATOR, "grp_test", message, store, MAX_CHARACTERS, MAX_IMAGE_BYTES
    )


async def test_reply_is_saved_with_the_message_it_answers() -> None:
    store = FakeStore()
    first = await accept(incoming_message("broken"), store)

    for channel_message_id in ("m2", "m3"):  # a message can be answered more than once
        reply = incoming_message(
            "still broken",
            channel_message_id=channel_message_id,
            reply_to_message_id=first.message_id,
        )
        assert (await accept(reply, store)).reply_to_message_id == first.message_id


async def test_reply_to_an_unknown_message_is_refused() -> None:
    store = FakeStore()

    with pytest.raises(RequestRejectedError) as raised:
        await accept(incoming_message("still broken", reply_to_message_id="msg_unknown"), store)

    assert raised.value.reason is ReasonCode.UNKNOWN_QUOTED_MESSAGE
    assert store.messages == []


async def thread_of(length: int, store: FakeStore) -> StoredMessage:
    """Messages "1", "2" and so on, each answering the one before. Returns the last."""
    last = await accept(incoming_message("1", channel_message_id="1"), store)
    for number in range(2, length + 1):
        last = await accept(
            incoming_message(
                str(number), channel_message_id=str(number), reply_to_message_id=last.message_id
            ),
            store,
        )
    return last


@pytest.mark.parametrize(
    ("length", "expected"),
    [(1, []), (2, ["1"]), (4, ["1", "2", "3"]), (5, ["2", "3", "4"])],
    ids=["no reply", "one", "exactly at the limit", "over the limit"],
)
async def test_earlier_messages_are_the_nearest_ones_oldest_first(
    length: int, expected: list[str]
) -> None:
    store = FakeStore()
    last = await thread_of(length, store)

    earlier = await intake.list_earlier_messages(last, store, limit=3)

    assert [message.text for message in earlier] == expected


@pytest.mark.parametrize(
    ("content", "image_type"), [(PNG_IMAGE, ImageType.PNG), (JPEG_IMAGE, ImageType.JPEG)]
)
@pytest.mark.parametrize("caption", ["", "see here"])
async def test_image_is_kept_with_or_without_a_caption(
    content: bytes, image_type: ImageType, caption: str
) -> None:
    store = FakeStore()

    saved = await accept(incoming_message(caption, image=content), store)

    assert (saved.text, saved.has_image) == (caption, True)
    image = await intake.get_image("grp_test", saved.message_id, store)
    assert (image.content, image.image_type) == (content, image_type)


async def test_image_exactly_at_the_limit_is_accepted() -> None:
    image = PNG_IMAGE.ljust(MAX_IMAGE_BYTES, b"x")

    assert (await accept(incoming_message("", image=image), FakeStore())).has_image


@pytest.mark.parametrize(
    ("image", "reason"),
    [
        (PNG_IMAGE.ljust(MAX_IMAGE_BYTES + 1, b"x"), ReasonCode.IMAGE_TOO_LARGE),
        (b"<svg onload='alert(1)'>", ReasonCode.IMAGE_TYPE_UNSUPPORTED),
        (b"", ReasonCode.IMAGE_TYPE_UNSUPPORTED),
    ],
    ids=["just over the limit", "another type", "nothing in it"],
)
async def test_bad_image_is_refused_with_its_reason(image: bytes, reason: ReasonCode) -> None:
    store = FakeStore()

    with pytest.raises(RequestRejectedError) as raised:
        await accept(incoming_message("see here", image=image), store)

    assert raised.value.reason is reason
    assert store.messages == []


async def test_message_without_an_image_has_none_to_show() -> None:
    store = FakeStore()
    saved = await accept(incoming_message("broken"), store)

    with pytest.raises(RequestRejectedError) as raised:
        await intake.get_image("grp_test", saved.message_id, store)

    assert raised.value.reason is ReasonCode.UNKNOWN_IMAGE
