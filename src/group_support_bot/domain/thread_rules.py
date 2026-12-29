"""How the model is shown a message: with what its image shows, and with the messages it answers, so
that "still not working" says what is not working.
"""

from collections.abc import Sequence

from group_support_bot.shared.contracts import StoredMessage

_SHORTENED = "…"
_IMAGE_WITHOUT_DESCRIPTION = "[photo]"


def text_with_image(message: StoredMessage) -> str:
    """The text of a message, followed by what its image shows."""
    if not message.has_image:
        return message.text
    image = _IMAGE_WITHOUT_DESCRIPTION
    if message.image_description is not None:
        image = f"[photo: {message.image_description}]"
    return f"{message.text} {image}".strip()


def text_to_sort(text: str, earlier: Sequence[StoredMessage], max_characters: int) -> str:
    """The conversation up to the text, because "fixed" and "still the same" only make sense there.

    Each earlier message is cut to `max_characters`, so a long thread still fits the model.
    """
    if not earlier:
        return text
    return (
        f"Earlier messages, oldest first:\n{_thread(earlier, max_characters)}\n\n"
        f"The last message:\n{text}"
    )


def text_to_match(text: str, earlier: Sequence[StoredMessage], max_characters: int) -> str:
    """The text below the messages it answers. The wording keeps a new problem from being taken for
    the one above it: see `make evaluate`.
    """
    if not earlier:
        return text
    return (
        "Background, already dealt with. Use it only if the message below does not say what it is "
        f"about:\n{_thread(earlier, max_characters)}\n\nThe message:\n{text}"
    )


def _thread(earlier: Sequence[StoredMessage], max_characters: int) -> str:
    return "\n".join(
        f"{message.sender_name}: {shorten(text_with_image(message), max_characters)}"
        for message in earlier
    )


def shorten(text: str, max_characters: int) -> str:
    """The text, cut to `max_characters` when it is longer."""
    return text if len(text) <= max_characters else f"{text[:max_characters]}{_SHORTENED}"
