/** Reads orders from a text file, one per line. The file's first lines explain its columns. */

import { readFileSync } from 'node:fs';

import { createOrder } from '../model/order.js';

const NO_COUPON = '-';

/** The orders, each with the total or the refusal that every program must come to. */
export function readOrderCases(path) {
  return readFileSync(path, 'utf8')
    .split(/\r?\n/)
    .filter((line) => line.trim() !== '' && !line.startsWith('#'))
    .map(readLine);
}

function readLine(line) {
  const [orderId, orderedOn, country, customerLevel, coupon, items, expected] = line
    .split('|')
    .map((column) => column.trim());
  const order = createOrder({
    orderId,
    orderedOn,
    country,
    customerLevel,
    couponCode: coupon === NO_COUPON ? null : coupon,
    items: items
      .split(',')
      .filter((item) => item.trim() !== '')
      .map(readItem),
  });
  return { order, expected };
}

function readItem(text) {
  const [productId, quantity] = text.trim().split(' x');
  return { productId, quantity: Number.parseInt(quantity, 10) };
}
