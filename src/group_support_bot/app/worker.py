"""The background worker: `python -m group_support_bot.app.worker`. Sorts saved messages one at a
time and sends the replies. Both wait in Postgres, so a restart loses nothing. Run exactly one.
"""

import asyncio

import structlog

from group_support_bot.app.main import load_settings_or_exit
from group_support_bot.app.wiring import (
    close_connections,
    get_chat_channel,
    get_language_model,
    get_message_store,
)
from group_support_bot.pipeline.message_flow import FlowResult, process_next_message
from group_support_bot.pipeline.reply_delivery import deliver_next_reply
from group_support_bot.shared.errors import StageError
from group_support_bot.shared.log_events import LogEvent, scrub_error, scrub_stack
from group_support_bot.shared.logging import configure_logging
from group_support_bot.shared.ports import ChatChannel, LanguageModel, MessageStore
from group_support_bot.shared.settings import Settings


async def work_once(
    store: MessageStore, model: LanguageModel, channel: ChatChannel | None, settings: Settings
) -> float:
    """Sends one reply, sorts one message, and returns how many seconds to wait before the next.

    Without a channel, replies wait until WhatsApp is set up.
    """
    results = set()
    try:
        if channel is not None:
            results.add(await deliver_next_reply(store, channel, settings.sorting_max_attempts))
        results.add(await process_next_message(store, model, settings.sorting_max_attempts))
    except StageError as error:
        structlog.get_logger().warning(LogEvent.WORKER_PAUSED, reason_code=error.reason)
        return settings.sorting_retry_seconds
    except Exception as error:  # the last resort: one bad message must not stop the worker
        structlog.get_logger().error(
            LogEvent.UNHANDLED_EXCEPTION,
            error_type=scrub_error(error),
            stack_trace=scrub_stack(error),
        )
        return settings.sorting_retry_seconds
    if FlowResult.FAILED in results:
        return settings.sorting_retry_seconds
    return settings.worker_poll_seconds if results == {FlowResult.NOTHING_WAITING} else 0


async def run_worker(settings: Settings) -> None:
    """Works until the process is told to stop."""
    logger = structlog.get_logger()
    logger.info(LogEvent.SERVICE_STARTED, environment=settings.environment)
    try:
        while True:
            pause = await work_once(
                get_message_store(), get_language_model(), get_chat_channel(), settings
            )
            await asyncio.sleep(pause)
    finally:
        logger.info(LogEvent.SERVICE_STOPPING)
        await close_connections()


def main() -> None:
    settings = load_settings_or_exit()
    configure_logging(settings.log_level)
    try:
        asyncio.run(run_worker(settings))
    except KeyboardInterrupt:  # how Docker stops it, see stop_signal in the compose file
        return


if __name__ == "__main__":
    main()
