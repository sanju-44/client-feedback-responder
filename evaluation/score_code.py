"""Scores how the model tells whether the sample code explains a report. Part of `make evaluate`.

It scores yes or no only. Whether an explanation is right needs a person, so each one is printed.
"""

import asyncio
import sys
from pathlib import Path

from scoring import ShownTexts, score

from group_support_bot.app.wiring import get_known_issue_source, get_language_model
from group_support_bot.domain.code_rules import NOT_FROM_CODE_FINDING
from group_support_bot.modules.code_check.api import CodeCheckLimits, check_code
from group_support_bot.shared.settings import get_settings

TENANT_ID = "ten_demo"


async def is_from_code(texts: ShownTexts) -> str:
    settings = get_settings()
    limits = CodeCheckLimits(
        settings.code_max_files,
        settings.code_file_max_characters,
        settings.code_explanation_max_tokens,
    )
    finding = await check_code(
        TENANT_ID, texts.to_match, get_known_issue_source(), get_language_model(), limits
    )
    print(f"\n{texts.alone}\n-> {finding}", flush=True)
    return "no" if finding == NOT_FROM_CODE_FINDING else "yes"


if __name__ == "__main__":
    cases_file = Path(__file__).with_name("code_reports.json")
    sys.exit(0 if asyncio.run(score(cases_file, is_from_code)) else 1)
