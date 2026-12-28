/** Regular customers pay less. */

const RATE_BY_LEVEL = new Map([
  ['GOLD', 500],
  ['SILVER', 200],
]);

/** The discount rate for this customer. An unknown level gets none. */
export function levelRate(customerLevel) {
  return RATE_BY_LEVEL.get(customerLevel) ?? 0;
}
