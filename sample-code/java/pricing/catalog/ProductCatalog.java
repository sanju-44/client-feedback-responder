package pricing.catalog;

import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.function.Function;
import java.util.stream.Collectors;

/** The products that can be ordered. Prices are without tax. */
public final class ProductCatalog {
  private static final List<Product> PRODUCTS =
      List.of(
          new Product("LAMP", "Desk lamp", 3500, 1200, false),
          new Product("CHAIR", "Office chair", 14900, 11000, false),
          new Product("PEN", "Pen", 120, 20, false),
          new Product("BOOK", "Notebook", 450, 300, true),
          new Product("TEA", "Green tea", 780, 250, true));
  private static final Map<String, Product> PRODUCT_BY_ID =
      PRODUCTS.stream().collect(Collectors.toMap(Product::productId, Function.identity()));

  private ProductCatalog() {}

  /** The product, or empty. */
  public static Optional<Product> findProduct(String productId) {
    return Optional.ofNullable(PRODUCT_BY_ID.get(productId));
  }
}
