"""The HTTP API: `uvicorn group_support_bot.app.main:app`."""

import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request, Response
from pydantic import ValidationError

from group_support_bot.app.errors import register_error_handlers, unhandled_error_response
from group_support_bot.app.routes import groups, health, simulator
from group_support_bot.app.wiring import close_connections
from group_support_bot.shared.log_events import LogEvent
from group_support_bot.shared.logging import configure_logging
from group_support_bot.shared.settings import (
    LogLevel,
    Settings,
    get_settings,
    invalid_setting_names,
)

_START_FAILED_EXIT_CODE = 1
_REQUEST_ID_PREFIX = "req_"
_REQUEST_ID_HEADER = "X-Request-Id"
_MS_PER_SECOND = 1000


def load_settings_or_exit() -> Settings:
    """The settings, or a `service.start_failed` line per bad setting and an exit.

    The error itself is dropped: its message quotes the values, and one may be a secret.
    """
    try:
        return get_settings()
    except ValidationError as error:
        configure_logging(LogLevel.ERROR)
        logger = structlog.get_logger()
        for setting_name in invalid_setting_names(error):
            logger.error(LogEvent.SERVICE_START_FAILED, setting_name=setting_name)
        raise SystemExit(_START_FAILED_EXIT_CODE) from None


@asynccontextmanager
async def _lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Start-up and shutdown. Uvicorn leaves this only after the requests it holds have finished."""
    settings = load_settings_or_exit()
    configure_logging(settings.log_level)
    logger = structlog.get_logger()
    logger.info(LogEvent.SERVICE_STARTED, environment=settings.environment)
    try:
        yield
    finally:
        logger.info(LogEvent.SERVICE_STOPPING)
        await close_connections()


async def track_request(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Gives every request an ID and logs one `api.request` line for it.

    The ID goes back in `X-Request-Id` on every response, a last-resort 500 included, and is
    bound to the log context, so every line of one request can be found together.
    """
    structlog.contextvars.clear_contextvars()
    request_id = f"{_REQUEST_ID_PREFIX}{uuid.uuid4().hex}"
    request.state.request_id = request_id
    structlog.contextvars.bind_contextvars(request_id=request_id)
    arrived_at = time.monotonic()
    try:
        response = await call_next(request)
    except Exception as error:  # the last resort: nothing else caught it
        response = unhandled_error_response(request_id, error)
    response.headers[_REQUEST_ID_HEADER] = request_id
    structlog.get_logger().info(
        LogEvent.API_REQUEST,
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        duration_ms=int((time.monotonic() - arrived_at) * _MS_PER_SECOND),
    )
    return response


def create_app() -> FastAPI:
    """The application with its handlers, middleware and routes."""
    app = FastAPI(title="group-support-bot", version="0.1.0", lifespan=_lifespan)
    register_error_handlers(app)
    app.middleware("http")(track_request)
    app.include_router(health.router)
    app.include_router(groups.router)
    app.include_router(simulator.router)
    return app


app = create_app()
