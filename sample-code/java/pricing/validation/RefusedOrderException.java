package pricing.validation;

/** An order that cannot be priced: the one error that a customer can cause. */
public final class RefusedOrderException extends RuntimeException {
  private final String reason;

  /** {@code reason} is a fixed code, such as EMPTY_ORDER. */
  public RefusedOrderException(String reason) {
    super(reason);
    this.reason = reason;
  }

  public String reason() {
    return reason;
  }
}
