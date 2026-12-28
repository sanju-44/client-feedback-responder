package pricing.service;

import java.util.ArrayList;
import java.util.List;
import pricing.catalog.Product;
import pricing.catalog.ProductCatalog;
import pricing.delivery.DeliveryFee;
import pricing.delivery.DeliveryZone;
import pricing.delivery.DeliveryZones;
import pricing.discounts.CouponBook;
import pricing.discounts.CouponUse;
import pricing.discounts.LineDiscount;
import pricing.model.Order;
import pricing.model.OrderItem;
import pricing.model.Receipt;
import pricing.model.ReceiptLine;
import pricing.money.Split;
import pricing.tax.TaxCalculator;
import pricing.validation.OrderValidator;
import pricing.validation.RefusedOrderException;

/** Prices an order: discounts, coupon, delivery, tax, in this order. */
public final class PricingService {
  private PricingService() {}

  /** The receipt for an order. Throws a RefusedOrderException when it cannot be priced. */
  public static Receipt priceOrder(Order order) {
    OrderValidator.checkOrder(order);
    List<Product> products = new ArrayList<>();
    List<ReceiptLine> lines = new ArrayList<>();
    long goodsCents = 0;
    long weightGrams = 0;
    for (OrderItem item : order.items()) {
      Product product = ProductCatalog.findProduct(item.productId()).orElseThrow();
      ReceiptLine line = priceLine(product, item.quantity(), order.customerLevel());
      products.add(product);
      lines.add(line);
      goodsCents += line.netCents();
      weightGrams += (long) product.weightGrams() * item.quantity();
    }
    CouponUse coupon = CouponBook.useCoupon(order.couponCode(), goodsCents, order.orderedOn());

    long paidGoodsCents = goodsCents - coupon.valueCents();
    long deliveryCents =
        priceDelivery(order.country(), weightGrams, paidGoodsCents, coupon.hasFreeDelivery());

    // The coupon lowers the tax too, so every line carries its part of it.
    long[] couponParts =
        Split.splitBySize(
            coupon.valueCents(), lines.stream().mapToLong(ReceiptLine::netCents).toArray());
    long standardCents = 0;
    long reducedCents = 0;
    for (int index = 0; index < lines.size(); index++) {
      long paidCents = lines.get(index).netCents() - couponParts[index];
      if (products.get(index).hasReducedTax()) {
        reducedCents += paidCents;
      } else {
        standardCents += paidCents;
      }
    }
    long taxCents =
        TaxCalculator.taxOn(order.country(), standardCents, reducedCents, deliveryCents);

    return new Receipt(
        order.orderId(),
        List.copyOf(lines),
        coupon.valueCents(),
        coupon.note(),
        deliveryCents,
        taxCents,
        paidGoodsCents + deliveryCents + taxCents);
  }

  private static ReceiptLine priceLine(Product product, int quantity, String customerLevel) {
    long listCents = product.priceCents() * quantity;
    long netCents = LineDiscount.discounted(listCents, quantity, customerLevel);
    return new ReceiptLine(product.name(), quantity, listCents, netCents);
  }

  private static long priceDelivery(
      String country, long weightGrams, long goodsCents, boolean isFree) {
    DeliveryZone zone = DeliveryZones.zoneOf(country).orElseThrow();
    long fee =
        DeliveryFee.deliveryFee(zone, weightGrams, goodsCents)
            .orElseThrow(() -> new RefusedOrderException("TOO_HEAVY"));
    return isFree ? 0 : fee;
  }
}
