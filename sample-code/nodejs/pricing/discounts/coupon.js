/** One coupon, and whether an order may use it. */

import { shareOf } from '../money/percentage.js';

/** Takes off a rate or a fixed amount, or makes the delivery free. */
export class Coupon {
  constructor(code, firstDay, lastDay, options = {}) {
    this.code = code;
    this.firstDay = firstDay;
    this.lastDay = lastDay;
    this.minimumGoodsCents = options.minimumGoodsCents ?? 0;
    this.rate = options.rate ?? 0;
    this.amountCents = options.amountCents ?? 0;
    this.hasFreeDelivery = options.hasFreeDelivery ?? false;
  }

  /** Why this order cannot use the coupon, or null. The last day still counts. */
  problemWith(goodsCents, orderedOn) {
    // Days such as 2027-04-10 sort like the dates they stand for.
    if (orderedOn < this.firstDay || orderedOn > this.lastDay) {
      return 'COUPON_NOT_VALID_TODAY';
    }
    if (goodsCents < this.minimumGoodsCents) {
      return 'COUPON_MINIMUM_NOT_REACHED';
    }
    return null;
  }

  /** What it takes off, never more than the goods cost. */
  valueFor(goodsCents) {
    return Math.min(shareOf(goodsCents, this.rate) + this.amountCents, goodsCents);
  }
}
