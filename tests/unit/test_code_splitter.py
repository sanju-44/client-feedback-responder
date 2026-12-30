import pytest

from support_tools.clients.code_splitter import shorten_code, split_code, split_long

FIELDS = "/** Prices. */\nclass Prices {\n  static final int MOST = 9;\n}"
TAX = '/** The tax. */\n  int tax() {\n    return "}".length();\n  }'
FEE = "// The delivery fee.\n  // Free from 100.\n  int fee() { return 5; }"
CODE = f"""package shop;

import shop.model.Order;

/** Prices. */
class Prices {{
  static final int MOST = 9;

  {TAX}

  {FEE}
}}
"""


def test_code_is_split_into_its_methods_with_their_comments() -> None:
    assert split_code(CODE, ".java") == [FIELDS, TAX, FEE]


@pytest.mark.parametrize(
    ("code", "method_count"),
    [
        ("class A { A() {} void a() {} class B { void b() {} } }", 3),
        ("interface A { int a(); default int b() { return 1; } }", 2),
        ("enum A { X; int a() { return 1; } }", 1),
        ("record A(int x) { A { check(x); } int a() { return x; } }", 2),
        ("class A { Runnable r = new Runnable() { public void run() {} }; }", 0),
        ("class A { void a() { broken( } void b() {} }", 1),
        ("this is no Java", 0),
    ],
)
def test_java_methods_are_found_in_every_kind_of_type(code: str, method_count: int) -> None:
    around, *methods = split_code(code, ".java")

    assert len(methods) >= method_count
    assert sum(map(len, methods)) + len(around) <= len(code)


def test_code_keeps_its_letters() -> None:
    code = 'class Ä { String ü() { return "€"; } }'

    assert split_code(code, ".java")[1] == 'String ü() { return "€"; }'


def test_very_deep_code_is_split() -> None:
    sum_of_many = " + ".join(["1"] * 5000)

    code = f"class A {{ int x = {sum_of_many}; int a() {{ return 1; }} }}"

    assert len(split_code(code, ".java")) == 2


PYTHON_CODE = '''"""Prices."""

from decimal import (
    Decimal,
)
import shop.model

MOST = 9  # pieces


# The tax.
@cache
def tax() -> int:
    """In cents."""
    return 1


@dataclass
class Prices:
    """All prices."""

    most: int = 9

    @property
    def fee(self) -> int:
        return 5

    # Free from 100.
    async def total(self) -> int:
        return 6
'''


def test_python_code_is_split_into_its_functions_with_their_decorators() -> None:
    assert split_code(PYTHON_CODE, ".py") == [
        '"""Prices."""\nMOST = 9  # pieces\n@dataclass\nclass Prices:\n    """All prices."""\n'
        "    most: int = 9",
        '# The tax.\n@cache\ndef tax() -> int:\n    """In cents."""\n    return 1',
        "@property\n    def fee(self) -> int:\n        return 5",
        "# Free from 100.\n    async def total(self) -> int:\n        return 6",
    ]


@pytest.mark.parametrize("suffix", [".js", ".mjs", ".cjs", ".jsx"])
@pytest.mark.parametrize(
    "function",
    [
        "function fee() { return 5; }",
        "export function fee() { return 5; }",
        "export default async function () { return 5; }",
        "function* fee() { yield 5; }",
        "const fee = (order) => 5;",
        "export const fee = function () { return 5; };",
        "exports.fee = function () { return 5; };",
    ],
)
def test_every_way_to_write_a_javascript_function_is_found(function: str, suffix: str) -> None:
    code = f"const MOST = 9; // pieces\n\n/** The fee. */\n{function}\n"

    assert split_code(code, suffix) == ["const MOST = 9; // pieces", f"/** The fee. */\n{function}"]


@pytest.mark.parametrize(
    "code",
    [
        "export class Fee { most = 9; constructor() { } of = () => 5; }",
        "module.exports = class { constructor() { } of = () => 5; };",
        "module.exports = { constructor() { }, of: () => 5 };",
    ],
)
def test_javascript_methods_are_found_in_classes_and_objects(code: str) -> None:
    _, constructor, method = split_code(code, ".js")

    assert constructor == "constructor() { }"
    assert method.startswith("of")


