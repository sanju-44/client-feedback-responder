"""Splits code into its methods, and finds those that share words with a search."""

import math
import re
from collections import Counter
from collections.abc import Collection, Iterable, Iterator, Mapping

import tree_sitter_java
import tree_sitter_javascript
import tree_sitter_python
from tree_sitter import Language, Node, Parser

_JAVASCRIPT = Language(tree_sitter_javascript.language())
LANGUAGE_BY_SUFFIX = {
    ".java": Language(tree_sitter_java.language()),
    ".py": Language(tree_sitter_python.language()),
    ".js": _JAVASCRIPT,
    ".mjs": _JAVASCRIPT,
    ".cjs": _JAVASCRIPT,
    ".jsx": _JAVASCRIPT,
}

# What the grammars call the parts of the code. No name means something else in another language, so
# one set does for all of them.
_METHODS = {
    # Java
    "method_declaration",
    "constructor_declaration",
    "compact_constructor_declaration",
    # Python
    "function_definition",
    # JavaScript
    "arrow_function",
    "function_declaration",
    "function_expression",
    "generator_function",
    "generator_function_declaration",
    "method_definition",
}
_COMMENTS = {"block_comment", "comment", "line_comment"}
# These name other files, and say nothing about their own.
_IMPORTS = {
    "future_import_statement",
    "import_declaration",
    "import_from_statement",
    "import_statement",
    "package_declaration",
}
# What stands before a method and belongs to it, such as `@decorator`, `export` or `const name =`.
# The method is the last part of it.
_BEFORE_METHODS = {
    "assignment_expression",
    "decorated_definition",
    "export_statement",
    "expression_statement",
    "field_definition",
    "lexical_declaration",
    "pair",
    "variable_declaration",
    "variable_declarator",
}
# Where methods are found. "ERROR" is a place that breaks the language's rules: what is inside still
# counts.
_AROUND_METHODS = {
    "ERROR",
    # Java
    "annotation_type_body",
    "annotation_type_declaration",
    "enum_body",
    "enum_body_declarations",
    "enum_declaration",
    "interface_body",
    "interface_declaration",
    "record_declaration",
    # Java and JavaScript
    "class_body",
    "class_declaration",
    # Python
    "block",
    "class_definition",
    # JavaScript
    "class",
    "object",
}

# A name such as `priceDelivery` or `MAX_QUANTITY` counts as its words.
_WORD = re.compile(r"[A-Z]?[a-z]{2,}|[A-Z]{3,}(?![a-z])")
# Only the start of a word counts, so that "refused" finds "refuses".
_WORD_START_LENGTH = 5
_BLANK_LINES = re.compile(r"\n\s*\n")
_GAP = "\n\n"


def split_code(code: str, suffix: str) -> list[str]:
    """What is around the methods, such as fields, then each method with the comment above it. The
    suffix of the file tells the language. Nothing when the file has no code of its own.
    """
    source = code.encode()
    root = Parser(LANGUAGE_BY_SUFFIX[suffix]).parse(source).root_node
    if not any(_is_own_code(node) for node in root.children):
        return []
    around, methods, position = b"", [], 0
    for start, end, is_method in _places(root):
        around += source[position:start]
        if is_method:
            methods.append(source[start:end].decode())
        position = end
    around += source[position:]
    return [_BLANK_LINES.sub("\n", around.decode()).strip(), *methods]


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


def shorten_code(code: str, suffix: str, words: Collection[str], max_characters: int) -> str:
    """The code. When it is longer than that: what is around its methods, in at most half of the
    space, and the methods that share the most telling words, in their order.
    """
    if len(code) <= max_characters:
        return code
    around, *methods = split_code(code, suffix) or [code]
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


def _places(node: Node) -> Iterator[tuple[int, int, bool]]:
    """Where each import and each method starts and ends, in bytes, and whether it is a method. The
    comment above a method belongs to it.
    """
    comment_start, last_row = None, -1
    for child in node.children:
        inner = _without_start(child)
        if child.type in _COMMENTS:
            # A comment behind something on the same line is about that.
            if comment_start is None and child.start_point.row != last_row:
                comment_start = child.start_byte
        else:
            if _is_import(child):
                yield child.start_byte, child.end_byte, False
            elif inner.type in _METHODS:
                start = child.start_byte if comment_start is None else comment_start
                yield start, child.end_byte, True
            elif inner.type in _AROUND_METHODS:
                yield from _places(inner)
            comment_start = None
        last_row = child.end_point.row


def _without_start(node: Node) -> Node:
    while node.type in _BEFORE_METHODS and node.named_children:
        node = node.named_children[-1]
    return node


def _is_import(node: Node) -> bool:
    """Also `export … from "file"` and `const name = require("file")` in JavaScript."""
    if node.type in _IMPORTS or node.child_by_field_name("source") is not None:
        return True
    called = _without_start(node).child_by_field_name("function")
    return called is not None and called.text == b"require"


def _is_own_code(node: Node) -> bool:
    """Not a comment, an import, or a text on its own, such as what a Python file says it is for."""
    is_text = node.type == "expression_statement" and [
        part.type for part in node.named_children
    ] == ["string"]
    return not (is_text or node.type in _COMMENTS or _is_import(node))
