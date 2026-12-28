/** One product. `hasReducedTax` is for food and printed goods. */

export function createProduct(productId, name, priceCents, weightGrams, { hasReducedTax }) {
  return Object.freeze({ productId, name, priceCents, weightGrams, hasReducedTax });
}
