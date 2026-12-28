"""Liveness and readiness endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from group_support_bot.app.schemas import HealthResponse, ReadinessResponse
from group_support_bot.app.wiring import readiness_checks

router = APIRouter(tags=["health"])


@router.get("/healthz")
async def healthz() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/readyz")
async def readyz(
    response: Response, checks: Annotated[dict[str, bool], Depends(readiness_checks)]
) -> ReadinessResponse:
    is_ready = all(checks.values())
    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadinessResponse(status="ready" if is_ready else "not_ready", checks=checks)
