package pricing.discounts;

import java.time.LocalDate;
import java.util.Optional;
import pricing.money.Percentage;

/** One coupon. It takes off a rate or a fixed amount, or makes the delivery free. */
record Coupon(
    String code,
    LocalDate firstDay,
    LocalDate lastDay,
    long minimumGoodsCents,
    int rate,
    long amountCents,
    boolean hasFreeDelivery) {

  /** Why this order cannot use the coupon. The last day still counts. */
  Optional<String> problemWith(long goodsCents, LocalDate orderedOn) {
    if (orderedOn.isBefore(firstDay) || orderedOn.isAfter(lastDay)) {
      return Optional.of("COUPON_NOT_VALID_TODAY");
    }
    if (goodsCents < minimumGoodsCents) {
      return Optional.of("COUPON_MINIMUM_NOT_REACHED");
    }
    return Optional.empty();
  }

  /** What it takes off, never more than the goods cost. */
  long valueFor(long goodsCents) {
    return Math.min(Percentage.shareOf(goodsCents, rate) + amountCents, goodsCents);
  }
}
