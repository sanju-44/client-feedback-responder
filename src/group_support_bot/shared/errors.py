"""The only errors a module may raise, and the reason codes they carry.

Reason codes are read by callers, logs and alerts: never rename or remove one.
"""

from enum import StrEnum


class ReasonCode(StrEnum):
    # Refused: the caller must send something else
    INVALID_REQUEST = "INVALID_REQUEST"
    UNKNOWN_GROUP = "UNKNOWN_GROUP"
    EMPTY_MESSAGE = "EMPTY_MESSAGE"
    MESSAGE_TOO_LONG = "MESSAGE_TOO_LONG"
    UNKNOWN_QUOTED_MESSAGE = "UNKNOWN_QUOTED_MESSAGE"
    UNKNOWN_IMAGE = "UNKNOWN_IMAGE"
    IMAGE_TOO_LARGE = "IMAGE_TOO_LARGE"
    IMAGE_TYPE_UNSUPPORTED = "IMAGE_TYPE_UNSUPPORTED"
    # Processed, but a person must look
    CHECK_FAILED = "CHECK_FAILED"
    REPLY_REFUSED = "REPLY_REFUSED"
    REPLY_UNCONFIRMED = "REPLY_UNCONFIRMED"
    # System failures
    DEPENDENCY_UNAVAILABLE = "DEPENDENCY_UNAVAILABLE"
    MODEL_ANSWER_UNUSABLE = "MODEL_ANSWER_UNUSABLE"
    TOOL_ANSWER_UNUSABLE = "TOOL_ANSWER_UNUSABLE"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class StageError(Exception):
    """Base for the three errors below. Never raise it directly.

    `detail` is for developers and tests. It is never logged or returned: it may quote input.
    """

    def __init__(self, reason: ReasonCode, detail: str = "") -> None:
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason = reason
        self.detail = detail


class RequestRejectedError(StageError):
    """Bad input. The caller must change it and send it again."""


class NeedsReviewError(StageError):
    """Processed, but a person must look at it."""


class RetryableError(StageError):
    """A temporary failure. The same request may be sent again later."""
