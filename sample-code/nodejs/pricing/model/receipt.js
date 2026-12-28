/** What the customer pays, and why. */

/**
 * `netCents` is what is left of `listCents` after the line's discount.
 * @typedef {{productName: string, quantity: number, listCents: number, netCents: number}} ReceiptLine
 *
 * All amounts are in cents. `couponNote` says why a coupon was not used.
 * @typedef {{orderId: string, lines: ReceiptLine[], couponCents: number, couponNote: string | null,
 *   deliveryCents: number, taxCents: number, totalCents: number}} Receipt
 */

export function createReceiptLine({ productName, quantity, listCents, netCents }) {
  return Object.freeze({ productName, quantity, listCents, netCents });
}

export function createReceipt(receipt) {
  return Object.freeze({ ...receipt });
}
