package pricing.model;

import java.time.LocalDate;
import java.util.List;

/** An order as the customer sends it. {@code couponCode} is null when the customer has no coupon. */
public record Order(
    String orderId,
    LocalDate orderedOn,
    String country,
    String customerLevel,
    String couponCode,
    List<OrderItem> items) {}
