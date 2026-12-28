import re
from pathlib import Path

import pytest
from pydantic import BaseModel, ValidationError

from group_support_bot.shared.log_events import scrub_error, scrub_stack

SOURCE_FOLDER = Path(__file__).parents[2] / "src"

# A log call whose event is a bare string, such as logger.info("something.happened").
BARE_EVENT_NAME = re.compile(
    r"\.(?:debug|info|warning|error|exception|critical)\(\s*f?[\"']([^\"']*)[\"']"
)


class Order(BaseModel):
    order_count: int


def test_source_code_logs_only_through_log_event_constants() -> None:
    bare_names_by_file = {
        str(path.relative_to(SOURCE_FOLDER)): BARE_EVENT_NAME.findall(
            path.read_text(encoding="utf-8")
        )
        for path in SOURCE_FOLDER.rglob("*.py")
    }

    assert {file: names for file, names in bare_names_by_file.items() if names} == {}


def test_log_call_with_a_bare_event_name_is_caught() -> None:
    assert BARE_EVENT_NAME.findall('logger.info("made.up", count=1)') == ["made.up"]


def test_scrub_error_keeps_field_and_type_but_not_the_value() -> None:
    with pytest.raises(ValidationError) as raised:
        Order.model_validate({"order_count": "a private value"})

    assert scrub_error(raised.value) == "ValidationError(order_count: int_parsing)"


def test_scrub_stack_names_the_function_but_not_the_message() -> None:
    def read_private_value() -> None:
        raise ValueError("a private value")

    with pytest.raises(ValueError, match="a private value") as raised:
        read_private_value()

    stack = " ".join(scrub_stack(raised.value))
    assert "read_private_value" in stack
    assert "a private value" not in stack
