"""One product."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Product:
    """`has_reduced_tax` is for food and printed goods."""

    product_id: str
    name: str
    price_cents: int
    weight_grams: int
    has_reduced_tax: bool
