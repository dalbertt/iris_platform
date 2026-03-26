"""
Notification model - In-app notification system for business owners
"""

from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Enum, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base
import enum


class NotificationType(enum.Enum):
    """Notification types for different business events"""
    NEW_APPOINTMENT = "new_appointment"
    NEW_ORDER = "new_order"
    CANCELLED_APPOINTMENT = "cancelled_appointment"
    RESCHEDULED_APPOINTMENT = "rescheduled_appointment"


class Notification(Base):
    """
    In-app notifications for business staff.
    Replaces Telegram-based notifications as primary channel.
    """
    __tablename__ = "notifications"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Multi-tenant: belongs to a business and targets a specific user
    business_id = Column(Integer, ForeignKey("businesses.id", name="fk_notifications_business_id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("business_users.id", name="fk_notifications_user_id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Notification content
    type = Column(Enum(NotificationType), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    
    # Reference to the related entity (appointment, order, etc.)
    reference_id = Column(Integer, nullable=True)
    reference_type = Column(String(50), nullable=True)  # 'appointment', 'order'
    
    # Read status
    is_read = Column(Boolean, default=False, nullable=False, index=True)
    read_at = Column(DateTime(timezone=True), nullable=True)
    
    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    
    # Relationships
    business = relationship("Business", backref="notifications")
