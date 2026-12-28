/** Prices every order of a file. Fails when a total is not as expected. */

import { readOrderCases } from './pricing/files/orderFile.js';
import { formatCents, writeReceipt } from './pricing/files/receiptWriter.js';
import { priceOrder } from './pricing/service/pricingService.js';
import { RefusedOrderError } from './pricing/validation/refusedOrderError.js';

/** Writes all receipts and returns the exit code. */
function main(ordersPath) {
  let wrongCount = 0;
  for (const { order, expected } of readOrderCases(ordersPath)) {
    let { text, outcome } = priceAsText(order);
    if (outcome !== expected) {
      wrongCount += 1;
      text += `\n  WRONG: expected ${expected}`;
    }
    process.stdout.write(`${text}\n\n`);
  }
  process.stdout.write(`${wrongCount} wrong\n`);
  return wrongCount > 0 ? 1 : 0;
}

function priceAsText(order) {
  try {
    const receipt = priceOrder(order);
    return { text: writeReceipt(receipt), outcome: formatCents(receipt.totalCents) };
  } catch (error) {
    if (!(error instanceof RefusedOrderError)) {
      throw error;
    }
    return { text: `Order ${order.orderId}\n  refused: ${error.reason}`, outcome: error.reason };
  }
}

process.exitCode = main(process.argv[2]);
