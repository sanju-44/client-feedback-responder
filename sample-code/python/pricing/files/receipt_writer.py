"""Writes a receipt as text."""

from pricing.model.receipt import Receipt

_WIDTH = 24


def format_cents(cents: int) -> str:
    """1234 as 12.34."""
    return f"{cents // 100}.{cents % 100:02d}"


def write_receipt(receipt: Receipt) -> str:
    """One row per amount. Rows that change nothing are left out."""
    rows = [f"Order {receipt.order_id}"]
    for line in receipt.lines:
        rows.append(_row(f"{line.quantity} x {line.product_name}", line.list_cents))
        if line.net_cents < line.list_cents:
            rows.append(_row("  discount", line.net_cents - line.list_cents))
    if receipt.coupon_cents:
        rows.append(_row("Coupon", -receipt.coupon_cents))
    if receipt.coupon_note is not None:
        rows.append(f"  {receipt.coupon_note}")
    rows.append(_row("Delivery", receipt.delivery_cents))
    rows.append(_row("Tax", receipt.tax_cents))
    rows.append(_row("Total", receipt.total_cents))
    return "\n".join(rows)


def _row(name: str, cents: int) -> str:
    amount = f"-{format_cents(-cents)}" if cents < 0 else format_cents(cents)
    return f"  {name:<{_WIDTH}}{amount:>10}"
