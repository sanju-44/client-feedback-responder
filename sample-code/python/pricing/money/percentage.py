"""Percentages of an amount. A rate is in hundredths of a percent: 1900 is 19 %."""

_WHOLE = 10_000


def share_of(amount_cents: int, rate: int) -> int:
    """The rate's part of the amount. Half a cent is rounded up."""
    return (amount_cents * rate + _WHOLE // 2) // _WHOLE
