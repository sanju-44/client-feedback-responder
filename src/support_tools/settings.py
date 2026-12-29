"""Settings of the MCP server, loaded from TOOLS_* environment variables."""

from functools import lru_cache

from pydantic import DirectoryPath, PositiveFloat, PositiveInt
from pydantic_settings import BaseSettings, SettingsConfigDict


class ToolServerSettings(BaseSettings):
    """Every setting of the MCP server. Add one together with the first code that reads it."""

    model_config = SettingsConfigDict(
        env_prefix="TOOLS_", env_ignore_empty=True, frozen=True, hide_input_in_errors=True
    )

    # Names this server may be called by. Any other Host header is refused, which stops a web page
    # in someone's browser from reaching the tools (DNS rebinding).
    allowed_hosts: list[str] = ["localhost:*", "127.0.0.1:*"]

    # A login that may read the known issues, and read and write the index of the code.
    database_url: str
    database_timeout_seconds: PositiveFloat = 5
    known_issue_limit: PositiveInt = 10

    # Where the code of each client's program is. A client that is not in it has no code to look at.
    code_folder_by_tenant: dict[str, DirectoryPath] = {}
    # A longer method becomes several chunks, so that each fits into the embedding model's context.
    code_chunk_max_characters: PositiveInt = 4000

    # The model that finds code by its meaning, served by Ollama.
    embedding_model_url: str
    embedding_model_name: str
    embedding_context_tokens: PositiveInt = 2048
    embedding_timeout_seconds: PositiveFloat = 60


@lru_cache
def get_tool_server_settings() -> ToolServerSettings:
    """The settings for this process, read once."""
    return ToolServerSettings()
