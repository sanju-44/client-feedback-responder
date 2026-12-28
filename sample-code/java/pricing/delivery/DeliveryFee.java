package pricing.delivery;

import java.util.List;
import java.util.Map;
import java.util.OptionalLong;

/** The delivery fee, by weight and distance. */
public final class DeliveryFee {
  private record Step(int maximumGrams, long feeCents) {}

  /** Up to this weight in grams, this fee in cents. The lightest comes first. */
  private static final Map<DeliveryZone, List<Step>> FEES_BY_ZONE =
      Map.of(
          DeliveryZone.HOME,
          List.of(new Step(1_000, 490), new Step(5_000, 790), new Step(20_000, 1490)),
          DeliveryZone.NEAR,
          List.of(new Step(1_000, 990), new Step(5_000, 1490), new Step(20_000, 2990)),
          DeliveryZone.FAR,
          List.of(new Step(1_000, 1990), new Step(5_000, 3990), new Step(20_000, 7990)));

  /** From this value of the goods on, after all discounts, the delivery is free. Never for FAR. */
  private static final Map<DeliveryZone, Long> FREE_FROM_CENTS_BY_ZONE =
      Map.of(DeliveryZone.HOME, 5_000L, DeliveryZone.NEAR, 10_000L);

  private DeliveryFee() {}

  /** The fee, or empty when the order is too heavy to be sent. */
  public static OptionalLong deliveryFee(DeliveryZone zone, long weightGrams, long goodsCents) {
    OptionalLong fee =
        FEES_BY_ZONE.get(zone).stream()
            .filter(step -> weightGrams <= step.maximumGrams())
            .mapToLong(Step::feeCents)
            .findFirst();
    Long freeFrom = FREE_FROM_CENTS_BY_ZONE.get(zone);
    if (fee.isPresent() && freeFrom != null && goodsCents >= freeFrom) {
      return OptionalLong.of(0);
    }
    return fee;
  }
}
