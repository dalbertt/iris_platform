# Schemas para operaciones en lote
from pydantic import BaseModel
from typing import List, Dict, Any
from app.models.service import ServiceStatus

class BulkStatusUpdate(BaseModel):
    service_ids: List[int]
    new_status: ServiceStatus
    
class BulkServiceResponse(BaseModel):
    success: List[int]
    failed: List[Dict[str, Any]]
    message: str

class ServiceStatsResponse(BaseModel):
    total_services: int
    active_services: int
    inactive_services: int
    suspended_services: int
    by_category: Dict[str, int]
    by_type: Dict[str, int]
    featured_services: int