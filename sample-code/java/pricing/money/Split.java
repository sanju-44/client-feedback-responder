package pricing.money;

/** Splits an amount over several parts without losing a cent. */
public final class Split {
  private Split() {}

  /** Each part gets its share by size, rounded down. The cents left over go to the first parts. */
  public static long[] splitBySize(long amountCents, long[] sizes) {
    long total = 0;
    for (long size : sizes) {
      total += size;
    }
    long[] parts = new long[sizes.length];
    if (total == 0) {
      return parts;
    }
    long leftOver = amountCents;
    for (int index = 0; index < sizes.length; index++) {
      parts[index] = amountCents * sizes[index] / total;
      leftOver -= parts[index];
    }
    for (int index = 0; index < leftOver; index++) {
      parts[index]++;
    }
    return parts;
  }
}
