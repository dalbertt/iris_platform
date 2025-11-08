from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.services.rag_service import rag_service, sync_availability_to_rag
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


class SyncAvailabilityResponse(BaseModel):
    business_id: int
    message: str
    total_services: int
    total_slots: int


@router.post("/sync-availability/{business_id}", response_model=SyncAvailabilityResponse)
def sync_business_availability(business_id: int, db: Session = Depends(get_database)):
    """
    Sincroniza resumen de disponibilidad semanal del negocio al RAG.
    
    Este endpoint:
    1. Genera resumen de disponibilidad para todos los servicios activos
    2. Crea documentos optimizados para embeddings
    3. Sincroniza a ChromaDB para búsquedas semánticas
    
    Útil para:
    - Sincronización manual después de cambios masivos en horarios
    - Re-sincronización semanal (puede configurarse como cron job)
    - Testing de disponibilidad en RAG
    """
    try:
        _logger.info(f"Iniciando sincronización de disponibilidad para negocio {business_id}")
        
        # Importar aquí para evitar circular imports
        from app.services.appointment_service import AppointmentManagementService
        
        # Generar resumen de disponibilidad
        availability_summary = AppointmentManagementService._generate_availability_summary(
            business_id=business_id,
            db=db
        )
        
        if not availability_summary.get("services"):
            return SyncAvailabilityResponse(
                business_id=business_id,
                message="No hay servicios con disponibilidad para sincronizar",
                total_services=0,
                total_slots=0
            )
        
        # Sincronizar al RAG
        sync_availability_to_rag(business_id=business_id, db_session=db)
        
        # Calcular métricas
        total_services = len(availability_summary["services"])
        total_slots = sum(s["total_weekly_slots"] for s in availability_summary["services"])
        
        _logger.info(
            f"✅ Disponibilidad sincronizada: {total_services} servicios, "
            f"{total_slots} slots semanales totales"
        )
        
        return SyncAvailabilityResponse(
            business_id=business_id,
            message=f"Disponibilidad sincronizada exitosamente",
            total_services=total_services,
            total_slots=total_slots
        )
        
    except ValueError as e:
        _logger.error(f"Error de validación: {str(e)}")
        raise HTTPException(status_code=404, detail=str(e))
    
    except Exception as e:
        _logger.error(f"Error sincronizando disponibilidad: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Error interno: {str(e)}"
        )