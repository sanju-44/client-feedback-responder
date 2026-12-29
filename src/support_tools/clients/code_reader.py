"""Reads the code of each client's program from a folder. It never changes or runs it."""

import asyncio
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Protocol

import structlog

from group_support_bot.shared.log_events import LogEvent
from support_tools.clients.java_code import (
    shorten_code,
    split_code,
    split_long,
    words_in,
)

_SUFFIX = ".java"


class SearchIndex(Protocol):
    async def find(self, tenant_id: str, question: str, limit: int) -> list[str] | None: ...


class CodeReader:
    """The Java files of each client that has a folder."""

    def __init__(self, folder_by_tenant: Mapping[str, Path], index: SearchIndex) -> None:
        self._folder_by_tenant = folder_by_tenant
        self._index = index

    async def find_files(self, tenant_id: str, words: str, max_files: int) -> list[str] | None:
        """The names of the files that may be about these words, the likeliest first. None when the
        client has no folder, or when its code is not in the index yet.
        """
        if tenant_id not in self._folder_by_tenant:
            return None
        found = await self._index.find(tenant_id, words, max_files)
        if found is None:
            structlog.get_logger().warning(LogEvent.CODE_NOT_INDEXED, tenant_id=tenant_id)
            return None
        # A file can be gone since the index was made.
        return [name for name in found if self._find_path(tenant_id, name) is not None]

    async def read_file(
        self, tenant_id: str, file_name: str, words: str, max_characters: int
    ) -> str | None:
        """The code, or of a longer file the methods that share the most words with these. None when
        the client has no such file.
        """
        path = self._find_path(tenant_id, file_name)
        if path is None:
            return None
        code = await asyncio.to_thread(_read_code, path)
        return shorten_code(code, words_in(words), max_characters)

    def _find_path(self, tenant_id: str, file_name: str) -> Path | None:
        """Only a Java file inside the client's folder is found, so no name can lead out of it."""
        folder = self._folder_by_tenant.get(tenant_id)
        if folder is None:
            return None
        path = (folder / file_name).resolve()
        is_code = path.is_relative_to(folder.resolve()) and path.suffix == _SUFFIX
        return path if is_code and path.is_file() else None


def split_files(folder: Path, chunk_max_characters: int) -> Iterator[tuple[str, list[str]]]:
    """The name of every Java file in the folder, with its code split into its methods, and a long
    method into several chunks.
    """
    for path in sorted(folder.rglob(f"*{_SUFFIX}")):
        parts = split_code(_read_code(path))
        chunks = [chunk for part in parts for chunk in split_long(part, chunk_max_characters)]
        yield path.relative_to(folder).as_posix(), chunks


def _read_code(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")
