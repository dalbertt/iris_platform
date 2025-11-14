"""
Appointment Button Resolver - Resuelve decisiones del LLM a botones concretos
Responsabilidades:
- Conectar decisiones de UI del LLM con queries a base de datos
- Resolver nombres de servicios mencionados a IDs reales
- Construir botones concretos usando AppointmentUIBuilder
- Reutilizable desde unified_conversation_service
"""

import logging
from typing import Dict, Optional, List
from sqlalchemy.orm import Session
from datetime import datetime

from app.database import get_database
from app.models import Service, EmployeeService, Employee
from app.models.employee import EmployeeStatus
from app.services.appointment_ui_builder import appointment_ui_builder
from app.services.appointment_service import AppointmentManagementService

_logger = logging.getLogger(__name__)


class AppointmentButtonResolver:
    """Resuelve acciones de UI del LLM a botones concretos de Telegram"""
    
    @staticmethod
    async def resolve_ui_action_to_buttons(
        ui_action_type: str,
        business_id: int,
        service_id: Optional[int] = None,
        service_name: Optional[str] = None,
        employee_id: Optional[int] = None,
        date_str: Optional[str] = None
    ) -> Optional[Dict]:
        """
        Resuelve una acción de UI a botones inline concretos
        
        Args:
            ui_action_type: Tipo de acción (show_service_selection, show_employee_selection, etc.)
            business_id: ID del negocio
            service_id: ID del servicio (si aplica)
            service_name: Nombre del servicio mencionado (para resolver si no hay ID)
            employee_id: ID del empleado (si aplica)
            date_str: Fecha seleccionada (si aplica)
        
        Returns:
            Dict con inline_keyboard o None si no se requieren botones
        """
        try:
            if ui_action_type == "show_service_selection":
                return await AppointmentButtonResolver._resolve_service_selection(business_id)
            
            elif ui_action_type == "show_employee_selection":
                # Resolver service_id si solo tenemos service_name
                if not service_id and service_name:
                    service_id = await AppointmentButtonResolver._resolve_service_id(
                        service_name, business_id
                    )
                
                if service_id:
                    return await AppointmentButtonResolver._resolve_employee_selection(
                        service_id, business_id
                    )
                else:
                    _logger.warning(f"No se pudo resolver service_id para: {service_name}")
                    return None
            
            elif ui_action_type == "show_date_selection":
                # Este típicamente se maneja en callbacks, pero podría llamarse desde LLM
                if service_id:
                    return appointment_ui_builder.build_date_selection_buttons(
                        service_id=service_id,
                        employee_id=employee_id
                    )
                else:
                    _logger.warning("show_date_selection requiere service_id")
                    return None
            
            elif ui_action_type == "none":
                return None
            
            else:
                _logger.warning(f"Tipo de UI action no reconocido: {ui_action_type}")
                return None
                
        except Exception as e:
            _logger.error(f"Error resolviendo UI action {ui_action_type}: {e}", exc_info=True)
            return None
    
    @staticmethod
    async def _resolve_service_selection(business_id: int) -> Optional[Dict]:
        """Obtiene servicios activos y construye botones"""
        try:
            db = next(get_database())
            
            services = db.query(Service).filter(
                Service.business_id == business_id,
                Service.status == "ACTIVE",
                Service.requires_appointment == True
            ).order_by(Service.category, Service.name).all()
            
            db.close()
            
            if not services:
                _logger.warning(f"No hay servicios activos para business {business_id}")
                return None
            
            return appointment_ui_builder.build_service_selection_buttons(
                services=services,
                business_id=business_id
            )
            
        except Exception as e:
            _logger.error(f"Error obteniendo servicios: {e}")
            return None
    
    @staticmethod
    async def _resolve_employee_selection(service_id: int, business_id: int) -> Optional[Dict]:
        """Obtiene empleados disponibles para un servicio y construye botones"""
        try:
            from sqlalchemy.orm import joinedload
            
            db = next(get_database())
            
            # Obtener empleados que pueden prestar este servicio
            employee_services = db.query(EmployeeService).join(Employee).filter(
                EmployeeService.service_id == service_id,
                EmployeeService.business_id == business_id,
                EmployeeService.is_active == True,
                Employee.status == EmployeeStatus.ACTIVE
            ).options(joinedload(EmployeeService.employee)).all()
            
            db.close()
            
            if not employee_services:
                _logger.warning(f"No hay empleados disponibles para servicio {service_id}")
                return None
            
            return appointment_ui_builder.build_employee_selection_buttons(
                employee_services=employee_services,
                service_id=service_id
            )
            
        except Exception as e:
            _logger.error(f"Error obteniendo empleados: {e}")
            return None
    
    @staticmethod
    async def _resolve_service_id(service_name: str, business_id: int) -> Optional[int]:
        """Resuelve nombre de servicio mencionado por el LLM a ID real"""
        try:
            from sqlalchemy import and_
            
            db = next(get_database())
            
            # Buscar servicio por nombre similar (case insensitive)
            service = db.query(Service).filter(
                and_(
                    Service.business_id == business_id,
                    Service.name.ilike(f"%{service_name}%"),
                    Service.status == "ACTIVE"
                )
            ).first()
            
            db.close()
            
            if service:
                _logger.info(f"Servicio resuelto: '{service_name}' → ID {service.id} ({service.name})")
                return service.id
            else:
                _logger.warning(f"No se encontró servicio para: {service_name}")
                return None
                
        except Exception as e:
            _logger.error(f"Error resolviendo service_id: {e}")
            return None


# Instancia global
appointment_button_resolver = AppointmentButtonResolver()
