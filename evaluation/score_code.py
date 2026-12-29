"""Scores how the model tells whether the sample code explains a report. Part of `make evaluate`.

It scores yes or no only. Whether an explanation is right needs a person, so each one is printed.
"""

import asyncio
import sys
from pathlib import Path

from scoring import ShownTexts, score

from group_support_bot.app.wiring import get_language_model
from group_support_bot.domain.code_rules import NOT_FROM_CODE_FINDING
from group_support_bot.modules.code_check.api import CodeCheckLimits, check_code
from group_support_bot.shared.contracts import CodeFile
from group_support_bot.shared.settings import get_settings
from support_tools.clients.code_reader import CodeReader

TENANT_ID = "ten_demo"
READER = CodeReader({TENANT_ID: Path(__file__).parents[1] / "sample-code/java"}, limit=8)


class SampleCode:
    """The Java sample, as the MCP server would return it."""

    async def find_code_files(self, tenant_id: str, words: str) -> list[CodeFile] | None:
        return READER.find_files(tenant_id, words)

    async def read_code_file(self, tenant_id: str, file_name: str) -> str:
        return str(READER.read_file(tenant_id, file_name))


async def is_from_code(texts: ShownTexts) -> str:
    settings = get_settings()
    limits = CodeCheckLimits(
        settings.code_max_files,
        settings.code_file_max_characters,
        settings.code_explanation_max_tokens,
    )
    finding = await check_code(
        TENANT_ID, texts.to_match, SampleCode(), get_language_model(), limits
    )
    print(f"\n{texts.alone}\n-> {finding}", flush=True)
    return "no" if finding == NOT_FROM_CODE_FINDING else "yes"


if __name__ == "__main__":
    cases_file = Path(__file__).with_name("code_reports.json")
    sys.exit(0 if asyncio.run(score(cases_file, is_from_code)) else 1)
