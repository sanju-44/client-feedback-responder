import java.io.IOException;
import java.nio.file.Path;
import pricing.files.OrderCase;
import pricing.files.OrderFile;
import pricing.files.ReceiptWriter;
import pricing.model.Order;
import pricing.model.Receipt;
import pricing.service.PricingService;
import pricing.validation.RefusedOrderException;

/** Prices every order of a file. Fails when a total is not as expected. */
public final class Main {
  private record Outcome(String text, String result) {}

  private Main() {}

  public static void main(String[] args) throws IOException {
    int wrongCount = 0;
    for (OrderCase orderCase : OrderFile.readOrderCases(Path.of(args[0]))) {
      Outcome outcome = priceAsText(orderCase.order());
      String text = outcome.text();
      if (!outcome.result().equals(orderCase.expected())) {
        wrongCount++;
        text += "\n  WRONG: expected " + orderCase.expected();
      }
      System.out.print(text + "\n\n");
    }
    System.out.print(wrongCount + " wrong\n");
    System.exit(wrongCount > 0 ? 1 : 0);
  }

  private static Outcome priceAsText(Order order) {
    try {
      Receipt receipt = PricingService.priceOrder(order);
      return new Outcome(
          ReceiptWriter.writeReceipt(receipt), ReceiptWriter.formatCents(receipt.totalCents()));
    } catch (RefusedOrderException error) {
      return new Outcome(
          "Order " + order.orderId() + "\n  refused: " + error.reason(), error.reason());
    }
  }
}
