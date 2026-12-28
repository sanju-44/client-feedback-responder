"""A stand-in for Meta: made-up notifications in Meta's documented format, and its signature."""

import hashlib
import hmac
import json
from typing import Any

APP_SECRET = "a-made-up-app-secret"  # noqa: S105
VERIFY_TOKEN = "a-made-up-verify-token"  # noqa: S105
PHONE_NUMBER_ID = "1001"
SENDER = "910000000001"


def signature_of(body: bytes, secret: str = APP_SECRET) -> str:
    return f"sha256={hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()}"


def text_message(text: str = "The login page is broken", **changes: Any) -> dict[str, Any]:
    return {
        "from": SENDER,
        "from_user_id": "IN.42",
        "id": "wamid.question",
        "timestamp": "1798000000",
        "type": "text",
        "text": {"body": text},
    } | changes


def notification(
    messages: list[dict[str, Any]] | None = None,
    statuses: list[dict[str, Any]] | None = None,
    phone_number_id: str = PHONE_NUMBER_ID,
) -> bytes:
    value = {
        "messaging_product": "whatsapp",
        "metadata": {"display_phone_number": "15550000000", "phone_number_id": phone_number_id},
        "contacts": [{"profile": {"name": "Asha"}, "wa_id": SENDER, "user_id": "IN.42"}],
        "messages": messages or [],
        "statuses": statuses or [],
    }
    return json.dumps(
        {
            "object": "whatsapp_business_account",
            "entry": [{"id": "1", "changes": [{"field": "messages", "value": value}]}],
        }
    ).encode()
