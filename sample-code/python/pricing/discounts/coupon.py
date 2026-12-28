"""One coupon, and whether an order may use it."""

from dataclasses import dataclass
from datetime import date

from pricing.money.percentage import share_of


@dataclass(frozen=True)
class Coupon:
    """Takes off a rate or a fixed amount, or makes the delivery free."""

    code: str
    first_day: date
    last_day: date
    minimum_goods_cents: int = 0
    rate: int = 0
    amount_cents: int = 0
    has_free_delivery: bool = False

    def problem_with(self, goods_cents: int, ordered_on: date) -> str | None:
        """Why this order cannot use the coupon. The last day still counts."""
        if not self.first_day <= ordered_on <= self.last_day:
            return "COUPON_NOT_VALID_TODAY"
        if goods_cents < self.minimum_goods_cents:
            return "COUPON_MINIMUM_NOT_REACHED"
        return None

    def value_for(self, goods_cents: int) -> int:
        """What it takes off, never more than the goods cost."""
        return min(share_of(goods_cents, self.rate) + self.amount_cents, goods_cents)
