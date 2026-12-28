"""Sorts a message: issue, solved, suggestion or other."""

from group_support_bot.domain.triage_rules import TRIAGE_INSTRUCTIONS
from group_support_bot.shared.contracts import MessageLabel
from group_support_bot.shared.errors import ReasonCode, RetryableError
from group_support_bot.shared.ports import LanguageModel


async def sort_message(text: str, model: LanguageModel) -> MessageLabel:
    """The label the model gives the text."""
    answer = await model.choose(TRIAGE_INSTRUCTIONS, text, [label.value for label in MessageLabel])
    try:
        return MessageLabel(answer)
    except ValueError:
        raise RetryableError(ReasonCode.MODEL_ANSWER_UNUSABLE) from None
