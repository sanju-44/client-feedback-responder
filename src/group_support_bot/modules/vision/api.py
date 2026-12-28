"""Tells in words what an image shows. All later steps read text, and these words are part of it."""

from group_support_bot.domain.image_rules import DESCRIPTION_INSTRUCTIONS
from group_support_bot.shared.errors import ReasonCode, RetryableError
from group_support_bot.shared.ports import LanguageModel


async def describe_image(image: bytes, model: LanguageModel) -> str:
    """What the image shows, on one line."""
    description = " ".join((await model.describe(DESCRIPTION_INSTRUCTIONS, image)).split())
    if not description:
        raise RetryableError(ReasonCode.MODEL_ANSWER_UNUSABLE)
    return description
