from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import JSONResponse
import json
import logging

from ...config import settings
from ...services.whatsapp_service import handle_webhook_payload, verify_signature

router = APIRouter()
_logger = logging.getLogger(__name__)


@router.get("/whatsapp/webhook")
async def whatsapp_webhook_verify(
    hub_mode: str = Query(None, alias="hub.mode"),
    hub_verify_token: str = Query(None, alias="hub.verify_token"),
    hub_challenge: str = Query(None, alias="hub.challenge"),
):
    """Webhook verification handshake requested by Meta when registering the callback URL."""
    if (
        hub_mode == "subscribe"
        and settings.WHATSAPP_VERIFY_TOKEN
        and hub_verify_token == settings.WHATSAPP_VERIFY_TOKEN
    ):
        return Response(content=hub_challenge, media_type="text/plain")
    # Return directly: the global HTTPException handler in main.py re-raises outside /webapp (-> 500)
    return JSONResponse(status_code=403, content={"detail": "Verification failed"})


@router.post("/whatsapp/webhook")
async def whatsapp_webhook_receive(request: Request):
    """Receive WhatsApp events from Meta."""
    raw_body = await request.body()

    if not verify_signature(raw_body, request.headers.get("X-Hub-Signature-256")):
        _logger.warning("WhatsApp webhook rejected: invalid signature")
        return JSONResponse(status_code=403, content={"detail": "Invalid signature"})

    try:
        await handle_webhook_payload(json.loads(raw_body))
    except Exception as e:
        # Meta retries on non-200 responses, so always acknowledge
        _logger.error(f"Error processing WhatsApp webhook: {e}")

    return {"status": "ok"}
