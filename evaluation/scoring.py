"""Scores the real model on made-up messages. Shared by the scripts beside it.

A case has the `text` of a message and the `expected` answer. It may have an `image` from the folder
`images`, all of them drawn for this, and the messages it answers in `earlier`.
"""

import json
import sys
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from group_support_bot.app.wiring import close_connections, get_language_model
from group_support_bot.domain.thread_rules import text_in_thread, text_with_image
from group_support_bot.modules.vision.api import describe_image
from group_support_bot.shared.contracts import MessageStatus, StoredMessage
from group_support_bot.shared.errors import RetryableError
from group_support_bot.shared.logging import configure_logging
from group_support_bot.shared.settings import LogLevel, get_settings

REQUIRED_SHARE = 0.9
IMAGES = Path(__file__).with_name("images")


async def score(cases_file: Path, answer: Callable[[str, str], Awaitable[str]]) -> bool:
    """Prints every wrong answer and the totals. True when enough are right.

    `answer` gets the text of a message, its image told in words, and the same with the messages it
    answers.
    """
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    configure_logging(LogLevel.WARNING)
    cases = json.loads(cases_file.read_text(encoding="utf-8"))
    right_count = 0
    started_at = time.monotonic()
    for case in cases:
        try:
            given = await answer(*await _shown_texts(case))
        except RetryableError as error:
            given = f"no answer ({error.reason})"
        if given == case["expected"]:
            right_count += 1
        else:
            print(f"wrong: {given}, should be {case['expected']}: {_name(case)}", flush=True)
    await close_connections()
    seconds_each = (time.monotonic() - started_at) / len(cases)
    print(f"{right_count} of {len(cases)} right, {seconds_each:.1f} s per message")
    return right_count >= REQUIRED_SHARE * len(cases)


async def _shown_texts(case: dict[str, Any]) -> tuple[str, str]:
    """The message as the bot shows it to the model, alone and with the messages it answers."""
    text = text_with_image(await _message(case))
    earlier = [await _message(answered) for answered in case.get("earlier", [])]
    limit = get_settings().thread_message_max_characters
    return text, text_in_thread(text, earlier, limit)


async def _message(case: dict[str, Any]) -> StoredMessage:
    image = case.get("image")
    return StoredMessage(
        message_id="",
        tenant_id="",
        group_id="",
        sender_id="",
        sender_name=case.get("sender_name", ""),
        text=case["text"],
        has_image=image is not None,
        image_description=None if image is None else await _description(image),
        sent_at=datetime.now(UTC),
        is_from_bot=False,
        gets_reply=False,
        status=MessageStatus.DONE,
        label=None,
        needs_person=False,
        reply_to_message_id=None,
        delivery_status=None,
    )


async def _description(image: str) -> str:
    return await describe_image((IMAGES / image).read_bytes(), get_language_model())


def _name(case: dict[str, Any]) -> str:
    return " ".join(part for part in (case["text"], case.get("image")) if part)
