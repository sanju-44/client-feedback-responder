"""An order as the customer sends it."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class OrderItem:
    product_id: str
    quantity: int


@dataclass(frozen=True)
class Order:
    """`coupon_code` is None when the customer has no coupon."""

    order_id: str
    ordered_on: date
    country: str
    customer_level: str
    coupon_code: str | None
    items: tuple[OrderItem, ...]
