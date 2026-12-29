"""The words of every client's code in Postgres, so that a search need not read the files."""

from collections.abc import Iterable, Sequence
from typing import NamedTuple

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from support_tools.clients.java_code import weigh_words, words_in

# A word of the file's name counts this many times.
_NAME_FACTOR = 4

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
_FIND = text(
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
_LIST = text(
    "SELECT file_name, words FROM code_chunks WHERE tenant_id = :tenant_id ORDER BY chunk_number"
)
_DELETE = text(
    "DELETE FROM code_chunks WHERE tenant_id = :tenant_id AND file_name = ANY (:file_names)"
)
_INSERT = text(
    """
    INSERT INTO code_chunks (tenant_id, file_name, chunk_number, words, name_words)
    VALUES (:tenant_id, :file_name, :chunk_number, :words, :name_words)
    """
)


class FoundFiles(NamedTuple):
    """The likeliest file first, and how much each word of the search tells."""

    file_names: list[str]
    weight_by_word: dict[str, float]


class CodeIndex:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def find(self, tenant_id: str, words: set[str], limit: int) -> FoundFiles | None:
        """The files that share the most telling words with these, words of a file's name above all.
        None when no code of the client is in the index.
        """
        asked = {"tenant_id": tenant_id, "words": sorted(words)}
        async with self._engine.connect() as connection:
            total = (await connection.execute(_COUNT_CHUNKS, {"tenant_id": tenant_id})).scalar_one()
            if total == 0:
                return None
            counts = (await connection.execute(_COUNT_WORDS, asked)).all()
            weight_by_word = weigh_words({word: count for word, count in counts}, total)
            weighed = {
                "words": list(weight_by_word),
                "weights": list(weight_by_word.values()),
                "name_factor": _NAME_FACTOR,
                "limit": limit,
            }
            file_names = (await connection.execute(_FIND, asked | weighed)).scalars().all()
        return FoundFiles(list(file_names), weight_by_word)

    async def update(self, tenant_id: str, files: Iterable[tuple[str, Sequence[str]]]) -> int:
        """Makes the client's index match these files, each a name and its chunks. The number of
        files that were added, changed or removed: the others are left as they are.
        """
        words_by_file = {
            file_name: [sorted(words_in(f"{file_name} {chunk}")) for chunk in chunks]
            for file_name, chunks in files
        }
        async with self._engine.begin() as connection:
            indexed_by_file: dict[str, list[list[str]]] = {}
            for file_name, words in await connection.execute(_LIST, {"tenant_id": tenant_id}):
                indexed_by_file.setdefault(file_name, []).append(words)
            changed = [
                file_name
                for file_name in words_by_file.keys() | indexed_by_file.keys()
                if words_by_file.get(file_name) != indexed_by_file.get(file_name)
            ]
            rows = [
                {
                    "tenant_id": tenant_id,
                    "file_name": file_name,
                    "chunk_number": chunk_number,
                    "words": words,
                    "name_words": sorted(words_in(file_name)),
                }
                for file_name in changed
                for chunk_number, words in enumerate(words_by_file.get(file_name, []))
            ]
            await connection.execute(_DELETE, {"tenant_id": tenant_id, "file_names": changed})
            if rows:
                await connection.execute(_INSERT, rows)
        return len(changed)
