package pricing.files;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.Arrays;
import java.util.List;
import pricing.model.Order;
import pricing.model.OrderItem;

/** Reads orders from a text file, one per line. The file's first lines explain its columns. */
public final class OrderFile {
  private static final String NO_COUPON = "-";

  private OrderFile() {}

  /** All orders of the file. */
  public static List<OrderCase> readOrderCases(Path path) throws IOException {
    return Files.readAllLines(path).stream()
        .filter(line -> !line.isBlank() && !line.startsWith("#"))
        .map(OrderFile::readLine)
        .toList();
  }

  private static OrderCase readLine(String line) {
    String[] columns = Arrays.stream(line.split("\\|")).map(String::strip).toArray(String[]::new);
    String coupon = columns[4];
    List<OrderItem> items =
        Arrays.stream(columns[5].split(","))
            .filter(item -> !item.isBlank())
            .map(OrderFile::readItem)
            .toList();
    Order order =
        new Order(
            columns[0],
            LocalDate.parse(columns[1]),
            columns[2],
            columns[3],
            coupon.equals(NO_COUPON) ? null : coupon,
            items);
    return new OrderCase(order, columns[6]);
  }

  private static OrderItem readItem(String text) {
    String[] parts = text.strip().split(" x");
    return new OrderItem(parts[0], Integer.parseInt(parts[1]));
  }
}
