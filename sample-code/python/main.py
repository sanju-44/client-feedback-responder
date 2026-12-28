"""Prices every order of a file. Fails when a total is not as expected."""

import sys
from pathlib import Path

from pricing.files.order_file import read_order_cases
from pricing.files.receipt_writer import format_cents, write_receipt
from pricing.service.pricing_service import price_order
from pricing.validation.refused_order_error import RefusedOrderError


def main(orders_path: Path) -> int:
    """Writes all receipts and returns the exit code."""
    wrong_count = 0
    for case in read_order_cases(orders_path):
        try:
            receipt = price_order(case.order)
            text, outcome = write_receipt(receipt), format_cents(receipt.total_cents)
        except RefusedOrderError as error:
            text, outcome = f"Order {case.order.order_id}\n  refused: {error.reason}", error.reason
        if outcome != case.expected:
            wrong_count += 1
            text += f"\n  WRONG: expected {case.expected}"
        sys.stdout.write(f"{text}\n\n")
    sys.stdout.write(f"{wrong_count} wrong\n")
    return 1 if wrong_count else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
