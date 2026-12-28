"""Reads orders from a text file, one per line. The file's first lines explain its columns."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from pricing.model.order import Order, OrderItem

_NO_COUPON = "-"


@dataclass(frozen=True)
class OrderCase:
    """An order, and the total or the refusal that every program must come to."""

    order: Order
    expected: str


def read_order_cases(path: Path) -> list[OrderCase]:
    """All orders of the file."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [_read_line(line) for line in lines if line.strip() and not line.startswith("#")]


def _read_line(line: str) -> OrderCase:
    order_id, day, country, level, coupon, items, expected = (
        column.strip() for column in line.split("|")
    )
    order = Order(
        order_id=order_id,
        ordered_on=date.fromisoformat(day),
        country=country,
        customer_level=level,
        coupon_code=None if coupon == _NO_COUPON else coupon,
        items=tuple(_read_item(item) for item in items.split(",") if item.strip()),
    )
    return OrderCase(order, expected)


def _read_item(text: str) -> OrderItem:
    product_id, quantity = text.strip().split(" x")
    return OrderItem(product_id, int(quantity))
