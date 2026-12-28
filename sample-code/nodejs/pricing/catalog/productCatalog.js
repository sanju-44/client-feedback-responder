/** The products that can be ordered. Prices are without tax. */

import { createProduct } from './product.js';

const PRODUCTS = [
  createProduct('LAMP', 'Desk lamp', 3500, 1200, { hasReducedTax: false }),
  createProduct('CHAIR', 'Office chair', 14900, 11000, { hasReducedTax: false }),
  createProduct('PEN', 'Pen', 120, 20, { hasReducedTax: false }),
  createProduct('BOOK', 'Notebook', 450, 300, { hasReducedTax: true }),
  createProduct('TEA', 'Green tea', 780, 250, { hasReducedTax: true }),
];
const PRODUCT_BY_ID = new Map(PRODUCTS.map((product) => [product.productId, product]));

/** The product, or null. */
export function findProduct(productId) {
  return PRODUCT_BY_ID.get(productId) ?? null;
}
