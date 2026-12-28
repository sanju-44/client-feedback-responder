"""Scores the real model on made-up messages. Shared by the scripts beside it."""

import json
import sys
import time
from collections.abc import Awaitable, Callable
from pathlib import Path

from group_support_bot.app.wiring import close_connections
from group_support_bot.shared.errors import RetryableError
from group_support_bot.shared.logging import configure_logging
from group_support_bot.shared.settings import LogLevel

REQUIRED_SHARE = 0.9


async def score(cases_file: Path, answer: Callable[[str], Awaitable[str]]) -> bool:
    """Prints every wrong answer and the totals. True when enough are right."""
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    configure_logging(LogLevel.WARNING)
    cases = json.loads(cases_file.read_text(encoding="utf-8"))
    right_count = 0
    started_at = time.monotonic()
    for case in cases:
        try:
            given = await answer(case["text"])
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
