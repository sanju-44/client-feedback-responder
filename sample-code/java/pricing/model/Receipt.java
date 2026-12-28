package pricing.model;

import java.util.List;

/**
 * What the customer pays, and why. All amounts are in cents. {@code couponNote} says why a coupon
 * was not used, and is null otherwise.
 */
public record Receipt(
    String orderId,
    List<ReceiptLine> lines,
    long couponCents,
    String couponNote,
    long deliveryCents,
    long taxCents,
    long totalCents) {}
