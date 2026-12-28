from collections.abc import Callable, Sequence

import pytest

from group_support_bot.domain.thread_rules import text_to_match, text_to_sort, text_with_image
from group_support_bot.shared.contracts import StoredMessage
from tests.unit.fakes import PNG_IMAGE, incoming_message, stored_message

MAX_CHARACTERS = 10

both_ways = pytest.mark.parametrize("shown_text", [text_to_sort, text_to_match])
ShownText = Callable[[str, Sequence[StoredMessage], int], str]


@both_ways
def test_message_that_answers_nothing_is_shown_as_it_is(shown_text: ShownText) -> None:
    assert shown_text("The export is empty", [], MAX_CHARACTERS) == "The export is empty"


@both_ways
def test_reply_is_shown_below_the_messages_it_answers(shown_text: ShownText) -> None:
    earlier = [stored_message("No export"), stored_message("Which one?")]

    text = shown_text("The Excel one", earlier, MAX_CHARACTERS)

    assert "Asha: No export\nAsha: Which one?\n" in text
    assert text.endswith("\nThe Excel one")


@both_ways
def test_only_an_earlier_message_over_the_limit_is_shortened(shown_text: ShownText) -> None:
    earlier = [stored_message("x" * MAX_CHARACTERS), stored_message("y" * (MAX_CHARACTERS + 1))]

    text = shown_text("z" * (MAX_CHARACTERS + 1), earlier, MAX_CHARACTERS)

    assert f"Asha: {'x' * MAX_CHARACTERS}\n" in text
    assert f"Asha: {'y' * MAX_CHARACTERS}…\n" in text
    assert "z" * (MAX_CHARACTERS + 1) in text


@pytest.mark.parametrize(
    ("caption", "description", "expected"),
    [
        ("See this", "Error 500", "See this [photo: Error 500]"),
        ("", "Error 500", "[photo: Error 500]"),
        ("See this", None, "See this [photo]"),
    ],
    ids=["caption and image", "only an image", "nobody could tell what it shows"],
)
def test_image_is_shown_as_words_after_its_caption(
    caption: str, description: str | None, expected: str
) -> None:
    message = stored_message(message=incoming_message(caption, image=PNG_IMAGE))
    message = message.model_copy(update={"image_description": description})

    assert text_with_image(message) == expected
    assert f"Asha: {expected}\n" in text_to_sort("Same here", [message], len(expected))


def test_message_without_an_image_is_its_text() -> None:
    assert text_with_image(stored_message("No export")) == "No export"
