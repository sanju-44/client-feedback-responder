"""Updates the index of every client's code: `python -m support_tools.index_code`. The clients must
exist: load their groups first.
"""

import asyncio

import structlog

from group_support_bot.shared.log_events import LogEvent
from group_support_bot.shared.logging import configure_logging
from group_support_bot.shared.settings import LogLevel
from support_tools.clients.code_index import CodeIndex
from support_tools.clients.code_reader import split_files
from support_tools.clients.database import create_engine
from support_tools.clients.embedding_model import create_embedding_model
from support_tools.settings import get_tool_server_settings


async def index_code() -> None:
    """The index of each client becomes that of the code in its folder."""
    settings = get_tool_server_settings()
    engine = create_engine(settings.database_url)
    index = CodeIndex(engine, create_embedding_model(settings))
    try:
        for tenant_id, folder in settings.code_folder_by_tenant.items():
            files = split_files(folder, settings.code_chunk_max_characters)
            changed_count = await index.update(tenant_id, files)
            structlog.get_logger().info(
                LogEvent.CODE_INDEXED, tenant_id=tenant_id, changed_file_count=changed_count
            )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    configure_logging(LogLevel.INFO)
    asyncio.run(index_code())
