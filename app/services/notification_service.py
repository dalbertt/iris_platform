"""
Notification Service - Business logic for in-app notifications

Responsibilities:
- Create notifications for business events
- Retrieve notifications for users
- Mark notifications as read
- Get unread count for badge display
- Send Web Push notifications (PWA)
"""

import json
import logging
import asyncio
from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc

from app.models.notification import Notification, NotificationType
from app.models.push_subscription import PushSubscription
from app.models.business_user import BusinessUser, BusinessRole, PlatformRole
from app.config import settings

_logger = logging.getLogger(__name__)


class NotificationService:
    """Service for managing in-app notifications"""
    
    @staticmethod
    def create_notification(
        business_id: int,
        notification_type: NotificationType,
        title: str,
        message: str,
        reference_id: Optional[int] = None,
        reference_type: Optional[str] = None,
        db: Session = None
    ) -> List[Notification]:
        """
        Create notification for all admin/manager users of a business.
        
        Args:
            business_id: ID of the business
            notification_type: Type of notification (enum)
            title: Short title for the notification
            message: Full notification message
            reference_id: ID of the related entity (appointment, order, etc.)
            reference_type: Type of entity ('appointment', 'order')
            db: Database session
            
        Returns:
            List of created Notification objects
        """
        try:
            # Get all admin/manager users for this business
            admin_users = db.query(BusinessUser).filter(
                BusinessUser.business_id == business_id,
                or_(
                    BusinessUser.role == BusinessRole.ADMIN,
                    BusinessUser.role == BusinessRole.OWNER,
                )
            ).all()

            # Agregar Platform Admins a la lista de destinatarios
            platform_admins = db.query(BusinessUser).filter(
                BusinessUser.platform_role == PlatformRole.PLATFORM_ADMIN
            ).all()
            admin_users.extend(platform_admins)

            
            if not admin_users:
                _logger.warning(f"No admin/manager users found for business {business_id}")
                return []
            
            # Create notification for each admin/manager
            notifications = []
            for user in admin_users:
                notification = Notification(
                    business_id=business_id,
                    user_id=user.id,
                    type=notification_type,
                    title=title,
                    message=message,
                    reference_id=reference_id,
                    reference_type=reference_type,
                    is_read=False
                )
                db.add(notification)
                notifications.append(notification)
            
            db.commit()
            
            _logger.info(
                f"Created {len(notifications)} notifications of type {notification_type.value} "
                f"for business {business_id}"
            )
            
            # Fire-and-forget: send Web Push to all admin push subscriptions
            NotificationService._send_web_push_to_business(
                business_id=business_id,
                admin_users=admin_users,
                title=title,
                body=message[:120] + ("..." if len(message) > 120 else ""),
                url=NotificationService._get_reference_url(business_id, reference_type, reference_id),
                db=db
            )
            
            return notifications
            
        except Exception as e:
            _logger.error(f"Error creating notification: {e}", exc_info=True)
            db.rollback()
            return []
    
    @staticmethod
    def get_notifications(
        user_id: int,
        business_id: int,
        unread_only: bool = False,
        limit: int = 50,
        db: Session = None
    ) -> List[Notification]:
        """
        Get notifications for a user in a business.
        
        Args:
            user_id: ID of the user
            business_id: ID of the business
            unread_only: If True, only return unread notifications
            limit: Maximum number of notifications to return
            db: Database session
            
        Returns:
            List of Notification objects
        """
        try:
            query = db.query(Notification).filter(
                Notification.user_id == user_id,
                Notification.business_id == business_id
            )
            
            if unread_only:
                query = query.filter(Notification.is_read == False)
            
            notifications = query.order_by(
                desc(Notification.created_at)
            ).limit(limit).all()
            
            return notifications
            
        except Exception as e:
            _logger.error(f"Error retrieving notifications: {e}", exc_info=True)
            return []
    
    @staticmethod
    def get_unread_count(
        user_id: int,
        business_id: int,
        db: Session = None
    ) -> int:
        """
        Get count of unread notifications for a user.
        
        Args:
            user_id: ID of the user
            business_id: ID of the business
            db: Database session
            
        Returns:
            Count of unread notifications
        """
        try:
            count = db.query(Notification).filter(
                Notification.user_id == user_id,
                Notification.business_id == business_id,
                Notification.is_read == False
            ).count()
            
            return count
            
        except Exception as e:
            _logger.error(f"Error counting unread notifications: {e}", exc_info=True)
            return 0
    
    @staticmethod
    def mark_as_read(
        notification_id: int,
        user_id: int,
        db: Session = None
    ) -> bool:
        """
        Mark a notification as read.
        
        Args:
            notification_id: ID of the notification
            user_id: ID of the user (for security check)
            db: Database session
            
        Returns:
            True if successful, False otherwise
        """
        try:
            notification = db.query(Notification).filter(
                Notification.id == notification_id,
                Notification.user_id == user_id
            ).first()
            
            if not notification:
                _logger.warning(
                    f"Notification {notification_id} not found for user {user_id}"
                )
                return False
            
            if not notification.is_read:
                notification.is_read = True
                notification.read_at = datetime.now(timezone.utc)
                db.commit()
            
            return True
            
        except Exception as e:
            _logger.error(f"Error marking notification as read: {e}", exc_info=True)
            db.rollback()
            return False
    
    @staticmethod
    def mark_all_as_read(
        user_id: int,
        business_id: int,
        db: Session = None
    ) -> int:
        """
        Mark all notifications as read for a user in a business.
        
        Args:
            user_id: ID of the user
            business_id: ID of the business
            db: Database session
            
        Returns:
            Number of notifications marked as read
        """
        try:
            result = db.query(Notification).filter(
                Notification.user_id == user_id,
                Notification.business_id == business_id,
                Notification.is_read == False
            ).update(
                {
                    "is_read": True,
                    "read_at": datetime.now(timezone.utc)
                },
                synchronize_session=False
            )
            
            db.commit()
            
            _logger.info(
                f"Marked {result} notifications as read for user {user_id} "
                f"in business {business_id}"
            )
            
            return result
            
        except Exception as e:
            _logger.error(f"Error marking all notifications as read: {e}", exc_info=True)
            db.rollback()
            return 0

    # ========================================================================
    # Web Push helpers
    # ========================================================================

    @staticmethod
    def _get_reference_url(business_id: int, reference_type: Optional[str], reference_id: Optional[int]) -> str:
        """Build the deep-link URL for the related entity."""
        return f"/webapp?business_id={business_id}"

    @staticmethod
    def _send_web_push_to_business(
        business_id: int,
        admin_users: list,
        title: str,
        body: str,
        url: str,
        db: Session
    ) -> None:
        """
        Send Web Push notification to all push subscriptions of the given admin users.
        Fire-and-forget: errors are swallowed silently (expired subscriptions are deleted).
        """
        if not settings.VAPID_PRIVATE_KEY or not settings.VAPID_PUBLIC_KEY:
            return  # VAPID not configured — skip silently

        try:
            from pywebpush import webpush, WebPushException
            from py_vapid import Vapid
        except ImportError:
            _logger.warning("pywebpush not installed — Web Push skipped")
            return

        user_ids = [u.id for u in admin_users]
        subscriptions = db.query(PushSubscription).filter(
            PushSubscription.user_id.in_(user_ids)
        ).all()

        if not subscriptions:
            return

        payload = json.dumps({
            "title": title,
            "body": body,
            "url": url,
            "icon": "/static/img/Lab406_icono_192.png"
        })
        vapid_claims = {"sub": f"mailto:{settings.VAPID_CLAIMS_EMAIL}"}
        stale_ids = []

        # pywebpush expects a Vapid instance, not a raw PEM string
        try:
            vapid_instance = Vapid.from_pem(settings.VAPID_PRIVATE_KEY.encode())
        except Exception as e:
            _logger.error(f"Failed to load VAPID private key: {e}")
            return

        for sub in subscriptions:
            try:
                sub_data = json.loads(sub.subscription_json)
                webpush(
                    subscription_info=sub_data,
                    data=payload,
                    vapid_private_key=vapid_instance,
                    vapid_claims=vapid_claims,
                )
                _logger.debug(f"Web Push sent to subscription {sub.id}")
            except WebPushException as e:
                status = e.response.status_code if e.response is not None else 0
                if status in (404, 410):
                    # Subscription expired/gone — mark for deletion
                    stale_ids.append(sub.id)
                    _logger.info(f"Stale push subscription {sub.id} (HTTP {status}) — removing")
                else:
                    _logger.warning(f"Web Push failed for subscription {sub.id}: {e}")
            except Exception as e:
                _logger.warning(f"Unexpected error sending Web Push to {sub.id}: {e}")

        # Clean up stale subscriptions
        if stale_ids:
            try:
                db.query(PushSubscription).filter(
                    PushSubscription.id.in_(stale_ids)
                ).delete(synchronize_session=False)
                db.commit()
            except Exception as e:
                _logger.error(f"Error deleting stale subscriptions: {e}")
                db.rollback()

    @staticmethod
    def save_push_subscription(
        user_id: int,
        business_id: int,
        subscription_json: str,
        db: Session
    ) -> PushSubscription:
        """
        Save a new push subscription for a user.
        If the same endpoint already exists for this user, update it.
        """
        try:
            sub_data = json.loads(subscription_json)
            endpoint = sub_data.get("endpoint", "")

            # Check if subscription with same endpoint already exists
            existing = db.query(PushSubscription).filter(
                PushSubscription.user_id == user_id,
                PushSubscription.subscription_json.contains(endpoint[:80])
            ).first()

            if existing:
                existing.subscription_json = subscription_json
                db.commit()
                db.refresh(existing)
                return existing

            sub = PushSubscription(
                user_id=user_id,
                business_id=business_id,
                subscription_json=subscription_json
            )
            db.add(sub)
            db.commit()
            db.refresh(sub)
            _logger.info(f"Saved push subscription for user {user_id} (sub id={sub.id})")
            return sub

        except Exception as e:
            _logger.error(f"Error saving push subscription: {e}", exc_info=True)
            db.rollback()
            raise

    @staticmethod
    def delete_push_subscription(
        user_id: int,
        subscription_json: str,
        db: Session
    ) -> bool:
        """
        Delete a push subscription for a user (unsubscribe).
        """
        try:
            sub_data = json.loads(subscription_json)
            endpoint = sub_data.get("endpoint", "")

            deleted = db.query(PushSubscription).filter(
                PushSubscription.user_id == user_id,
                PushSubscription.subscription_json.contains(endpoint[:80])
            ).delete(synchronize_session=False)

            db.commit()
            _logger.info(f"Deleted {deleted} push subscription(s) for user {user_id}")
            return deleted > 0

        except Exception as e:
            _logger.error(f"Error deleting push subscription: {e}", exc_info=True)
            db.rollback()
            return False

    # ========================================================================
    # Customer Push (public catalog PWA)
    # ========================================================================

    @staticmethod
    def send_push_to_customer(
        customer_id: int,
        business_id: int,
        title: str,
        body: str,
        url: str,
        db: Session,
        icon: str | None = None
    ) -> None:
        """
        Send Web Push notification to a customer's subscribed devices.
        Primary lookup by session_id (always present), fallback to customer_id.
        Fire-and-forget: errors are swallowed silently.
        """
        _logger.info(
            f"[CustomerPush] Attempting push for customer_id={customer_id}, "
            f"business_id={business_id}, title='{title}'"
        )

        if not settings.VAPID_PRIVATE_KEY or not settings.VAPID_PUBLIC_KEY:
            _logger.warning("[CustomerPush] VAPID keys not configured — skipping")
            return

        try:
            from pywebpush import webpush, WebPushException
            from py_vapid import Vapid
        except ImportError:
            _logger.warning("pywebpush not installed — Customer Web Push skipped")
            return

        from app.models.customer_push_subscription import CustomerPushSubscription
        from app.models.customer import Customer

        subscriptions = []

        # 1. Primary: find customer's session_id → lookup subscription by session_id
        customer = db.query(Customer).filter(Customer.id == customer_id).first()
        if customer and customer.session_id:
            _logger.info(f"[CustomerPush] Customer {customer_id} has session_id={customer.session_id}")
            subscriptions = db.query(CustomerPushSubscription).filter(
                CustomerPushSubscription.session_id == customer.session_id,
                CustomerPushSubscription.business_id == business_id
            ).all()
            # Backfill customer_id for future lookups
            for sub in subscriptions:
                if not sub.customer_id:
                    sub.customer_id = customer_id
            if subscriptions:
                try:
                    db.commit()
                except Exception:
                    db.rollback()
        else:
            _logger.info(f"[CustomerPush] Customer {customer_id} has no session_id (Telegram user?)")

        # 2. Fallback: lookup by customer_id directly
        if not subscriptions:
            _logger.info(f"[CustomerPush] No subscriptions by session_id, trying customer_id fallback")
            subscriptions = db.query(CustomerPushSubscription).filter(
                CustomerPushSubscription.customer_id == customer_id,
                CustomerPushSubscription.business_id == business_id
            ).all()

        if not subscriptions:
            _logger.info(f"[CustomerPush] No push subscriptions found for customer {customer_id}")
            return

        _logger.info(f"[CustomerPush] Found {len(subscriptions)} subscription(s), sending push")

        payload_dict = {"title": title, "body": body, "url": url}
        if icon:
            payload_dict["icon"] = icon
        payload = json.dumps(payload_dict)
        vapid_claims = {"sub": f"mailto:{settings.VAPID_CLAIMS_EMAIL}"}
        stale_ids = []

        try:
            vapid_instance = Vapid.from_pem(settings.VAPID_PRIVATE_KEY.encode())
        except Exception as e:
            _logger.error(f"[CustomerPush] Failed to load VAPID private key: {e}")
            return

        for sub in subscriptions:
            try:
                sub_data = json.loads(sub.subscription_json)
                webpush(
                    subscription_info=sub_data,
                    data=payload,
                    vapid_private_key=vapid_instance,
                    vapid_claims=vapid_claims,
                )
                _logger.info(f"[CustomerPush] Push sent to subscription {sub.id}")
            except WebPushException as e:
                status = e.response.status_code if e.response is not None else 0
                if status in (404, 410):
                    stale_ids.append(sub.id)
                    _logger.info(f"[CustomerPush] Stale subscription {sub.id} (HTTP {status}) — removing")
                else:
                    _logger.warning(f"[CustomerPush] Push failed for subscription {sub.id}: {e}")
            except Exception as e:
                _logger.warning(f"[CustomerPush] Unexpected error sending to {sub.id}: {e}")

        if stale_ids:
            try:
                db.query(CustomerPushSubscription).filter(
                    CustomerPushSubscription.id.in_(stale_ids)
                ).delete(synchronize_session=False)
                db.commit()
            except Exception as e:
                _logger.error(f"[CustomerPush] Error deleting stale subscriptions: {e}")
                db.rollback()
