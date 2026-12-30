"""The index of every client's code in Postgres: the words of each chunk, and its meaning."""

import hashlib
import json
from collections import defaultdict
from collections.abc import Iterable, Sequence
from typing import Protocol

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from support_tools.clients.code_splitter import weigh_words, words_in

# A word of the file's name counts this many times.
_NAME_FACTOR = 4
# How many files of each list count when the two are merged, and how little the first places differ:
# the usual value for this way of merging.
_FILES_PER_LIST = 50
_RANK_OFFSET = 60

_COUNT_CHUNKS = text("SELECT count(*) FROM code_chunks WHERE tenant_id = :tenant_id")
_COUNT_WORDS = text(
    """
    SELECT asked.word, count(*)
    FROM unnest(CAST(:words AS varchar[])) AS asked (word)
    JOIN code_chunks ON words @> ARRAY[asked.word] AND tenant_id = :tenant_id
    GROUP BY asked.word
    """
)
# A file is as good as its best chunk. Each word is looked up in the index: going through the chunks
# instead took eight times as long for 2,300 files.
_FIND_BY_WORDS = text(
    """
    SELECT file_name
    FROM (
        SELECT
            file_name,
            sum(weight * CASE WHEN word = ANY (name_words) THEN :name_factor ELSE 1 END) AS score
        FROM unnest(CAST(:words AS varchar[]), CAST(:weights AS float8[])) AS asked (word, weight)
        JOIN code_chunks ON words @> ARRAY[word] AND tenant_id = :tenant_id
        GROUP BY file_name, chunk_number
    ) AS chunks
    GROUP BY file_name
    ORDER BY max(score) DESC, file_name
    LIMIT :limit
    """
)
_FIND_BY_MEANING = text(
    """
    SELECT file_name
    FROM code_chunks
    WHERE tenant_id = :tenant_id AND embedding IS NOT NULL
    GROUP BY file_name
    ORDER BY min(embedding <=> CAST(:embedding AS vector)), file_name
    LIMIT :limit
    """
)
_LIST = text(
    """
    SELECT file_name, content_hash
    FROM code_chunks
    WHERE tenant_id = :tenant_id
    ORDER BY chunk_number
    """
)
_LIST_EMBEDDINGS = text(
    """
    SELECT content_hash, CAST(embedding AS text)
    FROM code_chunks
    WHERE tenant_id = :tenant_id AND file_name = :file_name AND embedding IS NOT NULL
    """
)
_DELETE = text("DELETE FROM code_chunks WHERE tenant_id = :tenant_id AND file_name = :file_name")
_INSERT = text(
    """
    INSERT INTO code_chunks (
        tenant_id, file_name, chunk_number, content_hash, words, name_words, embedding
    )
    VALUES (
        :tenant_id, :file_name, :chunk_number, :content_hash, :words, :name_words,
        CAST(:embedding AS vector)
    )
    """
)


class Embedder(Protocol):
    """Turns texts into lists of numbers. Those of a similar meaning are close to each other."""

    @property
    def model_name(self) -> str: ...

    async def embed_question(self, text: str) -> list[float]: ...

    async def embed_code(self, file_name: str, chunks: Sequence[str]) -> list[list[float]]: ...


class CodeIndex:
    def __init__(self, engine: AsyncEngine, embedder: Embedder) -> None:
        self._engine = engine
        self._embedder = embedder

    async def find(self, tenant_id: str, question: str, limit: int) -> list[str] | None:
        """The files that are about the question, by its words and by its meaning. None when no code
        of the client is in the index.
        """
        tenant = {"tenant_id": tenant_id}
        async with self._engine.connect() as connection:
            total = (await connection.execute(_COUNT_CHUNKS, tenant)).scalar_one()
        if total == 0:
            return None
        embedding = json.dumps(await self._embedder.embed_question(question))
        most = tenant | {"limit": _FILES_PER_LIST}
        async with self._engine.connect() as connection:
            asked = tenant | {"words": sorted(words_in(question))}
            counts = (await connection.execute(_COUNT_WORDS, asked)).all()
            weight_by_word = weigh_words({word: count for word, count in counts}, total)
            weighed = {
                "words": list(weight_by_word),
                "weights": list(weight_by_word.values()),
                "name_factor": _NAME_FACTOR,
            }
            by_words = await connection.execute(_FIND_BY_WORDS, most | weighed)
            by_meaning = await connection.execute(_FIND_BY_MEANING, most | {"embedding": embedding})
            file_names = merge_rankings(by_words.scalars().all(), by_meaning.scalars().all())
        return file_names[:limit]

    async def update(self, tenant_id: str, files: Iterable[tuple[str, Sequence[str]]]) -> int:
        """Makes the client's index match these files, each a name and its chunks. The number of
        files that were added, changed or removed. Each file is saved at once, so that a run that
        stops can go on later.
        """
        hashes_by_file = defaultdict[str, list[str | None]](list)
        async with self._engine.connect() as connection:
            for file_name, content_hash in await connection.execute(
                _LIST, {"tenant_id": tenant_id}
            ):
                hashes_by_file[file_name].append(content_hash)
        changed_count = 0
        for file_name, chunks in files:
            if hashes_by_file.pop(file_name, []) != [self._hash(chunk) for chunk in chunks]:
                await self._replace(tenant_id, file_name, chunks)
                changed_count += 1
        for file_name in hashes_by_file:
            await self._replace(tenant_id, file_name, [])
        return changed_count + len(hashes_by_file)

    async def _replace(self, tenant_id: str, file_name: str, chunks: Sequence[str]) -> None:
        """Only the chunks that the file did not have before are given to the model."""
        file = {"tenant_id": tenant_id, "file_name": file_name}
        async with self._engine.connect() as connection:
            known = (await connection.execute(_LIST_EMBEDDINGS, file)).all()
        embedding_by_hash = {content_hash: embedding for content_hash, embedding in known}
        chunk_by_hash = {self._hash(chunk): chunk for chunk in chunks}
        new = [key for key in chunk_by_hash if key not in embedding_by_hash]
        embeddings = await self._embedder.embed_code(file_name, [chunk_by_hash[key] for key in new])
        embedding_by_hash |= zip(new, map(json.dumps, embeddings), strict=True)
        rows = [
            file
            | {
                "chunk_number": chunk_number,
                "content_hash": self._hash(chunk),
                "words": sorted(words_in(f"{file_name} {chunk}")),
                "name_words": sorted(words_in(file_name)),
                "embedding": embedding_by_hash[self._hash(chunk)],
            }
            for chunk_number, chunk in enumerate(chunks)
        ]
        async with self._engine.begin() as connection:
            await connection.execute(_DELETE, file)
            if rows:
                await connection.execute(_INSERT, rows)

    def _hash(self, chunk: str) -> str:
        """Another model gives other numbers, so its name counts too."""
        return hashlib.sha256(f"{self._embedder.model_name}\n{chunk}".encode()).hexdigest()


def merge_rankings(*rankings: Sequence[str]) -> list[str]:
    """One list out of several: what is near the top of more of them comes first."""
    scores = defaultdict[str, float](float)
    for ranking in rankings:
        for place, name in enumerate(ranking):
            scores[name] += 1 / (_RANK_OFFSET + place)
    return sorted(scores, key=lambda name: (-scores[name], name))
