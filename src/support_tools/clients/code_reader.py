"""Reads the code of each client's program from a folder. It never changes or runs it."""

import asyncio
import re
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Protocol

import structlog

from group_support_bot.shared.contracts import CodeFile
from group_support_bot.shared.log_events import LogEvent
from support_tools.clients.code_index import FoundFiles
from support_tools.clients.java_code import (
    leave_out_imports,
    shorten_code,
    split_code,
    words_in,
)

_SUFFIX = ".java"
# The first line of a file's first Javadoc comment says what the file is for.
_FIRST_COMMENT_LINE = re.compile(r"/\*\*[\s*]*(.+?)\s*(?:\*/|\n)")
_LINE_MAX_CHARACTERS = 200


class WordIndex(Protocol):
    async def find(self, tenant_id: str, words: set[str], limit: int) -> FoundFiles | None: ...


class CodeReader:
    """The Java files of each client that has a folder."""

    def __init__(self, folder_by_tenant: Mapping[str, Path], index: WordIndex, limit: int) -> None:
        self._folder_by_tenant = folder_by_tenant
        self._index = index
        self._limit = limit

    async def find_files(self, tenant_id: str, words: str) -> list[CodeFile] | None:
        """The files that may be about these words, the likeliest first, each with its best line.
        None when the client has no folder, or when its code is not in the index yet.
        """
        if tenant_id not in self._folder_by_tenant:
            return None
        found = await self._index.find(tenant_id, words_in(words), self._limit)
        if found is None:
            structlog.get_logger().warning(LogEvent.CODE_NOT_INDEXED, tenant_id=tenant_id)
            return None
        return await asyncio.to_thread(self._describe, tenant_id, found)

    async def read_file(
        self, tenant_id: str, file_name: str, words: str, max_characters: int
    ) -> str | None:
        """The code, or of a longer file the methods that share the most words with these. None when
        the client has no such file.
        """
        code = await asyncio.to_thread(self._read, tenant_id, file_name)
        return None if code is None else shorten_code(code, words_in(words), max_characters)

    def _describe(self, tenant_id: str, found: FoundFiles) -> list[CodeFile]:
        def weigh(line: str) -> float:
            return sum(found.weight_by_word.get(word, 0) for word in words_in(line))

        # A file can be gone since the index was made.
        code_by_name = {name: self._read(tenant_id, name) for name in found.file_names}
        return [
            CodeFile(
                file_name=name,
                summary=_summary(code),
                matching_line=max(_lines(code), key=weigh, default=""),
            )
            for name, code in code_by_name.items()
            if code is not None
        ]

    def _read(self, tenant_id: str, file_name: str) -> str | None:
        """Only a Java file inside the client's folder is opened, so no name can lead out of it."""
        folder = self._folder_by_tenant.get(tenant_id)
        if folder is None:
            return None
        path = (folder / file_name).resolve()
        is_code = path.is_relative_to(folder.resolve()) and path.suffix == _SUFFIX
        return _read_code(path) if is_code and path.is_file() else None


def split_files(folder: Path) -> Iterator[tuple[str, list[str]]]:
    """The name of every Java file in the folder, with its code split into its methods."""
    for path in sorted(folder.rglob(f"*{_SUFFIX}")):
        yield path.relative_to(folder).as_posix(), split_code(_read_code(path))


def _read_code(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _lines(code: str) -> list[str]:
    return [line.strip()[:_LINE_MAX_CHARACTERS] for line in leave_out_imports(code).splitlines()]


def _summary(code: str) -> str:
    comment = _FIRST_COMMENT_LINE.search(code)
    return "" if comment is None else comment[1]
