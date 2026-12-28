/** Splits an amount over several parts without losing a cent. */

/** Each part gets its share by size, rounded down. The cents left over go to the first parts. */
export function splitBySize(amountCents, sizes) {
  const total = sizes.reduce((sum, size) => sum + size, 0);
  if (total === 0) {
    return sizes.map(() => 0);
  }
  const parts = sizes.map((size) => Math.floor((amountCents * size) / total));
  const leftOver = amountCents - parts.reduce((sum, part) => sum + part, 0);
  return parts.map((part, index) => (index < leftOver ? part + 1 : part));
}
