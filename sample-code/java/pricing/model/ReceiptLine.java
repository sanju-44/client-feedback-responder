package pricing.model;

/** {@code netCents} is what is left of {@code listCents} after the line's discount. */
public record ReceiptLine(String productName, int quantity, long listCents, long netCents) {}
