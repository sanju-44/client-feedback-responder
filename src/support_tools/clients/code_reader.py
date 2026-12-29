"""Reads the code of each client's program from a folder. It never changes or runs it."""

import math
import re
from collections import Counter
from collections.abc import Mapping
from pathlib import Path

from group_support_bot.shared.contracts import CodeFile

_CODE_FILES = "*.java"
# The first line of a file's first Javadoc comment says what the file is for.
_FIRST_COMMENT_LINE = re.compile(r"/\*\*[\s*]*(.+?)\s*(?:\*/|\n)")
# A name such as `priceDelivery` or `MAX_QUANTITY` counts as its words.
_WORD = re.compile(r"[A-Z]?[a-z]{2,}|[A-Z]{3,}(?![a-z])")
# Only the start of a word counts, so that "refused" finds "refuses".
_WORD_START_LENGTH = 5
_WEIGHT_OF_FILE_NAME = 3
# These lines name other files, and say nothing about their own.
_LINES_ABOUT_OTHER_FILES = ("import ", "package ")
_LINE_MAX_CHARACTERS = 200


class CodeReader:
    """The Java files of each client that has a folder."""

    def __init__(self, folder_by_tenant: Mapping[str, Path], limit: int) -> None:
        self._folder_by_tenant = folder_by_tenant
        self._limit = limit

    def find_files(self, tenant_id: str, words: str) -> list[CodeFile] | None:
        """The files that share words with these, the likeliest first, each with its best line. Rare
        words count more, and words of the file's name most. None when the client has no folder.
        """
        if tenant_id not in self._folder_by_tenant:
            return None
        code_by_name = {name: _read(path) for name, path in self._path_by_name(tenant_id).items()}
        words_by_name = {name: _words(f"{name} {code}") for name, code in code_by_name.items()}
        file_count_by_word = Counter(word for found in words_by_name.values() for word in found)
        weight_by_word = {
            word: math.log(1 + len(code_by_name) / file_count_by_word[word])
            for word in _words(words)
            if word in file_count_by_word
        }

        def weigh(text: str) -> float:
            return sum(weight_by_word.get(word, 0) for word in _words(text))

        score_by_name = {
            name: weigh(code) + _WEIGHT_OF_FILE_NAME * weigh(name)
            for name, code in code_by_name.items()
        }
        likeliest = sorted(score_by_name, key=lambda name: (-score_by_name[name], name))
        return [
            CodeFile(
                file_name=name,
                summary=_summary(code_by_name[name]),
                matching_line=max(_lines(code_by_name[name]), key=weigh, default=""),
            )
            for name in likeliest[: self._limit]
            if score_by_name[name] > 0
        ]

    def read_file(self, tenant_id: str, file_name: str) -> str | None:
        """The code, or None when the client has no such file. Only a file of the client's folder is
        opened, so no name can lead out of it.
        """
        path = self._path_by_name(tenant_id).get(file_name)
        return None if path is None else _read(path)

    def _path_by_name(self, tenant_id: str) -> dict[str, Path]:
        folder = self._folder_by_tenant.get(tenant_id)
        if folder is None:
            return {}
        return {path.relative_to(folder).as_posix(): path for path in folder.rglob(_CODE_FILES)}


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _words(text: str) -> set[str]:
    return {word[:_WORD_START_LENGTH].lower() for word in _WORD.findall(text)}


def _lines(code: str) -> list[str]:
    return [
        line.strip()[:_LINE_MAX_CHARACTERS]
        for line in code.splitlines()
        if not line.startswith(_LINES_ABOUT_OTHER_FILES)
    ]


def _summary(code: str) -> str:
    comment = _FIRST_COMMENT_LINE.search(code)
    return "" if comment is None else comment[1]
