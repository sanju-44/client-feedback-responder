package pricing.files;

import pricing.model.Order;

/** An order, and the total or the refusal that every program must come to. */
public record OrderCase(Order order, String expected) {}
