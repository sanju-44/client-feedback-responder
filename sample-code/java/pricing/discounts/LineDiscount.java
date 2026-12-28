package pricing.discounts;

import pricing.money.Percentage;

/** The discount on one line of an order. */
public final class LineDiscount {
  private LineDiscount() {}

  /** The price of a line after its discount. Only the larger of the two discounts counts. */
  public static long discounted(long listCents, int quantity, String customerLevel) {
    int rate =
        Math.max(QuantityDiscount.quantityRate(quantity), CustomerLevel.levelRate(customerLevel));
    return listCents - Percentage.shareOf(listCents, rate);
  }
}
