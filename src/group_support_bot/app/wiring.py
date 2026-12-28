"""The only file that knows concrete adapters. Builds them once and hands them out."""

import asyncio
from functools import lru_cache

import httpx
from sqlalchemy.ext.asyncio import AsyncEngine

from group_support_bot.adapters.db.session import create_engine, is_database_reachable
from group_support_bot.adapters.known_issue_repository import KnownIssueRepository
from group_support_bot.adapters.mcp_tool_server import McpToolServer, is_tool_server_reachable
from group_support_bot.adapters.message_repository import MessageRepository
from group_support_bot.adapters.ollama_model import OllamaModel, is_model_ready
from group_support_bot.adapters.whatsapp_channel import WhatsAppChannel, WhatsAppWebhook
from group_support_bot.shared.settings import get_settings


@lru_cache
def get_engine() -> AsyncEngine:
    """The database engine, one per process."""
    settings = get_settings()
    return create_engine(
        settings.database_url, settings.database_pool_size, settings.database_timeout_seconds
    )


@lru_cache
def get_health_client() -> httpx.AsyncClient:
    """The HTTP client for readiness checks, one per process. Its time limit is short on purpose."""
    return httpx.AsyncClient(timeout=get_settings().readiness_timeout_seconds)


@lru_cache
def get_model_client() -> httpx.AsyncClient:
    """The HTTP client for the model, one per process."""
    return httpx.AsyncClient(timeout=get_settings().model_timeout_seconds)


@lru_cache
def get_language_model() -> OllamaModel:
    settings = get_settings()
    return OllamaModel(
        get_model_client(),
        settings.model_url,
        settings.model_name,
        settings.model_context_tokens,
        settings.image_description_max_tokens,
    )


@lru_cache
def get_message_store() -> MessageRepository:
    return MessageRepository(get_engine())


@lru_cache
def get_known_issue_repository() -> KnownIssueRepository:
    return KnownIssueRepository(get_engine())


@lru_cache
def get_known_issue_source() -> McpToolServer:
    settings = get_settings()
    return McpToolServer(settings.tool_server_url, settings.tool_timeout_seconds)


@lru_cache
def get_whatsapp_client() -> httpx.AsyncClient:
    """The HTTP client for sending replies, one per process."""
    return httpx.AsyncClient(timeout=get_settings().whatsapp_timeout_seconds)


@lru_cache
def get_chat_channel() -> WhatsAppChannel | None:
    """The channel that replies are sent through; None while WhatsApp is not set up."""
    settings = get_settings()
    if settings.whatsapp_access_token is None:
        return None
    return WhatsAppChannel(
        get_whatsapp_client(),
        settings.whatsapp_api_url,
        settings.whatsapp_access_token.get_secret_value(),
    )


@lru_cache
def get_channel_webhook() -> WhatsAppWebhook:
    settings = get_settings()
    if settings.whatsapp_app_secret is None or settings.whatsapp_verify_token is None:
        # Never fall back to an empty secret: anyone could sign with that.
        raise RuntimeError("the WhatsApp secrets are not set")
    return WhatsAppWebhook(
        settings.whatsapp_app_secret.get_secret_value(),
        settings.whatsapp_verify_token.get_secret_value(),
    )


async def close_connections() -> None:
    """Closes everything built above, at shutdown."""
    await get_whatsapp_client().aclose()
    await get_model_client().aclose()
    await get_health_client().aclose()
    await get_engine().dispose()


async def readiness_checks() -> dict[str, bool]:
    """What /readyz reports. Add a check here when a new dependency is added."""
    settings = get_settings()
    client = get_health_client()
    database, model, tool_server = await asyncio.gather(
        is_database_reachable(get_engine()),
        is_model_ready(client, settings.model_url, settings.model_name),
        is_tool_server_reachable(client, settings.tool_server_url),
    )
    return {"database": database, "model": model, "tool_server": tool_server}
