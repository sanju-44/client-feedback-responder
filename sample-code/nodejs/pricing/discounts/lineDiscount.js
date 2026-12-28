/** The discount on one line of an order. */

import { shareOf } from '../money/percentage.js';
import { levelRate } from './customerLevel.js';
import { quantityRate } from './quantityDiscount.js';

/** The price of a line after its discount. Only the larger of the two discounts counts. */
export function discounted(listCents, quantity, customerLevel) {
  const rate = Math.max(quantityRate(quantity), levelRate(customerLevel));
  return listCents - shareOf(listCents, rate);
}
