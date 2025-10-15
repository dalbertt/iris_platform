from sqlalchemy.orm import Session
from sqlalchemy import and_
from app.models.knowledge import KnowledgeDocument
from app.services.rag_service import rag_service
from typing import List, Optional
from datetime import datetime
import logging

_logger = logging.getLogger(__name__)

class KnowledgeService:
    
    @staticmethod
    def create_knowledge_document(
        db: Session,
        business_id: int,
        title: str,
        content: str,
        category: str,
        tags: List[str] = None,
        priority: int = 1
    ) -> KnowledgeDocument:
        """Crea un nuevo documento de conocimiento y lo sincroniza al RAG"""
        
        knowledge_doc = KnowledgeDocument(
            business_id=business_id,
            title=title,
            content=content,
            category=category,
            tags=tags or [],
            priority=priority
        )
        
        db.add(knowledge_doc)
        db.commit()
        db.refresh(knowledge_doc)
        
        # Sincronizar automáticamente al RAG
        rag_service.sync_knowledge_to_vector_db(knowledge_doc)
        
        # Actualizar timestamp de sincronización
        knowledge_doc.last_synced_at = datetime.now()
        db.commit()
        
        _logger.info(f"Documento de conocimiento '{title}' creado para negocio {business_id}")
        return knowledge_doc
    
    @staticmethod
    def update_knowledge_document(
        db: Session,
        document_id: int,
        **updates
    ) -> Optional[KnowledgeDocument]:
        """Actualiza documento y re-sincroniza al RAG"""
        
        document = db.query(KnowledgeDocument).filter(
            KnowledgeDocument.id == document_id
        ).first()
        
        if not document:
            return None
        
        # Incrementar versión si cambió el contenido
        if 'content' in updates or 'title' in updates:
            document.version += 1
        
        # Aplicar cambios
        for field, value in updates.items():
            setattr(document, field, value)
        
        document.updated_at = datetime.now()
        db.commit()
        
        # Re-sincronizar al RAG (esto eliminará la versión anterior automáticamente)
        rag_service.sync_knowledge_to_vector_db(document)
        
        document.last_synced_at = datetime.now()
        db.commit()
        
        _logger.info(f"Documento de conocimiento {document_id} actualizado y re-sincronizado")
        return document
    
    @staticmethod
    def delete_knowledge_document(db: Session, document_id: int, business_id: int) -> bool:
        """Elimina documento del DB y del vector store"""
        
        document = db.query(KnowledgeDocument).filter(
            and_(
                KnowledgeDocument.id == document_id,
                KnowledgeDocument.business_id == business_id
            )
        ).first()
        
        if not document:
            return False
        
        # Eliminar del vector store primero
        rag_service.remove_knowledge_from_vector_db(document_id, business_id)
        
        # Eliminar del PostgreSQL
        db.delete(document)
        db.commit()
        
        _logger.info(f"Documento de conocimiento {document_id} eliminado completamente")
        return True
    
    @staticmethod
    def sync_all_knowledge_to_rag(db: Session, business_id: int):
        """Re-sincroniza todos los documentos de conocimiento de un negocio"""
        
        documents = db.query(KnowledgeDocument).filter(
            and_(
                KnowledgeDocument.business_id == business_id,
                KnowledgeDocument.is_active == True
            )
        ).all()
        
        success_count = 0
        for doc in documents:
            try:
                rag_service.sync_knowledge_to_vector_db(doc)
                doc.last_synced_at = datetime.now()
                success_count += 1
            except Exception as e:
                _logger.error(f"Error sincronizando documento {doc.id}: {e}")
        
        db.commit()
        _logger.info(f"Sincronizados {success_count}/{len(documents)} documentos para negocio {business_id}")
        return success_count

knowledge_service = KnowledgeService()