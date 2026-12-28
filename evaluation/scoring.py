"""Scores the real model on made-up messages. Shared by the scripts beside it."""

import json
import sys
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from group_support_bot.app.wiring import close_connections
from group_support_bot.domain.thread_rules import text_in_thread
from group_support_bot.shared.contracts import MessageStatus, StoredMessage
from group_support_bot.shared.errors import RetryableError
from group_support_bot.shared.logging import configure_logging
from group_support_bot.shared.settings import LogLevel, get_settings

REQUIRED_SHARE = 0.9


async def score(cases_file: Path, answer: Callable[[str, str], Awaitable[str]]) -> bool:
    """Prints every wrong answer and the totals. True when enough are right.

    `answer` gets the text of a message, and the same with the messages it answers.
    """
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    configure_logging(LogLevel.WARNING)
    cases = json.loads(cases_file.read_text(encoding="utf-8"))
    right_count = 0
    started_at = time.monotonic()
    for case in cases:
        try:
            given = await answer(case["text"], _thread_text(case))
        except RetryableError as error:
            given = f"no answer ({error.reason})"
        if given == case["expected"]:
            right_count += 1
        else:
            print(f"wrong: {given}, should be {case['expected']}: {case['text']}", flush=True)
    await close_connections()
    seconds_each = (time.monotonic() - started_at) / len(cases)
    print(f"{right_count} of {len(cases)} right, {seconds_each:.1f} s per message")
    return right_count >= REQUIRED_SHARE * len(cases)


def _thread_text(case: dict[str, Any]) -> str:
    """The text with the messages in the case's `earlier`, as the bot shows it to the model."""
    earlier = [
        StoredMessage(
            message_id="",
            tenant_id="",
            group_id="",
            sender_id="",
            sender_name=message["sender_name"],
            text=message["text"],
            has_image=False,
            sent_at=datetime.now(UTC),
            is_from_bot=False,
            gets_reply=False,
            status=MessageStatus.DONE,
            label=None,
            needs_person=False,
            reply_to_message_id=None,
            delivery_status=None,
        )
        for message in case.get("earlier", [])
    ]
    limit = get_settings().thread_message_max_characters
    return text_in_thread(case["text"], earlier, limit)
