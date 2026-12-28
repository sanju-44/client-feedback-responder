package pricing.money;

/** Percentages of an amount. A rate is in hundredths of a percent: 1900 is 19 %. */
public final class Percentage {
  private static final int WHOLE = 10_000;

  private Percentage() {}

  /** The rate's part of the amount. Half a cent is rounded up. */
  public static long shareOf(long amountCents, int rate) {
    return Math.floorDiv(amountCents * rate + WHOLE / 2, WHOLE);
  }
}
