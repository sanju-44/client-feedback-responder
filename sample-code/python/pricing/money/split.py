"""Splits an amount over several parts without losing a cent."""

from collections.abc import Sequence


def split_by_size(amount_cents: int, sizes: Sequence[int]) -> list[int]:
    """Each part gets its share by size, rounded down. The cents left over go to the first parts."""
    total = sum(sizes)
    if total == 0:
        return [0] * len(sizes)
    parts = [amount_cents * size // total for size in sizes]
    left_over = amount_cents - sum(parts)
    return [part + 1 if index < left_over else part for index, part in enumerate(parts)]
