from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB
from datetime import datetime
from app.database import Base

class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"
    
    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False)
    title = Column(String(200), nullable=False)
    content = Column(Text, nullable=False)
    category = Column(String(50), nullable=False)  # FAQ, POLICIES, SERVICES, etc.
    tags = Column(JSONB, nullable=True)  # ["horarios", "pagos", "envios"]
    is_active = Column(Boolean, default=True)
    priority = Column(Integer, default=1)  # 1=alta, 2=media, 3=baja
    version = Column(Integer, default=1)
    last_synced_at = Column(DateTime, nullable=True)  # Para tracking de sincronización
    created_at = Column(DateTime, default=lambda: datetime.now())
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
    
    # Relación con business
    business = relationship("Business", back_populates="knowledge_documents")