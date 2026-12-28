"""Made-up tax rates by country, in hundredths of a percent."""

from dataclasses import dataclass


@dataclass(frozen=True)
class TaxRates:
    standard: int
    reduced: int


_RATES_BY_COUNTRY = {
    "DE": TaxRates(standard=1900, reduced=700),
    "AT": TaxRates(standard=2000, reduced=1000),
    "FR": TaxRates(standard=2000, reduced=550),
    "NL": TaxRates(standard=2100, reduced=900),
}
_NO_TAX = TaxRates(standard=0, reduced=0)


def tax_rates_of(country: str) -> TaxRates:
    """The rates of a country. Goods that leave the tax area have no tax."""
    return _RATES_BY_COUNTRY.get(country, _NO_TAX)
