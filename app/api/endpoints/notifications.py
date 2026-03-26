"""
Notifications API endpoints - REST API for in-app notifications
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel
from datetime import datetime

from app.database import get_database
from app.api.dependencies.auth import get_current_user
from app.models.business_user import BusinessUser
from app.models.notification import Notification, NotificationType
from app.services.notification_service import NotificationService

router = APIRouter(
    prefix="/notifications",
    tags=["notifications"]
)


# ============================================================================
# Pydantic Schemas
# ============================================================================

class NotificationResponse(BaseModel):
    """Response schema for a single notification"""
    id: int
    business_id: int
    type: str
    title: str
    message: str
    reference_id: Optional[int]
    reference_type: Optional[str]
    is_read: bool
    created_at: datetime
    
    class Config:
        from_attributes = True


class NotificationCountResponse(BaseModel):
    """Response schema for unread count"""
    unread: int


class MarkAsReadRequest(BaseModel):
    """Request to mark notification as read"""
    pass  # No body needed, ID comes from path


# ============================================================================
# Endpoints
# ============================================================================

@router.get("", response_model=List[NotificationResponse])
async def get_notifications(
    unread_only: bool = Query(False, description="Only return unread notifications"),
    limit: int = Query(50, ge=1, le=100, description="Maximum number of notifications"),
    current_user: BusinessUser = Depends(get_current_user),
    db: Session = Depends(get_database)
):
    """
    Get notifications for the current user.
    
    Query params:
    - unread_only: If true, only return unread notifications
    - limit: Maximum number of notifications to return (default: 50, max: 100)
    """
    # Get user's business ID from their first business association
    # (Users typically belong to one business in this system)
    business_id = current_user.business_id
    
    notifications = NotificationService.get_notifications(
        user_id=current_user.id,
        business_id=business_id,
        unread_only=unread_only,
        limit=limit,
        db=db
    )
    
    return [
        NotificationResponse(
            id=n.id,
            business_id=n.business_id,
            type=n.type.value,
            title=n.title,
            message=n.message,
            reference_id=n.reference_id,
            reference_type=n.reference_type,
            is_read=n.is_read,
            created_at=n.created_at
        )
        for n in notifications
    ]


@router.get("/count", response_model=NotificationCountResponse)
async def get_unread_count(
    current_user: BusinessUser = Depends(get_current_user),
    db: Session = Depends(get_database)
):
    """
    Get count of unread notifications for the current user.
    
    This endpoint is called frequently by the frontend for polling.
    """
    business_id = current_user.business_id
    
    count = NotificationService.get_unread_count(
        user_id=current_user.id,
        business_id=business_id,
        db=db
    )
    
    return NotificationCountResponse(unread=count)


@router.post("/{notification_id}/read")
async def mark_notification_as_read(
    notification_id: int,
    current_user: BusinessUser = Depends(get_current_user),
    db: Session = Depends(get_database)
):
    """
    Mark a specific notification as read.
    """
    success = NotificationService.mark_as_read(
        notification_id=notification_id,
        user_id=current_user.id,
        db=db
    )
    
    if not success:
        raise HTTPException(
            status_code=404,
            detail="Notification not found or access denied"
        )
    
    return {"success": True, "message": "Notification marked as read"}


@router.post("/read-all")
async def mark_all_as_read(
    current_user: BusinessUser = Depends(get_current_user),
    db: Session = Depends(get_database)
):
    """
    Mark all notifications as read for the current user.
    """
    business_id = current_user.business_id
    
    count = NotificationService.mark_all_as_read(
        user_id=current_user.id,
        business_id=business_id,
        db=db
    )
    
    return {
        "success": True,
        "message": f"Marked {count} notifications as read"
    }


# ============================================================================
# Web Push (PWA) endpoints
# ============================================================================

class PushSubscribeRequest(BaseModel):
    """Web Push subscription object from the browser"""
    subscription: dict  # Full PushSubscription JSON (endpoint + keys)


class PushUnsubscribeRequest(BaseModel):
    """Unsubscribe request — send the same subscription object"""
    subscription: dict


@router.post("/push/subscribe")
async def subscribe_push(
    request: PushSubscribeRequest,
    current_user: BusinessUser = Depends(get_current_user),
    db: Session = Depends(get_database)
):
    """
    Save a Web Push subscription for the current user.
    Called by the frontend after the user grants push permission.
    """
    import json

    subscription_str = json.dumps(request.subscription)
    NotificationService.save_push_subscription(
        user_id=current_user.id,
        business_id=current_user.business_id,
        subscription_json=subscription_str,
        db=db
    )
    return {"success": True, "message": "Push subscription saved"}


@router.delete("/push/unsubscribe")
async def unsubscribe_push(
    request: PushUnsubscribeRequest,
    current_user: BusinessUser = Depends(get_current_user),
    db: Session = Depends(get_database)
):
    """
    Delete a Web Push subscription for the current user.
    Called when user revokes push permission or logs out.
    """
    import json

    subscription_str = json.dumps(request.subscription)
    success = NotificationService.delete_push_subscription(
        user_id=current_user.id,
        subscription_json=subscription_str,
        db=db
    )
    return {"success": success}


@router.get("/push/vapid-public-key")
async def get_vapid_public_key(
    current_user: BusinessUser = Depends(get_current_user)
):
    """
    Return the VAPID public key for the frontend to create push subscriptions.
    Must be authenticated.
    """
    from app.config import settings

    if not settings.VAPID_PUBLIC_KEY:
        raise HTTPException(
            status_code=503,
            detail="Web Push not configured on this server"
        )
    return {"publicKey": settings.VAPID_PUBLIC_KEY}
