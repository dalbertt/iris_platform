from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

class KnowledgeDocumentBase(BaseModel):
    business_id: int
    title: str
    content: str
    category: str  # FAQ, POLICIES, SERVICES, etc.
    tags: Optional[List[str]] = None  # ["horarios", "pagos", ...]
    priority: Optional[int] = 1  # 1=alta, 2=media, 3=baja

class KnowledgeDocumentCreate(KnowledgeDocumentBase):
    pass

class KnowledgeDocumentUpdate(KnowledgeDocumentBase):
    title: Optional[str] = None
    content: Optional[str] = None
    category: Optional[str] = None
    tags: Optional[List[str]] = None
    priority: Optional[int] = None

class KnowledgeDocumentResponse(KnowledgeDocumentBase):
    id: int
    is_active: bool
    version: int
    created_at: datetime
    updated_at: datetime
    last_synced_at: Optional[datetime] = None