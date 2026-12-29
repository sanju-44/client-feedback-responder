import pytest

from support_tools.clients.java_code import shorten_code, split_code, split_long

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
    assert split_code(CODE) == [FIELDS, TAX, FEE]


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
        ("", 0),
    ],
)
def test_methods_are_found_in_every_kind_of_type(code: str, method_count: int) -> None:
    around, *methods = split_code(code)

    assert len(methods) >= method_count
    assert sum(map(len, methods)) + len(around) <= len(code)


def test_code_keeps_its_letters() -> None:
    assert split_code('class Ä { String ü() { return "€"; } }')[1] == 'String ü() { return "€"; }'


def test_very_deep_code_is_split() -> None:
    sum_of_many = " + ".join(["1"] * 5000)

    assert len(split_code(f"class A {{ int x = {sum_of_many}; int a() {{ return 1; }} }}")) == 2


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
    assert shorten_code(CODE, {"deliv"}, len(CODE)) == CODE


def test_longer_code_shows_its_fields_and_the_methods_about_the_words() -> None:
    assert shorten_code(CODE, {"deliv"}, len(CODE) - 1) == f"{FIELDS}\n\n{TAX}\n\n{FEE}"
    room_for_one = len(f"{FIELDS}\n\n{FEE}")
    assert shorten_code(CODE, {"deliv"}, room_for_one) == f"{FIELDS}\n\n{FEE}"
    assert TAX in shorten_code(CODE, {"tax"}, room_for_one + 20)


def test_cut_code_ends_with_a_sign() -> None:
    code = "class A { void a() { " + "b(); " * 100 + "} }"

    assert shorten_code(code, set(), 100).endswith("b(); b();…")


@pytest.mark.parametrize("max_characters", [1, 2, 3, 50, 120, 200])
def test_shortened_code_is_never_longer_than_the_limit(max_characters: int) -> None:
    many_fields = "class A {" + "int x; " * 100 + "void a() {" + "b(); " * 100 + "} }"

    assert len(shorten_code(many_fields, set(), max_characters)) <= max_characters
    assert len(shorten_code(CODE, {"tax"}, max_characters)) <= max_characters
