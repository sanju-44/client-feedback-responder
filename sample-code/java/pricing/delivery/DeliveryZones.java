package pricing.delivery;

import java.util.Map;
import java.util.Optional;

/** Where a country is, as seen from the warehouse in Germany. */
public final class DeliveryZones {
  private static final Map<String, DeliveryZone> ZONE_BY_COUNTRY =
      Map.of(
          "DE", DeliveryZone.HOME,
          "AT", DeliveryZone.NEAR,
          "FR", DeliveryZone.NEAR,
          "NL", DeliveryZone.NEAR,
          "IN", DeliveryZone.FAR,
          "US", DeliveryZone.FAR);

  private DeliveryZones() {}

  /** The delivery zone, or empty when nothing is sent to this country. */
  public static Optional<DeliveryZone> zoneOf(String country) {
    return Optional.ofNullable(ZONE_BY_COUNTRY.get(country));
  }
}
