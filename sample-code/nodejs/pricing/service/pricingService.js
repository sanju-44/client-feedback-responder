/** Prices an order: discounts, coupon, delivery, tax, in this order. */

import { findProduct } from '../catalog/productCatalog.js';
import { deliveryFee } from '../delivery/deliveryFee.js';
import { zoneOf } from '../delivery/deliveryZones.js';
import { useCoupon } from '../discounts/couponBook.js';
import { discounted } from '../discounts/lineDiscount.js';
import { createReceipt, createReceiptLine } from '../model/receipt.js';
import { splitBySize } from '../money/split.js';
import { taxOn } from '../tax/taxCalculator.js';
import { checkOrder } from '../validation/orderValidator.js';
import { RefusedOrderError } from '../validation/refusedOrderError.js';

/** The receipt for an order. Throws a RefusedOrderError when it cannot be priced. */
export function priceOrder(order) {
  checkOrder(order);
  const products = order.items.map((item) => findProduct(item.productId));
  const lines = products.map((product, index) =>
    priceLine(product, order.items[index].quantity, order.customerLevel),
  );
  const goodsCents = sum(lines.map((line) => line.netCents));
  const coupon = useCoupon(order.couponCode, goodsCents, order.orderedOn);

  const paidGoodsCents = goodsCents - coupon.valueCents;
  const weightGrams = sum(
    products.map((product, index) => product.weightGrams * order.items[index].quantity),
  );
  const deliveryCents = priceDelivery(
    order.country,
    weightGrams,
    paidGoodsCents,
    coupon.hasFreeDelivery,
  );

  // The coupon lowers the tax too, so every line carries its part of it.
  const couponParts = splitBySize(
    coupon.valueCents,
    lines.map((line) => line.netCents),
  );
  let standardCents = 0;
  let reducedCents = 0;
  products.forEach((product, index) => {
    const paidCents = lines[index].netCents - couponParts[index];
    if (product.hasReducedTax) {
      reducedCents += paidCents;
    } else {
      standardCents += paidCents;
    }
  });
  const taxCents = taxOn(order.country, standardCents, reducedCents, deliveryCents);

  return createReceipt({
    orderId: order.orderId,
    lines,
    couponCents: coupon.valueCents,
    couponNote: coupon.note,
    deliveryCents,
    taxCents,
    totalCents: paidGoodsCents + deliveryCents + taxCents,
  });
}

function priceLine(product, quantity, customerLevel) {
  const listCents = product.priceCents * quantity;
  const netCents = discounted(listCents, quantity, customerLevel);
  return createReceiptLine({ productName: product.name, quantity, listCents, netCents });
}

function priceDelivery(country, weightGrams, goodsCents, isFree) {
  const fee = deliveryFee(zoneOf(country), weightGrams, goodsCents);
  if (fee === null) {
    throw new RefusedOrderError('TOO_HEAVY');
  }
  return isFree ? 0 : fee;
}

function sum(numbers) {
  return numbers.reduce((total, number) => total + number, 0);
}
