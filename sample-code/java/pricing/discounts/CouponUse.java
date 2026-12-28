package pricing.discounts;

/** What a coupon does for one order. {@code note} says why it does nothing, or is null. */
public record CouponUse(long valueCents, boolean hasFreeDelivery, String note) {
  static CouponUse none() {
    return new CouponUse(0, false, null);
  }

  static CouponUse refused(String note) {
    return new CouponUse(0, false, note);
  }
}
