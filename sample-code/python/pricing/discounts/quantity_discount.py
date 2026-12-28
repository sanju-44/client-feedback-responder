"""The more of one product, the cheaper."""

# From this quantity on, this rate. The largest quantity comes first.
_RATE_BY_QUANTITY = ((50, 1000), (10, 500))


def quantity_rate(quantity: int) -> int:
    """The discount rate for this many pieces of one product."""
    for minimum_quantity, rate in _RATE_BY_QUANTITY:
        if quantity >= minimum_quantity:
            return rate
    return 0
