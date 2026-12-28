package pricing.discounts;

import java.util.List;

/** The more of one product, the cheaper. */
final class QuantityDiscount {
  private record Step(int minimumQuantity, int rate) {}

  /** From this quantity on, this rate. The largest quantity comes first. */
  private static final List<Step> RATE_BY_QUANTITY = List.of(new Step(50, 1000), new Step(10, 500));

  private QuantityDiscount() {}

  /** The discount rate for this many pieces of one product. */
  static int quantityRate(int quantity) {
    for (Step step : RATE_BY_QUANTITY) {
      if (quantity >= step.minimumQuantity()) {
        return step.rate();
      }
    }
    return 0;
  }
}
