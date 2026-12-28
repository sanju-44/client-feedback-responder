package pricing.tax;

import java.util.Map;

/** Made-up tax rates by country, in hundredths of a percent. */
record TaxRates(int standard, int reduced) {
  private static final Map<String, TaxRates> RATES_BY_COUNTRY =
      Map.of(
          "DE", new TaxRates(1900, 700),
          "AT", new TaxRates(2000, 1000),
          "FR", new TaxRates(2000, 550),
          "NL", new TaxRates(2100, 900));
  private static final TaxRates NO_TAX = new TaxRates(0, 0);

  /** The rates of a country. Goods that leave the tax area have no tax. */
  static TaxRates taxRatesOf(String country) {
    return RATES_BY_COUNTRY.getOrDefault(country, NO_TAX);
  }
}
