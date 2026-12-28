"""Prices an order: discounts, coupon, delivery, tax, in this order."""

from pricing.catalog.product import Product
from pricing.catalog.product_catalog import find_product
from pricing.delivery.delivery_fee import delivery_fee
from pricing.delivery.delivery_zones import zone_of
from pricing.discounts.coupon_book import use_coupon
from pricing.discounts.line_discount import discounted
from pricing.model.order import Order
from pricing.model.receipt import Receipt, ReceiptLine
from pricing.money.split import split_by_size
from pricing.tax.tax_calculator import tax_on
from pricing.validation.order_validator import check_order
from pricing.validation.refused_order_error import RefusedOrderError


def price_order(order: Order) -> Receipt:
    """The receipt for an order. Raises RefusedOrderError when it cannot be priced."""
    check_order(order)
    products = [_product(item.product_id) for item in order.items]
    lines = [
        _price_line(product, item.quantity, order.customer_level)
        for product, item in zip(products, order.items, strict=True)
    ]
    goods_cents = sum(line.net_cents for line in lines)
    coupon = use_coupon(order.coupon_code, goods_cents, order.ordered_on)

    paid_goods_cents = goods_cents - coupon.value_cents
    weight_grams = sum(
        product.weight_grams * item.quantity
        for product, item in zip(products, order.items, strict=True)
    )
    delivery_cents = _delivery(
        order.country, weight_grams, paid_goods_cents, coupon.has_free_delivery
    )

    # The coupon lowers the tax too, so every line carries its part of it.
    coupon_parts = split_by_size(coupon.value_cents, [line.net_cents for line in lines])
    standard_cents = reduced_cents = 0
    for product, line, coupon_part in zip(products, lines, coupon_parts, strict=True):
        if product.has_reduced_tax:
            reduced_cents += line.net_cents - coupon_part
        else:
            standard_cents += line.net_cents - coupon_part
    tax_cents = tax_on(order.country, standard_cents, reduced_cents, delivery_cents)

    return Receipt(
        order_id=order.order_id,
        lines=tuple(lines),
        coupon_cents=coupon.value_cents,
        coupon_note=coupon.note,
        delivery_cents=delivery_cents,
        tax_cents=tax_cents,
        total_cents=paid_goods_cents + delivery_cents + tax_cents,
    )


def _product(product_id: str) -> Product:
    product = find_product(product_id)
    if product is None:
        raise RefusedOrderError("UNKNOWN_PRODUCT")
    return product


def _price_line(product: Product, quantity: int, customer_level: str) -> ReceiptLine:
    list_cents = product.price_cents * quantity
    net_cents = discounted(list_cents, quantity, customer_level)
    return ReceiptLine(product.name, quantity, list_cents, net_cents)


def _delivery(country: str, weight_grams: int, goods_cents: int, is_free: bool) -> int:
    zone = zone_of(country)
    fee = None if zone is None else delivery_fee(zone, weight_grams, goods_cents)
    if fee is None:
        raise RefusedOrderError("TOO_HEAVY")
    return 0 if is_free else fee
