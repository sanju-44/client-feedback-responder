"""Tax on an order."""

from pricing.money.percentage import share_of
from pricing.tax.tax_rates import tax_rates_of


def tax_on(country: str, standard_cents: int, reduced_cents: int, delivery_cents: int) -> int:
    """The tax on the goods and the delivery, which always has the standard rate.

    Each rate is rounded once, on its sum. Rounding every line would add up to other cents.
    """
    rates = tax_rates_of(country)
    return share_of(standard_cents + delivery_cents, rates.standard) + share_of(
        reduced_cents, rates.reduced
    )
