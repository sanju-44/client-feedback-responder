"""Which images a message may have."""

from group_support_bot.shared.contracts import ImageType

# The first bytes of a file say what it is. A name or a claimed type could be wrong.
_TYPE_BY_SIGNATURE = {
    b"\xff\xd8\xff": ImageType.JPEG,
    b"\x89PNG\r\n\x1a\n": ImageType.PNG,
}


def image_type_of(content: bytes) -> ImageType | None:
    """The kind of image, or None when it is not one that we accept."""
    return next(
        (
            image_type
            for signature, image_type in _TYPE_BY_SIGNATURE.items()
            if content.startswith(signature)
        ),
        None,
    )
