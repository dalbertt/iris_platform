"""
Platform Admin Dashboard endpoints.
Provides cross-business visibility for Platform Admins:
- HTML dashboard page at /webapp/platform/dashboard
- API: list conversations per business from Redis
- API: retrieve full conversation history
"""
import json
import logging
from typing import List, Optional
from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Query, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_database
from app.api.dependencies.auth import get_current_user_webapp
from app.models.business_user import BusinessUser
from app.models.business import Business
from app.models.customer import Customer
from app.services.conversation_context_service import ConversationContextService
import os

_logger = logging.getLogger(__name__)

router = APIRouter()

# Template setup (same pattern as webapp.py)
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(os.path.dirname(CURRENT_DIR))
TEMPLATES_DIR = os.path.join(APP_DIR, "templates")

templates = Jinja2Templates(directory=TEMPLATES_DIR)

_context_service = ConversationContextService()


def _require_platform_admin(current_user: Optional[BusinessUser], request: Request):
    """Verify platform admin access; redirects to login if unauthenticated, 403 if unauthorized."""
    if current_user is None:
        raise HTTPException(
            status_code=status.HTTP_302_FOUND,
            detail="Redirecting to login",
            headers={"Location": f"/api/v1/auth/login?next={request.url.path}"},
        )
    if not current_user.is_platform_admin():
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Platform admin only")


# ---------------------------------------------------------------------------
# HTML Page
# ---------------------------------------------------------------------------

@router.get("/webapp/platform/dashboard", response_class=HTMLResponse)
async def platform_dashboard(
    request: Request,
    current_user: Optional[BusinessUser] = Depends(get_current_user_webapp),
    db: Session = Depends(get_database),
):
    """Platform admin dashboard — lists businesses and allows browsing conversations."""
    if current_user is None:
        return RedirectResponse(
            url=f"/api/v1/auth/login?next=/webapp/platform/dashboard",
            status_code=302,
        )
    if not current_user.is_platform_admin():
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Platform admin only")

    businesses = db.query(Business).filter(Business.status == "ACTIVE").order_by(Business.name).all()

    return templates.TemplateResponse(
        "platform/dashboard.html",
        {
            "request": request,
            "user": current_user,
            "businesses": businesses,
        },
    )


# ---------------------------------------------------------------------------
# API: list conversations for a business
# ---------------------------------------------------------------------------

@router.get("/api/v1/platform/conversations")
async def list_conversations(
    request: Request,
    business_id: int = Query(..., description="Business ID to query"),
    current_user: Optional[BusinessUser] = Depends(get_current_user_webapp),
    db: Session = Depends(get_database),
):
    """
    List active conversations in Redis for a given business.
    Scans keys matching conversation_context:webapp_*_{business_id}.
    Returns list ordered by last activity (most recent first).
    """
    _require_platform_admin(current_user, request)

    redis_client = _context_service.redis_client
    if not redis_client:
        raise HTTPException(status_code=503, detail="Redis not available")

    pattern = f"conversation_context:webapp_*_{business_id}"
    conversations = []

    try:
        cursor = 0
        while True:
            cursor, keys = redis_client.scan(cursor, match=pattern, count=100)
            for key in keys:
                try:
                    raw = redis_client.get(key)
                    if not raw:
                        continue
                    messages: List[dict] = json.loads(raw)
                    if not messages:
                        continue

                    # Extract session_id from key: conversation_context:webapp_{session_id}_{business_id}
                    # Key format: conversation_context:webapp_{session_id}_{business_id}
                    chat_id = key.replace("conversation_context:", "")
                    # Parse session_id: webapp_{session_id}_{business_id} → strip prefix and suffix
                    suffix = f"_{business_id}"
                    inner = chat_id  # e.g. webapp_abc123_1
                    if inner.startswith("webapp_") and inner.endswith(suffix):
                        session_id = inner[len("webapp_"):-len(suffix)]
                    else:
                        session_id = inner

                    # First user message as preview
                    first_user_msg = next(
                        (m["content"] for m in messages if m.get("role") == "user"), ""
                    )
                    # Last message timestamp (if stored)
                    last_msg = messages[-1]
                    last_ts = last_msg.get("timestamp") or last_msg.get("ts")

                    # TTL as proxy for last activity when no timestamp stored
                    ttl_seconds = redis_client.ttl(key)
                    # The context TTL is 30 days (720h). Remaining TTL tells us age.
                    max_ttl = _context_service.CONTEXT_TTL_HOURS * 3600
                    created_ago = max_ttl - ttl_seconds  # seconds since context was last saved
                    last_activity_ts = (
                        datetime.now(timezone.utc) - timedelta(seconds=created_ago)
                    ).isoformat()

                    # Lookup customer name
                    customer_name = None
                    customer = (
                        db.query(Customer)
                        .filter(
                            Customer.business_id == business_id,
                            Customer.session_id == session_id,
                        )
                        .first()
                    )
                    if customer:
                        customer_name = f"{customer.first_name or ''} {customer.last_name or ''}".strip() or None

                    conversations.append(
                        {
                            "chat_id": chat_id,
                            "session_id": session_id,
                            "message_count": len(messages),
                            "preview": first_user_msg[:120],
                            "last_activity": last_activity_ts,
                            "customer_name": customer_name,
                        }
                    )
                except Exception as e:
                    _logger.warning(f"Error parsing conversation key {key}: {e}")
                    continue

            if cursor == 0:
                break

    except Exception as e:
        _logger.error(f"Error scanning Redis for conversations: {e}")
        raise HTTPException(status_code=500, detail="Error retrieving conversations")

    conversations.sort(key=lambda c: c["last_activity"] or "", reverse=True)
    return conversations


# ---------------------------------------------------------------------------
# API: full conversation history
# ---------------------------------------------------------------------------

@router.get("/api/v1/platform/conversations/{chat_id:path}")
async def get_conversation(
    chat_id: str,
    request: Request,
    current_user: Optional[BusinessUser] = Depends(get_current_user_webapp),
):
    """Return the full message history for a given chat_id."""
    _require_platform_admin(current_user, request)

    messages = _context_service.get_context(chat_id, -1)
    return {"chat_id": chat_id, "messages": messages, "count": len(messages)}
