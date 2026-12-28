package pricing.catalog;

/** One product. {@code hasReducedTax} is for food and printed goods. */
public record Product(
    String productId, String name, long priceCents, int weightGrams, boolean hasReducedTax) {}
