/** The coupons that exist, and the use of one for an order. */

import { Coupon } from './coupon.js';

const COUPONS = [
  new Coupon('WELCOME10', '2027-01-01', '2027-12-31', { rate: 1000 }),
  new Coupon('SPRING5', '2027-03-01', '2027-05-31', { minimumGoodsCents: 4000, amountCents: 500 }),
  new Coupon('FREESHIP', '2027-01-01', '2027-12-31', {
    minimumGoodsCents: 2500,
    hasFreeDelivery: true,
  }),
];
const COUPON_BY_CODE = new Map(COUPONS.map((coupon) => [coupon.code, coupon]));

/** What a coupon does for one order. `note` says why it does nothing. */
function couponUse({ valueCents = 0, hasFreeDelivery = false, note = null } = {}) {
  return Object.freeze({ valueCents, hasFreeDelivery, note });
}

/** Uses the coupon if the order may. If not, the order is priced without it, with a note. */
export function useCoupon(code, goodsCents, orderedOn) {
  if (code === null) {
    return couponUse();
  }
  const coupon = COUPON_BY_CODE.get(code);
  if (coupon === undefined) {
    return couponUse({ note: 'COUPON_UNKNOWN' });
  }
  const problem = coupon.problemWith(goodsCents, orderedOn);
  if (problem !== null) {
    return couponUse({ note: problem });
  }
  return couponUse({
    valueCents: coupon.valueFor(goodsCents),
    hasFreeDelivery: coupon.hasFreeDelivery,
  });
}
