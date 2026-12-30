"""Reads the code of each client's program from a folder. It never changes or runs it."""

import asyncio
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Protocol

import structlog

from group_support_bot.shared.log_events import LogEvent
from support_tools.clients.code_splitter import (
    LANGUAGE_BY_SUFFIX,
    shorten_code,
    split_code,
    split_long,
    words_in,
)

# What others wrote, or a tool made: installed packages and built code.
_FOREIGN_FOLDERS = {"dist", "node_modules", "site-packages", "venv"}
_MINIFIED_ENDING = ".min.js"


class SearchIndex(Protocol):
    async def find(self, tenant_id: str, question: str, limit: int) -> list[str] | None: ...


class CodeReader:
    """The code files of each client that has a folder."""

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
        return shorten_code(code, path.suffix, words_in(words), max_characters)

    def _find_path(self, tenant_id: str, file_name: str) -> Path | None:
        """Only a code file inside the client's folder is found, so no name can lead out of it."""
        folder = self._folder_by_tenant.get(tenant_id)
        if folder is None:
            return None
        path = (folder / file_name).resolve()
        is_code = path.is_relative_to(folder.resolve()) and path.suffix in LANGUAGE_BY_SUFFIX
        return path if is_code and path.is_file() else None


def split_files(folder: Path, chunk_max_characters: int) -> Iterator[tuple[str, list[str]]]:
    """The name of every code file in the folder, with its code split into its methods, and a long
    method into several chunks. A file without code of its own has no chunks.
    """
    for path in sorted(_code_files(folder)):
        parts = split_code(_read_code(path), path.suffix)
        chunks = [chunk for part in parts for chunk in split_long(part, chunk_max_characters)]
        yield path.relative_to(folder).as_posix(), chunks


def _code_files(folder: Path) -> Iterator[Path]:
    """Without the code in hidden and foreign folders."""
    for parent, folder_names, file_names in folder.walk():
        folder_names[:] = [
            name for name in folder_names if name not in _FOREIGN_FOLDERS and name[0] != "."
        ]
        for name in file_names:
            path = parent / name
            if path.suffix in LANGUAGE_BY_SUFFIX and not name.endswith(_MINIFIED_ENDING):
                yield path


def _read_code(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")
