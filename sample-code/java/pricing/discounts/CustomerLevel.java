package pricing.discounts;

import java.util.Map;

/** Regular customers pay less. */
final class CustomerLevel {
  private static final Map<String, Integer> RATE_BY_LEVEL = Map.of("GOLD", 500, "SILVER", 200);

  private CustomerLevel() {}

  /** The discount rate for this customer. An unknown level gets none. */
  static int levelRate(String customerLevel) {
    return RATE_BY_LEVEL.getOrDefault(customerLevel, 0);
  }
}
