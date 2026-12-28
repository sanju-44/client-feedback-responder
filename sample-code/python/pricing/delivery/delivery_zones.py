"""Where a country is, as seen from the warehouse in Germany."""

_ZONE_BY_COUNTRY = {
    "DE": "HOME",
    "AT": "NEAR",
    "FR": "NEAR",
    "NL": "NEAR",
    "IN": "FAR",
    "US": "FAR",
}


def zone_of(country: str) -> str | None:
    """The delivery zone, or None when nothing is sent to this country."""
    return _ZONE_BY_COUNTRY.get(country)
