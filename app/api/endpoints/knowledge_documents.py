from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_database
from app.services.knowledge_service import knowledge_service
from app.schemas.knowledge_document import KnowledgeDocumentCreate, KnowledgeDocumentResponse, KnowledgeDocumentUpdate
from app.models.knowledge import KnowledgeDocument
from typing import List

router = APIRouter(tags=["Knowledge Documents"])

@router.post("/knowledge/", response_model=KnowledgeDocumentResponse)
async def create_knowledge_document(
    knowledge: KnowledgeDocumentCreate,
    db: Session = Depends(get_database)
):
    """Crear nuevo documento de base de conocimiento"""
    return knowledge_service.create_knowledge_document(
        db=db,
        business_id=knowledge.business_id,
        title=knowledge.title,
        content=knowledge.content,
        category=knowledge.category,
        tags=knowledge.tags,
        priority=knowledge.priority
    )

@router.get("/knowledge/{business_id}", response_model=List[KnowledgeDocumentResponse])
async def list_knowledge_documents(
    business_id: int,
    category: str = None,
    db: Session = Depends(get_database)
):
    """Listar documentos de conocimiento de un negocio"""
    query = db.query(KnowledgeDocument).filter(KnowledgeDocument.business_id == business_id)
    
    if category:
        query = query.filter(KnowledgeDocument.category == category)
    
    return query.filter(KnowledgeDocument.is_active == True).all()

@router.put("/knowledge/{document_id}", response_model=KnowledgeDocumentResponse)
async def update_knowledge_document(
    document_id: int,
    updates: KnowledgeDocumentUpdate,
    db: Session = Depends(get_database)
):
    """Actualizar documento de conocimiento"""
    result = knowledge_service.update_knowledge_document(
        db=db,
        document_id=document_id,
        **updates.dict(exclude_unset=True)
    )
    
    if not result:
        raise HTTPException(status_code=404, detail="Documento no encontrado")
    
    return result

@router.delete("/knowledge/{document_id}")
async def delete_knowledge_document(
    document_id: int,
    business_id: int,
    db: Session = Depends(get_database)
):
    """Eliminar documento de conocimiento"""
    success = knowledge_service.delete_knowledge_document(db, document_id, business_id)
    
    if not success:
        raise HTTPException(status_code=404, detail="Documento no encontrado")
    
    return {"message": "Documento eliminado exitosamente"}

@router.post("/knowledge/sync/{business_id}")
async def sync_business_knowledge(
    business_id: int,
    db: Session = Depends(get_database)
):
    """Re-sincronizar toda la base de conocimiento de un negocio"""
    count = knowledge_service.sync_all_knowledge_to_rag(db, business_id)
    return {"message": f"Sincronizados {count} documentos", "synced_count": count}