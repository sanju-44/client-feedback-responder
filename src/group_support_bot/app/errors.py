"""Maps errors to HTTP responses, in one place."""

import uuid
from http import HTTPStatus

import structlog
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from group_support_bot.app.schemas import ErrorResponse
from group_support_bot.shared.errors import (
    NeedsReviewError,
    ReasonCode,
    RequestRejectedError,
    RetryableError,
    StageError,
)
from group_support_bot.shared.log_events import LogEvent, scrub_error, scrub_stack

_ERROR_ID_PREFIX = "err_"
_STATUS_BY_ERROR: dict[type[StageError], HTTPStatus] = {
    RequestRejectedError: HTTPStatus.UNPROCESSABLE_ENTITY,
    NeedsReviewError: HTTPStatus.OK,
    RetryableError: HTTPStatus.SERVICE_UNAVAILABLE,
}


async def _answer_stage_error(request: Request, error: Exception) -> JSONResponse:
    if not isinstance(error, StageError):  # registered for this type only
        raise error
    body = ErrorResponse(request_id=request.state.request_id, reason_code=error.reason)
    return JSONResponse(
        status_code=_STATUS_BY_ERROR[type(error)], content=body.model_dump(exclude_none=True)
    )


def unhandled_error_response(request_id: str, error: Exception) -> JSONResponse:
    """The last-resort 500: an error ID to quote, never the error's text."""
    error_id = f"{_ERROR_ID_PREFIX}{uuid.uuid4().hex}"
    structlog.get_logger().error(
        LogEvent.UNHANDLED_EXCEPTION,
        error_type=scrub_error(error),
        error_id=error_id,
        stack_trace=scrub_stack(error),
    )
    body = ErrorResponse(
        request_id=request_id, reason_code=ReasonCode.INTERNAL_ERROR, error_id=error_id
    )
    return JSONResponse(status_code=HTTPStatus.INTERNAL_SERVER_ERROR, content=body.model_dump())


def register_error_handlers(app: FastAPI) -> None:
    """Adds the handler for the errors a module may raise."""
    app.add_exception_handler(StageError, _answer_stage_error)
