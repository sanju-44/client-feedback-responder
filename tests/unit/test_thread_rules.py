from group_support_bot.domain.thread_rules import text_in_thread
from tests.unit.fakes import PNG_IMAGE, incoming_message, stored_message

MAX_CHARACTERS = 10


def test_message_that_answers_nothing_is_shown_as_it_is() -> None:
    assert text_in_thread("The export is empty", [], MAX_CHARACTERS) == "The export is empty"


def test_reply_is_shown_below_the_messages_it_answers() -> None:
    earlier = [stored_message("No export"), stored_message("Which one?")]

    text = text_in_thread("The Excel one", earlier, MAX_CHARACTERS)

    assert "Asha: No export\nAsha: Which one?\n" in text
    assert text.endswith("\nThe Excel one")


def test_only_an_earlier_message_over_the_limit_is_shortened() -> None:
    earlier = [stored_message("x" * MAX_CHARACTERS), stored_message("y" * (MAX_CHARACTERS + 1))]

    text = text_in_thread("z" * (MAX_CHARACTERS + 1), earlier, MAX_CHARACTERS)

    assert f"Asha: {'x' * MAX_CHARACTERS}\n" in text
    assert f"Asha: {'y' * MAX_CHARACTERS}…\n" in text
    assert "z" * (MAX_CHARACTERS + 1) in text


def test_earlier_image_without_a_caption_is_mentioned() -> None:
    earlier = [stored_message(message=incoming_message("", image=PNG_IMAGE))]

    assert "Asha: (an image)\n" in text_in_thread("What is this?", earlier, MAX_CHARACTERS)
