/** Made-up tax rates by country, in hundredths of a percent. */

const RATES_BY_COUNTRY = new Map([
  ['DE', { standard: 1900, reduced: 700 }],
  ['AT', { standard: 2000, reduced: 1000 }],
  ['FR', { standard: 2000, reduced: 550 }],
  ['NL', { standard: 2100, reduced: 900 }],
]);
const NO_TAX = { standard: 0, reduced: 0 };

/** The rates of a country. Goods that leave the tax area have no tax. */
export function taxRatesOf(country) {
  return RATES_BY_COUNTRY.get(country) ?? NO_TAX;
}
