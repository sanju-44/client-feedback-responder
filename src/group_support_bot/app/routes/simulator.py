"""The simulated group chat: a page for trying the bot on a laptop, without WhatsApp."""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse

from group_support_bot.shared.settings import Environment, Settings, get_settings

_PAGE = Path(__file__).parents[1] / "static" / "simulator.html"

router = APIRouter(tags=["simulator"])


@router.get("/simulator", include_in_schema=False)
async def simulator(settings: Annotated[Settings, Depends(get_settings)]) -> FileResponse:
    """The chat page. It exists on a developer's machine only, because it has no login."""
    if settings.environment is not Environment.LOCAL:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    return FileResponse(_PAGE)
