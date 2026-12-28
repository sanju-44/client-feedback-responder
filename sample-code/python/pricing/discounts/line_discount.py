"""The discount on one line of an order."""

from pricing.discounts.customer_level import level_rate
from pricing.discounts.quantity_discount import quantity_rate
from pricing.money.percentage import share_of


def discounted(list_cents: int, quantity: int, customer_level: str) -> int:
    """The price of a line after its discount. Only the larger of the two discounts counts."""
    rate = max(quantity_rate(quantity), level_rate(customer_level))
    return list_cents - share_of(list_cents, rate)
