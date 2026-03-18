"""
Notification Service - Business logic for in-app notifications

Responsibilities:
- Create notifications for business events
- Retrieve notifications for users
- Mark notifications as read
- Get unread count for badge display
"""

import logging
from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc

from app.models.notification import Notification, NotificationType
from app.models.business_user import BusinessUser, BusinessRole, PlatformRole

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
                    BusinessUser.platform_role == PlatformRole.PLATFORM_ADMIN
                )
            ).all()
            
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
