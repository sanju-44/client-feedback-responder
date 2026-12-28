"""Refuses orders that cannot be priced."""

from pricing.catalog.product_catalog import find_product
from pricing.delivery.delivery_zones import zone_of
from pricing.model.order import Order
from pricing.validation.refused_order_error import RefusedOrderError

_MAX_QUANTITY = 999


def check_order(order: Order) -> None:
    """Raises RefusedOrderError with the first problem found."""
    if not order.items:
        raise RefusedOrderError("EMPTY_ORDER")
    if zone_of(order.country) is None:
        raise RefusedOrderError("UNKNOWN_COUNTRY")
    for item in order.items:
        if find_product(item.product_id) is None:
            raise RefusedOrderError("UNKNOWN_PRODUCT")
        if not 1 <= item.quantity <= _MAX_QUANTITY:
            raise RefusedOrderError("INVALID_QUANTITY")
