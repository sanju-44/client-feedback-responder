/** Where a country is, as seen from the warehouse in Germany. */

const ZONE_BY_COUNTRY = new Map([
  ['DE', 'HOME'],
  ['AT', 'NEAR'],
  ['FR', 'NEAR'],
  ['NL', 'NEAR'],
  ['IN', 'FAR'],
  ['US', 'FAR'],
]);

/** The delivery zone, or null when nothing is sent to this country. */
export function zoneOf(country) {
  return ZONE_BY_COUNTRY.get(country) ?? null;
}
