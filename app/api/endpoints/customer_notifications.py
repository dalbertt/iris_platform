"""
Customer Notifications API - Push subscription endpoints for end customers (no auth required)

These endpoints allow public catalog/chat users to subscribe to Web Push
notifications identified by their session_id (same as web chat session).
"""

import json
import logging
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.database import get_database
from app.config import settings

_logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/customer-notifications",
    tags=["customer_notifications"]
)


# ============================================================================
# Pydantic Schemas
# ============================================================================

class CustomerPushSubscribeRequest(BaseModel):
    """Web Push subscription from the customer's browser"""
    subscription: dict  # Full PushSubscription JSON (endpoint + keys)
    session_id: str     # Web chat session ID
    business_id: int    # Business the customer is interacting with


class CustomerPushUnsubscribeRequest(BaseModel):
    """Unsubscribe request"""
    subscription: dict
    session_id: str
    business_id: int


# ============================================================================
# Endpoints
# ============================================================================

@router.get("/push/vapid-public-key")
async def get_vapid_public_key():
    """
    Return the VAPID public key for the customer's browser to create push subscriptions.
    Public endpoint — no auth required.
    """
    if not settings.VAPID_PUBLIC_KEY:
        raise HTTPException(
            status_code=503,
            detail="Web Push not configured on this server"
        )
    return {"publicKey": settings.VAPID_PUBLIC_KEY}


@router.post("/push/subscribe")
async def subscribe_customer_push(
    request: CustomerPushSubscribeRequest,
    db: Session = Depends(get_database)
):
    """
    Save a Web Push subscription for a customer.
    Identified by session_id + business_id (no OAuth needed).
    """
    from app.models.customer_push_subscription import CustomerPushSubscription
    from app.models.customer import Customer

    subscription_str = json.dumps(request.subscription)
    endpoint = request.subscription.get("endpoint", "")

    if not endpoint:
        raise HTTPException(status_code=400, detail="Invalid subscription: missing endpoint")

    # Try to link to existing customer record
    customer = db.query(Customer).filter(
        Customer.business_id == request.business_id,
        Customer.session_id == request.session_id
    ).first()
    customer_id = customer.id if customer else None

    # Check if subscription with same endpoint already exists for this session
    existing = db.query(CustomerPushSubscription).filter(
        CustomerPushSubscription.business_id == request.business_id,
        CustomerPushSubscription.session_id == request.session_id,
        CustomerPushSubscription.subscription_json.contains(endpoint[:80])
    ).first()

    if existing:
        existing.subscription_json = subscription_str
        if customer_id:
            existing.customer_id = customer_id
        db.commit()
        _logger.info(f"Updated customer push subscription {existing.id} for session {request.session_id}")
        return {"success": True, "message": "Push subscription updated"}

    sub = CustomerPushSubscription(
        business_id=request.business_id,
        customer_id=customer_id,
        session_id=request.session_id,
        subscription_json=subscription_str
    )
    db.add(sub)
    db.commit()

    _logger.info(f"Saved customer push subscription for session {request.session_id}, business {request.business_id}")
    return {"success": True, "message": "Push subscription saved"}


@router.delete("/push/unsubscribe")
async def unsubscribe_customer_push(
    request: CustomerPushUnsubscribeRequest,
    db: Session = Depends(get_database)
):
    """
    Delete a push subscription for a customer.
    """
    from app.models.customer_push_subscription import CustomerPushSubscription

    endpoint = request.subscription.get("endpoint", "")
    if not endpoint:
        raise HTTPException(status_code=400, detail="Invalid subscription: missing endpoint")

    deleted = db.query(CustomerPushSubscription).filter(
        CustomerPushSubscription.business_id == request.business_id,
        CustomerPushSubscription.session_id == request.session_id,
        CustomerPushSubscription.subscription_json.contains(endpoint[:80])
    ).delete(synchronize_session=False)

    db.commit()
    _logger.info(f"Deleted {deleted} customer push subscription(s) for session {request.session_id}")
    return {"success": deleted > 0}
