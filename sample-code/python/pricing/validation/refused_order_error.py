"""The one error that a customer can cause."""


class RefusedOrderError(Exception):
    """An order that cannot be priced. `reason` is a fixed code, such as EMPTY_ORDER."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason
