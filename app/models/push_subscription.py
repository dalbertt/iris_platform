"""
PushSubscription model - Web Push subscriptions for PWA notifications
"""

from sqlalchemy import Column, Integer, Text, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class PushSubscription(Base):
    """
    Web Push subscription data for a user/device.
    Stores the browser push subscription JSON (endpoint + keys).
    Created when user grants push permission in the admin panel.
    """
    __tablename__ = "push_subscriptions"

    id = Column(Integer, primary_key=True, index=True)

    # Multi-tenant: belongs to a business and a specific user
    # FK names match PostgreSQL auto-generated names to avoid alembic drift
    user_id = Column(Integer, ForeignKey("business_users.id", name="push_subscriptions_user_id_fkey", ondelete="CASCADE"), nullable=False, index=True)
    business_id = Column(Integer, ForeignKey("businesses.id", name="push_subscriptions_business_id_fkey", ondelete="CASCADE"), nullable=False, index=True)

    # Web Push subscription object as JSON string
    # Contains: endpoint, keys.p256dh, keys.auth
    subscription_json = Column(Text, nullable=False)

    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    user = relationship("BusinessUser", backref="push_subscriptions")
    business = relationship("Business", backref="push_subscriptions")

    # One subscription per user per endpoint (endpoint is unique per browser+device)
    # We don't enforce a DB unique constraint since the same user can subscribe
    # from multiple devices/browsers (each gets its own subscription)
    __table_args__ = ()
