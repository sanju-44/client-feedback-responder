package pricing.discounts;

import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.function.Function;
import java.util.stream.Collectors;

/** The coupons that exist, and the use of one for an order. */
public final class CouponBook {
  private static final LocalDate YEAR_START = LocalDate.of(2027, 1, 1);
  private static final LocalDate YEAR_END = LocalDate.of(2027, 12, 31);
  private static final List<Coupon> COUPONS =
      List.of(
          new Coupon("WELCOME10", YEAR_START, YEAR_END, 0, 1000, 0, false),
          new Coupon(
              "SPRING5", LocalDate.of(2027, 3, 1), LocalDate.of(2027, 5, 31), 4000, 0, 500, false),
          new Coupon("FREESHIP", YEAR_START, YEAR_END, 2500, 0, 0, true));
  private static final Map<String, Coupon> COUPON_BY_CODE =
      COUPONS.stream().collect(Collectors.toMap(Coupon::code, Function.identity()));

  private CouponBook() {}

  /** Uses the coupon if the order may. If not, the order is priced without it, with a note. */
  public static CouponUse useCoupon(String code, long goodsCents, LocalDate orderedOn) {
    if (code == null) {
      return CouponUse.none();
    }
    Coupon coupon = COUPON_BY_CODE.get(code);
    if (coupon == null) {
      return CouponUse.refused("COUPON_UNKNOWN");
    }
    Optional<String> problem = coupon.problemWith(goodsCents, orderedOn);
    if (problem.isPresent()) {
      return CouponUse.refused(problem.get());
    }
    return new CouponUse(coupon.valueFor(goodsCents), coupon.hasFreeDelivery(), null);
  }
}
