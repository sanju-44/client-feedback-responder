"""Scores the real model on made-up messages: `make evaluate`. Run it before any change to a prompt
or to the model. It fails when too few are right.
"""

import asyncio
import json
import sys
import time
from pathlib import Path

from group_support_bot.app.wiring import close_connections, get_language_model
from group_support_bot.modules.triage.api import sort_message
from group_support_bot.shared.errors import RetryableError
from group_support_bot.shared.logging import configure_logging
from group_support_bot.shared.settings import LogLevel

MESSAGES_FILE = Path(__file__).with_name("triage_messages.json")
REQUIRED_SHARE = 0.9


async def label_of(text: str) -> str:
    try:
        return await sort_message(text, get_language_model())
    except RetryableError as error:
        return f"no answer ({error.reason})"


async def score() -> bool:
    """Prints every wrong label and the totals. True when enough are right."""
    cases = json.loads(MESSAGES_FILE.read_text(encoding="utf-8"))
    right_count = 0
    started_at = time.monotonic()
    for case in cases:
        label = await label_of(case["text"])
        if label == case["label"]:
            right_count += 1
        else:
            print(f"wrong: {label}, should be {case['label']}: {case['text']}")
    await close_connections()
    seconds_each = (time.monotonic() - started_at) / len(cases)
    print(f"{right_count} of {len(cases)} right, {seconds_each:.1f} s per message")
    return right_count >= REQUIRED_SHARE * len(cases)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    configure_logging(LogLevel.WARNING)
    sys.exit(0 if asyncio.run(score()) else 1)
