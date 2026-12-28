package pricing.files;

import java.util.ArrayList;
import java.util.List;
import pricing.model.Receipt;
import pricing.model.ReceiptLine;

/** Writes a receipt as text. */
public final class ReceiptWriter {
  private ReceiptWriter() {}

  /** 1234 as 12.34. */
  public static String formatCents(long cents) {
    return "%d.%02d".formatted(cents / 100, cents % 100);
  }

  /** One row per amount. Rows that change nothing are left out. */
  public static String writeReceipt(Receipt receipt) {
    List<String> rows = new ArrayList<>();
    rows.add("Order " + receipt.orderId());
    for (ReceiptLine line : receipt.lines()) {
      rows.add(row(line.quantity() + " x " + line.productName(), line.listCents()));
      if (line.netCents() < line.listCents()) {
        rows.add(row("  discount", line.netCents() - line.listCents()));
      }
    }
    if (receipt.couponCents() > 0) {
      rows.add(row("Coupon", -receipt.couponCents()));
    }
    if (receipt.couponNote() != null) {
      rows.add("  " + receipt.couponNote());
    }
    rows.add(row("Delivery", receipt.deliveryCents()));
    rows.add(row("Tax", receipt.taxCents()));
    rows.add(row("Total", receipt.totalCents()));
    return String.join("\n", rows);
  }

  private static String row(String name, long cents) {
    String amount = cents < 0 ? "-" + formatCents(-cents) : formatCents(cents);
    return "  %-24s%10s".formatted(name, amount);
  }
}
