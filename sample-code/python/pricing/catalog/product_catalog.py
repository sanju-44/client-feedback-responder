"""The products that can be ordered. Prices are without tax."""

from pricing.catalog.product import Product

_PRODUCTS = (
    Product("LAMP", "Desk lamp", 3500, 1200, has_reduced_tax=False),
    Product("CHAIR", "Office chair", 14900, 11000, has_reduced_tax=False),
    Product("PEN", "Pen", 120, 20, has_reduced_tax=False),
    Product("BOOK", "Notebook", 450, 300, has_reduced_tax=True),
    Product("TEA", "Green tea", 780, 250, has_reduced_tax=True),
)
_PRODUCT_BY_ID = {product.product_id: product for product in _PRODUCTS}


def find_product(product_id: str) -> Product | None:
    """The product, or None."""
    return _PRODUCT_BY_ID.get(product_id)
