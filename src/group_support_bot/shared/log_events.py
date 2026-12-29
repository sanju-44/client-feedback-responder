"""Every log event name, and the one way to describe an error without its input values.

Log calls take a `LogEvent`, never a bare string: a test fails on any other name.
"""

import traceback
from enum import StrEnum

from pydantic import ValidationError


class LogEvent(StrEnum):
    SERVICE_STARTED = "service.started"
    SERVICE_STOPPING = "service.stopping"
    SERVICE_START_FAILED = "service.start_failed"
    API_REQUEST = "api.request"
    MESSAGE_SORTED = "message.sorted"
    MESSAGE_SORT_FAILED = "message.sort_failed"
    CODE_CHECKED = "code.checked"
    CODE_CHECK_FAILED = "code.check_failed"
    CODE_INDEXED = "code.indexed"
    CODE_NOT_INDEXED = "code.not_indexed"
    LOOKUP_FAILED = "lookup.failed"
    LOOKUP_REPEATED = "lookup.repeated"
    MESSAGE_IGNORED = "message.ignored"
    MESSAGE_REFUSED = "message.refused"
    MODEL_ANSWERED = "model.answered"
    MODEL_NOT_LOADED = "model.not_loaded"
    REPLY_SENT = "reply.sent"
    REPLY_FAILED = "reply.failed"
    REPLY_INTERRUPTED = "reply.interrupted"
    REPLY_UNDELIVERED = "reply.undelivered"
    TOOL_FAILED = "tool.failed"
    WEBHOOK_UNREADABLE = "webhook.unreadable"
    WHATSAPP_REFUSED = "whatsapp.refused"
    WORKER_PAUSED = "worker.paused"
    UNHANDLED_EXCEPTION = "unhandled_exception"


def scrub_stack(error: BaseException) -> list[str]:
    """Where an error was raised, as `file:line in function` per frame, outermost first.

    Source lines, local values and the error's message are left out: any may hold customer data.
    """
    return [
        f"{frame.filename}:{frame.lineno} in {frame.name}"
        for frame in traceback.extract_tb(error.__traceback__)
    ]


def scrub_error(error: BaseException) -> str:
    """Describes an error for the log without any input value.

    A validation error keeps each field name and error type; any other error keeps its type only,
    because its message may quote what was sent.
    """
    error_type = type(error).__name__
    if not isinstance(error, ValidationError):
        return error_type
    field_errors = ", ".join(
        f"{'.'.join(str(part) for part in field_error['loc'])}: {field_error['type']}"
        for field_error in error.errors(
            include_url=False, include_context=False, include_input=False
        )
    )
    return f"{error_type}({field_errors})"
