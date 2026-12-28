package pricing.tax;

import pricing.money.Percentage;

/** Tax on an order. */
public final class TaxCalculator {
  private TaxCalculator() {}

  /**
   * The tax on the goods and the delivery, which always has the standard rate.
   *
   * <p>Each rate is rounded once, on its sum. Rounding every line would add up to other cents.
   */
  public static long taxOn(
      String country, long standardCents, long reducedCents, long deliveryCents) {
    TaxRates rates = TaxRates.taxRatesOf(country);
    return Percentage.shareOf(standardCents + deliveryCents, rates.standard())
        + Percentage.shareOf(reducedCents, rates.reduced());
  }
}
