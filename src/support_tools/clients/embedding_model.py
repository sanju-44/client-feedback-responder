"""The model that turns code and questions into lists of numbers, which are close to each other when
the meaning is similar. Served by Ollama.
"""

from collections.abc import Sequence
from itertools import batched

import httpx
from pydantic import BaseModel

from support_tools.settings import ToolServerSettings

# How EmbeddingGemma 2 has to be asked, from its model card. Another model needs other texts.
_QUESTION = "task: code retrieval | query: {text}"
_CODE = "title: {file_name} | text: {code}"
# Small enough that one call never takes long.
_TEXTS_PER_CALL = 16


class _Answer(BaseModel):
    embeddings: list[list[float]]


class EmbeddingModel:
    def __init__(
        self, client: httpx.AsyncClient, model_url: str, model_name: str, context_tokens: int
    ) -> None:
        self._client = client
        self._embed_url = f"{model_url}/api/embed"
        self.model_name = model_name
        self._context_tokens = context_tokens

    async def embed_question(self, text: str) -> list[float]:
        """The meaning of a question about code."""
        (embedding,) = await self._embed([_QUESTION.format(text=text)])
        return embedding

    async def embed_code(self, file_name: str, chunks: Sequence[str]) -> list[list[float]]:
        """The meaning of each chunk of a file."""
        texts = [_CODE.format(file_name=file_name, code=chunk) for chunk in chunks]
        return [
            embedding
            for some_texts in batched(texts, _TEXTS_PER_CALL, strict=False)
            for embedding in await self._embed(some_texts)
        ]

    async def _embed(self, texts: Sequence[str]) -> list[list[float]]:
        """What does not fit into the context is left out."""
        response = await self._client.post(
            self._embed_url,
            json={
                "model": self.model_name,
                "input": list(texts),
                "options": {"num_ctx": self._context_tokens},
            },
        )
        response.raise_for_status()
        return _Answer.model_validate_json(response.content).embeddings


def create_embedding_model(settings: ToolServerSettings) -> EmbeddingModel:
    """The model of the settings, whose every answer has a time limit."""
    return EmbeddingModel(
        httpx.AsyncClient(timeout=settings.embedding_timeout_seconds),
        settings.embedding_model_url,
        settings.embedding_model_name,
        settings.embedding_context_tokens,
    )
