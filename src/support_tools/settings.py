"""Settings of the MCP server, loaded from TOOLS_* environment variables."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class ToolServerSettings(BaseSettings):
    """Every setting of the MCP server. Add one together with the first code that reads it."""

    model_config = SettingsConfigDict(env_prefix="TOOLS_", env_ignore_empty=True, frozen=True)

    # Names this server may be called by. Any other Host header is refused, which stops a web page
    # in someone's browser from reaching the tools (DNS rebinding).
    allowed_hosts: list[str] = ["localhost:*", "127.0.0.1:*"]


@lru_cache
def get_tool_server_settings() -> ToolServerSettings:
    """The settings for this process, read once."""
    return ToolServerSettings()
