"""Request and response shapes of the public API. Versioned with /v1: change them with care."""

from pydantic import BaseModel

from group_support_bot.shared.errors import ReasonCode


class HealthResponse(BaseModel):
    status: str


class ReadinessResponse(BaseModel):
    status: str
    checks: dict[str, bool]


class ErrorResponse(BaseModel):
    """What a refused or failed request returns. `error_id` is set only for an unexpected error."""

    request_id: str
    reason_code: ReasonCode
    error_id: str | None = None
