"""The local model, served by Ollama."""

import base64
import json
from collections.abc import Sequence
from http import HTTPStatus
from typing import Any

import httpx
import structlog

from group_support_bot.shared.errors import ReasonCode, RetryableError
from group_support_bot.shared.log_events import LogEvent

_NANOSECONDS_PER_MS = 1_000_000


class OllamaModel:
    """A LanguageModel that answers through Ollama's chat API."""

    def __init__(
        self,
        client: httpx.AsyncClient,
        model_url: str,
        model_name: str,
        context_tokens: int,
        description_tokens: int,
    ) -> None:
        self._client = client
        self._chat_url = f"{model_url}/api/chat"
        self._model_name = model_name
        self._context_tokens = context_tokens
        self._choice_options = {"temperature": 0, "num_ctx": context_tokens}
        self._description_options = {**self._choice_options, "num_predict": description_tokens}

    async def load(self) -> None:
        """Loads the model into memory, so that the first message does not wait for it."""
        await self._post(
            {
                "model": self._model_name,
                "messages": [],
                "stream": False,
                "options": {"num_ctx": self._context_tokens},
            }
        )

    async def choose(self, instructions: str, text: str, options: Sequence[str]) -> str:
        """The option that fits the text. The answer's shape is enforced, so it is one of them."""
        choice = {"type": "string", "enum": list(options)}
        shape = {"type": "object", "properties": {"choice": choice}, "required": ["choice"]}
        settings = {"format": shape, "options": self._choice_options}
        answer = await self._ask(instructions, {"content": text}, settings)
        try:
            return str(json.loads(answer)["choice"])
        except (ValueError, KeyError, TypeError) as error:
            raise RetryableError(ReasonCode.MODEL_ANSWER_UNUSABLE, type(error).__name__) from error

    async def describe(self, instructions: str, image: bytes) -> str:
        """What the image shows. Ollama makes a large one smaller, so that it always fits."""
        question = {"content": "The picture.", "images": [base64.b64encode(image).decode()]}
        return await self._ask(instructions, question, {"options": self._description_options})

    async def write(self, instructions: str, text: str, max_tokens: int) -> str:
        """A few words or sentences about the text, cut off at `max_tokens`."""
        options = {**self._choice_options, "num_predict": max_tokens}
        return await self._ask(instructions, {"content": text}, {"options": options})

    async def _ask(
        self, instructions: str, question: dict[str, Any], settings: dict[str, Any]
    ) -> str:
        request = {
            "model": self._model_name,
            "stream": False,
            "think": False,
            "messages": [
                {"role": "system", "content": instructions},
                {"role": "user", **question},
            ],
            **settings,
        }
        response = await self._post(request)
        try:
            answer = response.json()
            text = str(answer["message"]["content"])
        except (ValueError, KeyError, TypeError) as error:
            raise RetryableError(ReasonCode.MODEL_ANSWER_UNUSABLE, type(error).__name__) from error
        structlog.get_logger().info(
            LogEvent.MODEL_ANSWERED,
            input_tokens=answer.get("prompt_eval_count"),
            output_tokens=answer.get("eval_count"),
            duration_ms=answer.get("total_duration", 0) // _NANOSECONDS_PER_MS,
        )
        return text

    async def _post(self, request: dict[str, Any]) -> httpx.Response:
        try:
            response = await self._client.post(self._chat_url, json=request)
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise RetryableError(ReasonCode.DEPENDENCY_UNAVAILABLE, type(error).__name__) from error
        return response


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
