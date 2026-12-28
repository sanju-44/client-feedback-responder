"""The delivery fee, by weight and distance."""

# Up to this weight in grams, this fee in cents. The lightest comes first.
_FEES_BY_ZONE = {
    "HOME": ((1_000, 490), (5_000, 790), (20_000, 1490)),
    "NEAR": ((1_000, 990), (5_000, 1490), (20_000, 2990)),
    "FAR": ((1_000, 1990), (5_000, 3990), (20_000, 7990)),
}
# From this value of the goods on, after all discounts, the delivery is free. Never for FAR.
_FREE_FROM_CENTS_BY_ZONE = {"HOME": 5_000, "NEAR": 10_000}


def delivery_fee(zone: str, weight_grams: int, goods_cents: int) -> int | None:
    """The fee, or None when the order is too heavy to be sent."""
    fee = next((fee for limit, fee in _FEES_BY_ZONE[zone] if weight_grams <= limit), None)
    if fee is None:
        return None
    free_from = _FREE_FROM_CENTS_BY_ZONE.get(zone)
    return 0 if free_from is not None and goods_cents >= free_from else fee
