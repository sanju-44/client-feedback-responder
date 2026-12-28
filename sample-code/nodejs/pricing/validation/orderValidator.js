/** Refuses orders that cannot be priced. */

import { findProduct } from '../catalog/productCatalog.js';
import { zoneOf } from '../delivery/deliveryZones.js';
import { RefusedOrderError } from './refusedOrderError.js';

const MAX_QUANTITY = 999;

/** Throws a RefusedOrderError with the first problem found. */
export function checkOrder(order) {
  if (order.items.length === 0) {
    throw new RefusedOrderError('EMPTY_ORDER');
  }
  if (zoneOf(order.country) === null) {
    throw new RefusedOrderError('UNKNOWN_COUNTRY');
  }
  for (const item of order.items) {
    if (findProduct(item.productId) === null) {
      throw new RefusedOrderError('UNKNOWN_PRODUCT');
    }
    if (item.quantity < 1 || item.quantity > MAX_QUANTITY) {
      throw new RefusedOrderError('INVALID_QUANTITY');
    }
  }
}
