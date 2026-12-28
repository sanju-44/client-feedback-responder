/** Percentages of an amount. A rate is in hundredths of a percent: 1900 is 19 %. */

const WHOLE = 10_000;

/** The rate's part of the amount. Half a cent is rounded up. */
export function shareOf(amountCents, rate) {
  return Math.floor((amountCents * rate + WHOLE / 2) / WHOLE);
}
