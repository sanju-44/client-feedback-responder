"""Regular customers pay less."""

_RATE_BY_LEVEL = {"GOLD": 500, "SILVER": 200}


def level_rate(customer_level: str) -> int:
    """The discount rate for this customer. An unknown level gets none."""
    return _RATE_BY_LEVEL.get(customer_level, 0)
