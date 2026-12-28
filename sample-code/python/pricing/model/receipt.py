"""What the customer pays, and why."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ReceiptLine:
    """`net_cents` is what is left of `list_cents` after the line's discount."""

    product_name: str
    quantity: int
    list_cents: int
    net_cents: int


@dataclass(frozen=True)
class Receipt:
    """All amounts are in cents. `coupon_note` says why a coupon was not used."""

    order_id: str
    lines: tuple[ReceiptLine, ...]
    coupon_cents: int
    coupon_note: str | None
    delivery_cents: int
    tax_cents: int
    total_cents: int
