/** The more of one product, the cheaper. */

// From this quantity on, this rate. The largest quantity comes first.
const RATE_BY_QUANTITY = [
  [50, 1000],
  [10, 500],
];

/** The discount rate for this many pieces of one product. */
export function quantityRate(quantity) {
  for (const [minimumQuantity, rate] of RATE_BY_QUANTITY) {
    if (quantity >= minimumQuantity) {
      return rate;
    }
  }
  return 0;
}
