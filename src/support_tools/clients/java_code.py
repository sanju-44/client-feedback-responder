"""Splits Java code into its methods, and finds those that share words with a search."""

import math
import re
from collections import Counter
from collections.abc import Collection, Iterable, Iterator, Mapping

import tree_sitter_java
from tree_sitter import Language, Node, Parser

_JAVA = Language(tree_sitter_java.language())
_METHODS = {"method_declaration", "constructor_declaration", "compact_constructor_declaration"}
_COMMENTS = {"block_comment", "line_comment"}
# Where methods are found. "ERROR" is a place that breaks Java's rules: what is inside still counts.
_AROUND_METHODS = {
    "annotation_type_body",
    "annotation_type_declaration",
    "class_body",
    "class_declaration",
    "enum_body",
    "enum_body_declarations",
    "enum_declaration",
    "ERROR",
    "interface_body",
    "interface_declaration",
    "record_declaration",
}

# A name such as `priceDelivery` or `MAX_QUANTITY` counts as its words.
_WORD = re.compile(r"[A-Z]?[a-z]{2,}|[A-Z]{3,}(?![a-z])")
# Only the start of a word counts, so that "refused" finds "refuses".
_WORD_START_LENGTH = 5
# These lines name other files, and say nothing about their own.
_LINES_ABOUT_OTHER_FILES = re.compile(r"^(?:import|package) .*\n?", re.MULTILINE)
_BLANK_LINES = re.compile(r"\n\s*\n")
_GAP = "\n\n"


def split_code(code: str) -> list[str]:
    """What is around the methods, such as fields, then each method with the comment above it."""
    source = code.encode()
    around, methods, position = b"", [], 0
    for start, end in _method_places(Parser(_JAVA).parse(source).root_node):
        around += source[position:start]
        methods.append(source[start:end].decode())
        position = end
    around += source[position:]
    return [
        _BLANK_LINES.sub("\n", _LINES_ABOUT_OTHER_FILES.sub("", around.decode())).strip(),
        *methods,
    ]


def split_long(code: str, max_characters: int) -> list[str]:
    """The code in pieces of whole lines, each at most that long. A longer line stays as it is."""
    pieces, piece = [], ""
    for line in code.splitlines(keepends=True):
        if piece and len(piece) + len(line) > max_characters:
            pieces.append(piece)
            piece = ""
        piece += line
    return [*pieces, piece]


def words_in(text: str) -> set[str]:
    """The start of each word, in lower case."""
    return {word[:_WORD_START_LENGTH].lower() for word in _WORD.findall(text)}


def weigh_words(count_by_word: Mapping[str, int], total: int) -> dict[str, float]:
    """How much each word tells: a word that is in few of the `total` texts tells more."""
    return {word: math.log(1 + total / count) for word, count in count_by_word.items()}


def shorten_code(code: str, words: Collection[str], max_characters: int) -> str:
    """The code. When it is longer than that: what is around its methods, in at most half of the
    space, and the methods that share the most telling words, in their order.
    """
    if len(code) <= max_characters:
        return code
    around, *methods = split_code(code)
    words_by_method = [words_in(method) for method in methods]
    weight_by_word = weigh_words(_count(words_by_method, words), len(methods))
    likeliest = sorted(
        range(len(methods)),
        key=lambda n: -sum(weight_by_word.get(word, 0) for word in words_by_method[n]),
    )
    shown_around = _cut(around, max_characters // 2)
    free_characters = max_characters - len(shown_around)
    shown_by_number: dict[int, str] = {}
    for number in likeliest:
        free_characters -= len(_GAP)
        if free_characters <= 0:
            break
        shown_by_number[number] = _cut(methods[number], free_characters)
        free_characters -= len(shown_by_number[number])
    return _GAP.join([shown_around, *(text for _, text in sorted(shown_by_number.items()))])


def _cut(code: str, max_characters: int) -> str:
    if len(code) <= max_characters:
        return code
    return f"{code[: max_characters - 1]}…" if max_characters > 0 else ""


def _count(words_by_method: Iterable[set[str]], words: Collection[str]) -> Counter[str]:
    return Counter(word for found in words_by_method for word in found.intersection(words))


def _method_places(node: Node) -> Iterator[tuple[int, int]]:
    """Where each method starts and ends, in bytes, its comment included."""
    comment_start = None
    for child in node.children:
        if child.type in _COMMENTS:
            comment_start = child.start_byte if comment_start is None else comment_start
            continue
        if child.type in _METHODS:
            yield child.start_byte if comment_start is None else comment_start, child.end_byte
        elif child.type in _AROUND_METHODS:
            yield from _method_places(child)
        comment_start = None
