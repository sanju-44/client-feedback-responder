"""Scores how the model sorts messages. Part of `make evaluate`: run it before any change to a
prompt or to the model. It fails when too few are right.
"""

import asyncio
import sys
from pathlib import Path

from scoring import ShownTexts, score

from group_support_bot.app.wiring import get_language_model
from group_support_bot.modules.triage.api import sort_message


async def label_of(texts: ShownTexts) -> str:
    return await sort_message(texts.to_sort, get_language_model())


if __name__ == "__main__":
    cases_file = Path(__file__).with_name("triage_messages.json")
    sys.exit(0 if asyncio.run(score(cases_file, label_of)) else 1)
