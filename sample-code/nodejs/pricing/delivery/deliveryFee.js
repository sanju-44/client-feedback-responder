/** The delivery fee, by weight and distance. */

// Up to this weight in grams, this fee in cents. The lightest comes first.
const FEES_BY_ZONE = {
  HOME: [
    [1_000, 490],
    [5_000, 790],
    [20_000, 1490],
  ],
  NEAR: [
    [1_000, 990],
    [5_000, 1490],
    [20_000, 2990],
  ],
  FAR: [
    [1_000, 1990],
    [5_000, 3990],
    [20_000, 7990],
  ],
};
// From this value of the goods on, after all discounts, the delivery is free. Never for FAR.
const FREE_FROM_CENTS_BY_ZONE = { HOME: 5_000, NEAR: 10_000 };

/** The fee, or null when the order is too heavy to be sent. */
export function deliveryFee(zone, weightGrams, goodsCents) {
  const step = FEES_BY_ZONE[zone].find(([limit]) => weightGrams <= limit);
  if (step === undefined) {
    return null;
  }
  const freeFrom = FREE_FROM_CENTS_BY_ZONE[zone];
  return freeFrom !== undefined && goodsCents >= freeFrom ? 0 : step[1];
}
