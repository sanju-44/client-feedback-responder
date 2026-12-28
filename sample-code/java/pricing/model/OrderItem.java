package pricing.model;

/** One product of an order, and how many of it. */
public record OrderItem(String productId, int quantity) {}
