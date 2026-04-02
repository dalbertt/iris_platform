"""
CustomerPushSubscription model - Web Push subscriptions for end customers (catalog PWA)
"""

from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class CustomerPushSubscription(Base):
    """
    Web Push subscription for end customers using the public catalog PWA.
    Identified by session_id (web chat) since customers don't have OAuth auth.
    """
    __tablename__ = "customer_push_subscriptions"

    id = Column(Integer, primary_key=True, index=True)

    # Multi-tenant: belongs to a business
    business_id = Column(Integer, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True)

    # Link to customer if exists (nullable — subscription can exist before customer record)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="SET NULL"), nullable=True, index=True)

    # Session identifier from web chat (always present for web customers)
    session_id = Column(String(100), nullable=False, index=True)

    # Web Push subscription object as JSON string
    # Contains: endpoint, keys.p256dh, keys.auth
    subscription_json = Column(Text, nullable=False)

    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    business = relationship("Business", backref="customer_push_subscriptions")
    customer = relationship("Customer", backref="push_subscriptions")

    __table_args__ = ()
