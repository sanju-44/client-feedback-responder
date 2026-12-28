package pricing.validation;

import pricing.catalog.ProductCatalog;
import pricing.delivery.DeliveryZones;
import pricing.model.Order;
import pricing.model.OrderItem;

/** Refuses orders that cannot be priced. */
public final class OrderValidator {
  private static final int MAX_QUANTITY = 999;

  private OrderValidator() {}

  /** Throws a RefusedOrderException with the first problem found. */
  public static void checkOrder(Order order) {
    if (order.items().isEmpty()) {
      throw new RefusedOrderException("EMPTY_ORDER");
    }
    if (DeliveryZones.zoneOf(order.country()).isEmpty()) {
      throw new RefusedOrderException("UNKNOWN_COUNTRY");
    }
    for (OrderItem item : order.items()) {
      if (ProductCatalog.findProduct(item.productId()).isEmpty()) {
        throw new RefusedOrderException("UNKNOWN_PRODUCT");
      }
      if (item.quantity() < 1 || item.quantity() > MAX_QUANTITY) {
        throw new RefusedOrderException("INVALID_QUANTITY");
      }
    }
  }
}
