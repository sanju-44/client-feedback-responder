FROM python:3.15-slim

COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /bin/uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH"

# Dependencies first, so code changes don't reinstall them.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src
COPY migrations ./migrations
COPY alembic.ini ./
RUN uv sync --frozen --no-dev

# Never run as root.
RUN useradd --create-home --uid 10001 service
USER service

# The bot listens on 8000. The MCP server runs from this same image on 8100, see the compose file.
EXPOSE 8000
# On SIGTERM Uvicorn stops accepting and gives the requests it holds 30 s to finish. Keep this
# longer than the slowest request, and the platform's stop timeout longer still.
# Uvicorn's own lines, its access log included, are JSON like the service's.
CMD ["uvicorn", "group_support_bot.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-graceful-shutdown", "30", "--log-config", "src/group_support_bot/shared/uvicorn_log_config.json"]
