"""The coupons that exist, and the use of one for an order."""

from dataclasses import dataclass
from datetime import date

from pricing.discounts.coupon import Coupon

_COUPONS = (
    Coupon("WELCOME10", date(2027, 1, 1), date(2027, 12, 31), rate=1000),
    Coupon(
        "SPRING5",
        date(2027, 3, 1),
        date(2027, 5, 31),
        minimum_goods_cents=4000,
        amount_cents=500,
    ),
    Coupon(
        "FREESHIP",
        date(2027, 1, 1),
        date(2027, 12, 31),
        minimum_goods_cents=2500,
        has_free_delivery=True,
    ),
)
_COUPON_BY_CODE = {coupon.code: coupon for coupon in _COUPONS}


@dataclass(frozen=True)
class CouponUse:
    """What a coupon does for one order. `note` says why it does nothing."""

    value_cents: int = 0
    has_free_delivery: bool = False
    note: str | None = None


def use_coupon(code: str | None, goods_cents: int, ordered_on: date) -> CouponUse:
    """Uses the coupon if the order may. If not, the order is priced without it, with a note."""
    if code is None:
        return CouponUse()
    coupon = _COUPON_BY_CODE.get(code)
    if coupon is None:
        return CouponUse(note="COUPON_UNKNOWN")
    problem = coupon.problem_with(goods_cents, ordered_on)
    if problem is not None:
        return CouponUse(note=problem)
    return CouponUse(coupon.value_for(goods_cents), coupon.has_free_delivery)
