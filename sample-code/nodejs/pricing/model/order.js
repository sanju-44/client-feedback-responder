/** An order as the customer sends it. */

/**
 * @typedef {{productId: string, quantity: number}} OrderItem
 *
 * `couponCode` is null when the customer has no coupon. `orderedOn` is a day such as 2027-04-10.
 * @typedef {{orderId: string, orderedOn: string, country: string, customerLevel: string,
 *   couponCode: string | null, items: OrderItem[]}} Order
 */

export function createOrder({ orderId, orderedOn, country, customerLevel, couponCode, items }) {
  return Object.freeze({ orderId, orderedOn, country, customerLevel, couponCode, items });
}
