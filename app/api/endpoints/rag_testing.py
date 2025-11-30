from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.services.rag_service import rag_service
from app.database import get_database
import logging

_logger = logging.getLogger(__name__)

router = APIRouter(prefix="/rag-test", tags=["RAG Testing"])

class QueryRequest(BaseModel):
    query: str
    business_id: int

class QueryResponse(BaseModel):
    query: str
    business_id: int
    results: list
    total_results: int

@router.post("/query", response_model=QueryResponse)
def test_rag_query(request: QueryRequest):
    """
    Endpoint de testing para probar queries RAG directamente.
    Útil para validar que los servicios se están recuperando correctamente.
    """
    try:
        vector_store = rag_service.get_vector_store(request.business_id)
        
        if not vector_store:
            raise HTTPException(
                status_code=404,
                detail=f"Vector store not found for business {request.business_id}"
            )
        
        # Realizar búsqueda semántica
        results = vector_store.similarity_search(
            request.query,
            k=5  # Top 5 resultados
        )
        
        # Formatear resultados
        formatted_results = []
        for doc in results:
            formatted_results.append({
                "content": doc.page_content,
                "metadata": doc.metadata,
                "type": doc.metadata.get("type", "unknown")
            })
        
        _logger.info(f"RAG Query: '{request.query}' for business {request.business_id} returned {len(results)} results")
        
        return QueryResponse(
            query=request.query,
            business_id=request.business_id,
            results=formatted_results,
            total_results=len(results)
        )
        
    except Exception as e:
        _logger.error(f"Error in RAG query: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )