import hashlib
import hmac
import logging
from typing import Any, Dict, List, Optional

import httpx

from ..config import settings

_logger = logging.getLogger(__name__)

GRAPH_API_BASE_URL = "https://graph.facebook.com"


def verify_signature(raw_body: bytes, signature_header: Optional[str]) -> bool:
    """Validate the X-Hub-Signature-256 header sent by Meta using the App Secret."""
    if not settings.WHATSAPP_APP_SECRET or not signature_header:
        return False
    if not signature_header.startswith("sha256="):
        return False

    expected = hmac.new(
        settings.WHATSAPP_APP_SECRET.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature_header[len("sha256="):])


def extract_text_messages(payload: Dict[str, Any]) -> List[Dict[str, str]]:
    """Extract incoming text messages from a Meta webhook payload.

    Returns a list of dicts: {"from": <wa_id>, "message_id": <id>, "text": <body>}.
    Non-text messages and status updates are ignored.
    """
    messages: List[Dict[str, str]] = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for message in value.get("messages", []):
                if message.get("type") != "text":
                    continue
                messages.append({
                    "from": message.get("from", ""),
                    "message_id": message.get("id", ""),
                    "text": message.get("text", {}).get("body", ""),
                })
    return messages


async def send_text_message(to: str, text: str) -> bool:
    """Send a text message through the WhatsApp Cloud API."""
    if not settings.WHATSAPP_ACCESS_TOKEN or not settings.WHATSAPP_PHONE_NUMBER_ID:
        _logger.error("WhatsApp credentials are not configured")
        return False

    url = (
        f"{GRAPH_API_BASE_URL}/{settings.WHATSAPP_API_VERSION}/"
        f"{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
    )
    headers = {"Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}"}
    body = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": text},
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(url, headers=headers, json=body)
        if response.status_code >= 400:
            _logger.error(f"WhatsApp send failed ({response.status_code}): {response.text}")
            return False
        return True
    except Exception as e:
        _logger.error(f"Error sending WhatsApp message: {e}")
        return False


async def handle_webhook_payload(payload: Dict[str, Any]) -> None:
    """Process an incoming webhook payload. Phase 1: echo the received text."""
    for message in extract_text_messages(payload):
        _logger.info(f"WhatsApp message received from {message['from']}")
        await send_text_message(message["from"], f"Echo: {message['text']}")
