"""Looks in the client's code for the issues that no known issue matches. Runs after the reply went
out, because it takes the model a minute or more and the sender should not wait for it.
"""

import structlog

from group_support_bot.domain.thread_rules import text_to_match, text_with_image
from group_support_bot.modules.code_check import api as code_check
from group_support_bot.modules.intake import api as intake
from group_support_bot.pipeline.message_flow import FlowResult
from group_support_bot.shared.errors import RetryableError
from group_support_bot.shared.log_events import LogEvent
from group_support_bot.shared.ports import CodeSource, LanguageModel, MessageStore
from group_support_bot.shared.settings import Settings


async def check_next_code(
    store: MessageStore, source: CodeSource, model: LanguageModel, settings: Settings
) -> FlowResult:
    """Checks the oldest issue that waits for it, once. When that fails, nobody tries again: a
    person looks at the message anyway.
    """
    message = await store.next_code_check()
    if message is None:
        return FlowResult.NOTHING_WAITING
    earlier = await intake.list_earlier_messages(message, store, settings.thread_max_messages)
    text = text_to_match(text_with_image(message), earlier, settings.thread_message_max_characters)
    limits = code_check.CodeCheckLimits(
        max_files=settings.code_max_files,
        file_max_characters=settings.code_file_max_characters,
        explanation_max_tokens=settings.code_explanation_max_tokens,
    )
    logger = structlog.get_logger()
    finding = None
    try:
        finding = await code_check.check_code(message.tenant_id, text, source, model, limits)
    except RetryableError as error:
        logger.warning(
            LogEvent.CODE_CHECK_FAILED, message_id=message.message_id, reason_code=error.reason
        )
    await store.save_code_finding(message, finding)
    logger.info(
        LogEvent.CODE_CHECKED, message_id=message.message_id, has_finding=finding is not None
    )
    return FlowResult.FINISHED
