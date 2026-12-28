/** Tax on an order. */

import { shareOf } from '../money/percentage.js';
import { taxRatesOf } from './taxRates.js';

/**
 * The tax on the goods and the delivery, which always has the standard rate.
 *
 * Each rate is rounded once, on its sum. Rounding every line would add up to other cents.
 */
export function taxOn(country, standardCents, reducedCents, deliveryCents) {
  const rates = taxRatesOf(country);
  return (
    shareOf(standardCents + deliveryCents, rates.standard) + shareOf(reducedCents, rates.reduced)
  );
}
