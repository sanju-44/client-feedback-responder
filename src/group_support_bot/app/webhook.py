"""The WhatsApp entry point: `uvicorn group_support_bot.app.webhook:app`.

It runs apart from the API, because it is the only part that may be reached from the internet. It
has no other routes and no API description.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from group_support_bot.app.main import (
    exit_with_bad_settings,
    load_settings_or_exit,
    prepare_app,
    run_service,
)
from group_support_bot.app.routes import whatsapp
from group_support_bot.app.routes.health import healthz
from group_support_bot.shared.settings import Settings


def exit_without_secrets(settings: Settings) -> None:
    """Stops the process unless every WhatsApp secret is set."""
    secrets = {
        "SUPPORT_WHATSAPP_ACCESS_TOKEN": settings.whatsapp_access_token,
        "SUPPORT_WHATSAPP_APP_SECRET": settings.whatsapp_app_secret,
        "SUPPORT_WHATSAPP_VERIFY_TOKEN": settings.whatsapp_verify_token,
    }
    missing = [name for name, secret in secrets.items() if secret is None]
    if missing:
        exit_with_bad_settings(missing)


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    exit_without_secrets(load_settings_or_exit())
    async with run_service(app):
        yield


def create_app() -> FastAPI:
    """The webhook and a liveness check, nothing else."""
    app = FastAPI(title="group-support-bot webhook", openapi_url=None, lifespan=_lifespan)
    prepare_app(app)
    app.add_api_route("/healthz", healthz)
    app.include_router(whatsapp.router)
    return app


app = create_app()
