"""Structured JSON logging. Never log customer data, secrets, file contents or request bodies.

Our own lines go through structlog. A library's line (Uvicorn, asyncio) comes through the standard
`logging` module and is written as JSON too, so every line on the stream parses.
"""

import logging
import sys

import structlog
from structlog.typing import EventDict, WrappedLogger

from group_support_bot.shared.log_events import scrub_error, scrub_stack

# Uvicorn gives these their own handlers before the service starts; from then on ours is enough.
_UVICORN_LOGGERS = ("uvicorn", "uvicorn.access")
# These write the full address of every call made or received, and an address may hold a customer's
# value or a secret. Our own `api.request` line has the path without its query.
_ADDRESS_LOGGERS = ("httpx", "httpx2", "uvicorn.access")

_TIMESTAMPER = structlog.processors.TimeStamper(fmt="iso", utc=True)


def configure_logging(level: str) -> None:
    """Sends our lines and the libraries' lines to standard output, one JSON object per line."""
    library_handler = logging.StreamHandler(sys.stdout)
    library_handler.setFormatter(json_formatter())
    logging.basicConfig(handlers=[library_handler], level=level)
    for logger_name in _UVICORN_LOGGERS:
        uvicorn_logger = logging.getLogger(logger_name)
        uvicorn_logger.handlers.clear()
        uvicorn_logger.propagate = True
    for logger_name in _ADDRESS_LOGGERS:
        logging.getLogger(logger_name).setLevel(logging.WARNING)
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            _TIMESTAMPER,
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelName(level)),
        cache_logger_on_first_use=True,
    )


def json_formatter() -> logging.Formatter:
    """Writes a library's record, such as Uvicorn's, as one JSON line like structlog's.

    Named in `uvicorn_log_config.json`, so Uvicorn's own lines are JSON from its first line.
    """
    return structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_logger_name,
            structlog.processors.add_log_level,
            _TIMESTAMPER,
            _describe_exception,
        ],
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.JSONRenderer(),
        ],
    )


def _describe_exception(
    _logger: WrappedLogger, _method_name: str, event_dict: EventDict
) -> EventDict:
    """A library's traceback as our own errors are described: no message, which may hold a value."""
    exception_details = event_dict.pop("exc_info", None)
    if isinstance(exception_details, tuple) and isinstance(exception_details[1], Exception):
        event_dict["error_type"] = scrub_error(exception_details[1])
        event_dict["stack_trace"] = scrub_stack(exception_details[1])
    return event_dict