@pytest.mark.parametrize(
    "code",
    [
        "const NAMES = new Map(items.map((item) => item.name));",
        "const server = require('http').createServer((asked, answer) => answer.end());",
        "router.get('/orders', (asked, answer) => answer.send(orders));",
    ],
)
def test_function_inside_a_call_stays_where_it_is(code: str) -> None:
    assert split_code(code, ".js") == [code]


def test_lines_about_other_files_are_left_out() -> None:
    code = (
        "import { a } from './a.js';\nexport { b } from './b.js';\nconst c = require('./c');\n"
        "const MOST = 9;\n"
    )

    assert split_code(code, ".js") == ["const MOST = 9;"]


@pytest.mark.parametrize(
    ("suffix", "code"),
    [
        (".java", ""),
        (".java", "/** Prices. */\npackage shop;"),
        (".py", "# Prices\n"),
        (".py", '"""Tax on goods."""\n\nfrom shop.tax import rates\n'),
        (".js", "'use strict';\nexport * from './tax.js';\n"),
    ],
)
def test_file_without_code_of_its_own_has_no_chunks(suffix: str, code: str) -> None:
    assert split_code(code, suffix) == []
    assert len(shorten_code(code * 20, suffix, set(), 30)) <= 30


@pytest.mark.parametrize(
    ("suffix", "code"),
    [
        (".py", "def a(:\n    broken(\n\ndef b():\n    return 1\n"),
        (".js", "class A { a() { broken( } }\nfunction b() { return 1; }\n"),
    ],
)
def test_broken_code_is_still_split(suffix: str, code: str) -> None:
    assert split_code(code, suffix)[-1] in code
    assert "return 1" in split_code(code, suffix)[-1]
    assert "broken" not in split_code(code, suffix)[-1]


@pytest.mark.parametrize(
    ("code", "pieces"),
    [
        ("", [""]),
        ("ab\ncd\n", ["ab\ncd\n"]),
        ("ab\ncd\ne", ["ab\ncd\n", "e"]),
        ("ab\na longer line\ncd", ["ab\n", "a longer line\n", "cd"]),
    ],
)
def test_long_code_is_split_between_its_lines(code: str, pieces: list[str]) -> None:
    assert split_long(code, max_characters=6) == pieces


def test_code_exactly_at_the_limit_is_whole() -> None:
    assert shorten_code(CODE, ".java", {"deliv"}, len(CODE)) == CODE


def test_longer_code_shows_its_fields_and_the_methods_about_the_words() -> None:
    assert shorten_code(CODE, ".java", {"deliv"}, len(CODE) - 1) == f"{FIELDS}\n\n{TAX}\n\n{FEE}"
    room_for_one = len(f"{FIELDS}\n\n{FEE}")
    assert shorten_code(CODE, ".java", {"deliv"}, room_for_one) == f"{FIELDS}\n\n{FEE}"
    assert TAX in shorten_code(CODE, ".java", {"tax"}, room_for_one + 20)


@pytest.mark.parametrize(
    ("suffix", "fields", "tax", "fee"),
    [
        (".py", "MOST = 9", "def tax():\n    return 1", "def fee():\n    return 5"),
        (".js", "const MOST = 9;", "const tax = () => 1;", "function fee() { return 5; }"),
    ],
)
def test_longer_code_of_every_language_shows_the_functions_about_the_words(
    suffix: str, fields: str, tax: str, fee: str
) -> None:
    code = f"{fields}\n\n\n{tax}\n\n\n{fee}\n"
    room_for_one = len(f"{fields}\n\n{fee}")

    assert shorten_code(code, suffix, {"fee"}, room_for_one) == f"{fields}\n\n{fee}"


def test_cut_code_ends_with_a_sign() -> None:
    code = "class A { void a() { " + "b(); " * 100 + "} }"

    assert shorten_code(code, ".java", set(), 100).endswith("b(); b();…")


@pytest.mark.parametrize("max_characters", [1, 2, 3, 50, 120, 200])
def test_shortened_code_is_never_longer_than_the_limit(max_characters: int) -> None:
    many_fields = "class A {" + "int x; " * 100 + "void a() {" + "b(); " * 100 + "} }"

    assert len(shorten_code(many_fields, ".java", set(), max_characters)) <= max_characters
    assert len(shorten_code(CODE, ".java", {"tax"}, max_characters)) <= max_characters
