/** The one error that a customer can cause. */

/** An order that cannot be priced. `reason` is a fixed code, such as EMPTY_ORDER. */
export class RefusedOrderError extends Error {
  constructor(reason) {
    super(reason);
    this.name = 'RefusedOrderError';
    this.reason = reason;
  }
}
