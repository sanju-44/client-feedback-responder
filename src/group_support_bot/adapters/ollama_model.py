"""The local model, served by Ollama."""

from http import HTTPStatus

import httpx


async def is_model_ready(client: httpx.AsyncClient, model_url: str, model_name: str) -> bool:
    """Whether the model server answers and has the model downloaded (see `make model`)."""
    try:
        response = await client.get(f"{model_url}/api/tags")
        if response.status_code != HTTPStatus.OK:
            return False
        downloaded_models = response.json().get("models", [])
    except httpx.HTTPError, ValueError:
        return False
    return any(model.get("name") == model_name for model in downloaded_models)
