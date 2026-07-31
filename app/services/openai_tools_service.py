"""
OpenAI Tools Service - Definición y ejecución de herramientas para agente conversacional

Este servicio define las herramientas (tools) que el LLM puede ejecutar para
realizar acciones determinísticas como verificar disponibilidad, agendar citas, etc.

FILOSOFÍA DE DISEÑO:
- Tools = Acciones determinísticas (queries/writes a la BD)
- LLM = Conversación + análisis de cliente (stage/persona)
- Separación clara: LLM decide CUÁNDO usar tools, pero NO inventa datos
"""

import logging
import json
from datetime import datetime, date, time, timedelta
from typing import Dict, List, Optional, Any
from decimal import Decimal
from app.models.employee import EmployeeStatus
from sqlalchemy.orm import Session

from app.services.appointment_service import AppointmentManagementService
from app.services.order_service import OrderService
from app.services.rag_service import RAGService
from app.models import Service, Employee, Business
from app.models.product import Product, ProductStatus
from app.models.order import Order
from app.models.service import ServiceStatus
from app.schemas.appointment import AppointmentCreate
from app.schemas.order import OrderCreate, OrderItemCreate

_logger = logging.getLogger(__name__)


# ============================================================================
# DEFINICIONES DE TOOLS (JSON Schema para OpenAI)
# ============================================================================

APPOINTMENT_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "check_availability",
            "description": """Verifica si un horario específico está disponible para agendar una cita.
            
CUÁNDO USAR:
- Cliente menciona fecha/hora específica: "quiero cita el martes a las 3pm"
- Cliente pregunta si un horario está libre: "¿está disponible mañana a las 10?"

IMPORTANTE: SIEMPRE usa esta herramienta ANTES de agendar cualquier cita.
NO registres citas basándote en "razonamiento", usa los datos reales de esta herramienta.""",
            "parameters": {
                "type": "object",
                "properties": {
                    "service_name": {
                        "type": "string",
                        "description": "Nombre del servicio solicitado (ej: 'Limpieza Facial', 'Manicure', 'Corte de Cabello')"
                    },
                    "date": {
                        "type": "string",
                        "description": "Fecha solicitada en formato YYYY-MM-DD. Si el cliente dice 'mañana', calcula la fecha exacta."
                    },
                    "time": {
                        "type": "string",
                        "description": "Hora solicitada en formato HH:MM de 24 horas (ej: '15:00', '09:30')"
                    },
                    "employee_name": {
                        "type": "string",
                        "description": "Nombre del profesional preferido por el cliente (opcional). Solo incluir si el cliente lo menciona explícitamente."
                    }
                },
                "required": ["service_name", "date", "time"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_available_slots",
            "description": """Obtiene TODOS los horarios disponibles para un servicio en una fecha o rango de fechas.

CUÁNDO USAR:
- Cliente pregunta qué horarios hay: "¿qué horarios tienen?"
- check_availability retornó available=false: ofrecer alternativas reales
- Cliente dice "cualquier hora" o "cuando tengan disponible"
- Cliente pregunta por "la próxima semana" o "varios días": usa date_from y date_to

🆕 OPTIMIZACIÓN: Si necesitas buscar en varios días, USA date_from y date_to en UNA SOLA LLAMADA.
Ejemplo: en lugar de 5 llamadas (lunes, martes, miércoles, jueves, viernes), usa date_from='2025-12-16' y date_to='2025-12-20'.

Esta herramienta retorna la lista completa de horarios libres con el profesional asignado.""",
            "parameters": {
                "type": "object",
                "properties": {
                    "service_name": {
                        "type": "string",
                        "description": "Nombre del servicio"
                    },
                    "date": {
                        "type": "string",
                        "description": "Fecha específica en formato YYYY-MM-DD (usar SOLO para consultas de un día)"
                    },
                    "date_from": {
                        "type": "string",
                        "description": "Fecha inicial del rango en formato YYYY-MM-DD (usar para consultas de varios días)"
                    },
                    "date_to": {
                        "type": "string",
                        "description": "Fecha final del rango en formato YYYY-MM-DD (usar para consultas de varios días)"
                    },
                    "employee_name": {
                        "type": "string",
                        "description": "Filtrar solo slots de este profesional (opcional)"
                    }
                },
                "required": ["service_name"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_appointment",
            "description": """Registra una cita en el sistema (queda en estado PENDIENTE — el negocio la confirmará o cancelará manualmente).

REGLAS CRÍTICAS:
1. SOLO usa esta herramienta DESPUÉS de:
   - check_availability retornó available=true
   - El cliente confirmó EXPLÍCITAMENTE que quiere agendar (ej: "sí", "dale", "perfecto")
   
2. NO uses esta herramienta si:
   - El cliente solo pregunta ("¿puedo?", "¿hay espacio?")
   - check_availability aún no se ejecutó
   - available=false en el último check

3. Si falta información (nombre/teléfono), PREGUNTA antes de ejecutar.
4. NO uses esta herramienta si el cliente solo dio el nombre pero no su número.

Esta herramienta crea el registro en la base de datos y es IRREVERSIBLE.
IMPORTANTE: La cita queda PENDIENTE. NO le digas al cliente que está "confirmada" — dile que está "agendada" y que el negocio la confirmará.""",
            "parameters": {
                "type": "object",
                "properties": {
                    "service_name": {
                        "type": "string",
                        "description": "Nombre del servicio a agendar"
                    },
                    "date": {
                        "type": "string",
                        "description": "Fecha de la cita en formato YYYY-MM-DD"
                    },
                    "time": {
                        "type": "string",
                        "description": "Hora de la cita en formato HH:MM"
                    },
                    "client_name": {
                        "type": "string",
                        "description": "Nombre completo del cliente"
                    },
                    "client_phone": {
                        "type": "string",
                        "description": "Número de teléfono del cliente (obligatorio)"
                    },
                    "employee_name": {
                        "type": "string",
                        "description": "Profesional solicitado (opcional, se asignará automáticamente si no se especifica)"
                    }
                },
                "required": ["service_name", "date", "time", "client_name", "client_phone"]
            }
        }
    }
]


# ============================================================================
# PRODUCT TOOLS - Herramientas para gestión de productos y pedidos
# ============================================================================

PRODUCT_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_products",
            "description": """Busca productos en el catálogo del negocio.
            
CUÁNDO USAR:
- Cliente pregunta por productos: "¿tienen vestidos?", "qué productos venden?"
- Cliente busca algo específico: "quiero un iPhone azul", "busco camisetas"
- Cliente pregunta por precio, variantes, disponibilidad de productos
- Cliente dice "muéstrame el catálogo"

Retorna lista de productos activos con nombre, precio, variantes disponibles y estado.""",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Término de búsqueda (ej: 'vestido', 'iPhone', 'camiseta roja')"
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Número máximo de resultados a retornar (default: 5)",
                        "default": 5
                    }
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_order",
            "description": """Crea un pedido confirmado en el sistema.

REGLAS CRÍTICAS:
1. SOLO usar DESPUÉS de:
   - Cliente confirmó EXPLÍCITAMENTE: "sí quiero comprar", "confirma el pedido", "dale"
   - Se ejecutó search_products para verificar productos disponibles
   - Se capturaron TODOS los datos obligatorios

2. Datos OBLIGATORIOS:
   - product_items: Lista con product_id, quantity, variant_selection
   - client_name: Nombre del cliente
   - contact_phone: Teléfono de contacto
   - Si requires_delivery=true: delivery_zone_name y delivery_address

3. NO usar si:
   - Cliente solo pregunta: "¿cuánto cuesta?", "¿tienen disponible?"
   - Falta información crítica (nombre, teléfono, dirección)
   - Cliente no confirmó explícitamente

Esta herramienta crea el pedido en BD, calcula el total y notifica al negocio.""",
            "parameters": {
                "type": "object",
                "properties": {
                    "product_items": {
                        "type": "array",
                        "description": "Lista de productos del pedido",
                        "items": {
                            "type": "object",
                            "properties": {
                                "product_id": {
                                    "type": "integer",
                                    "description": "ID del producto"
                                },
                                "quantity": {
                                    "type": "integer",
                                    "description": "Cantidad solicitada"
                                },
                                "variant_selection": {
                                    "type": "object",
                                    "description": "Variantes seleccionadas (ej: {'talla': 'M', 'color': 'Rojo'})"
                                }
                            },
                            "required": ["product_id", "quantity"]
                        }
                    },
                    "client_name": {
                        "type": "string",
                        "description": "Nombre completo del cliente"
                    },
                    "contact_phone": {
                        "type": "string",
                        "description": "Teléfono de contacto del cliente"
                    },
                    "requires_delivery": {
                        "type": "boolean",
                        "description": "Si requiere entrega a domicilio (true) o es pickup en tienda (false)",
                        "default": True
                    },
                    "delivery_zone_name": {
                        "type": "string",
                        "description": "Nombre de la zona de entrega (requerido si requires_delivery=true)"
                    },
                    "delivery_address": {
                        "type": "string",
                        "description": "Dirección exacta de entrega (requerido si requires_delivery=true)"
                    },
                    "notes": {
                        "type": "string",
                        "description": "Notas adicionales del cliente (opcional)"
                    }
                },
                "required": ["product_items", "client_name", "contact_phone"]
            }
        }
    }
]


# ============================================================================
# CLASE PRINCIPAL: OpenAIToolsService
# ============================================================================

class OpenAIToolsService:
    """
    Servicio que ejecuta las herramientas (tools) llamadas por el LLM
    
    Este servicio actúa como puente entre las llamadas a funciones del LLM
    y la lógica de negocio real (AppointmentManagementService, queries a BD, etc.)
    """
    
    def __init__(self, business_id: int, db: Session):
        """
        Inicializa el servicio de tools para un negocio específico
        
        Args:
            business_id: ID del negocio (para context de multi-tenancy)
            db: Sesión de base de datos SQLAlchemy
        """
        self.business_id = business_id
        self.db = db
        self.appointment_service = AppointmentManagementService
        self.order_service = OrderService
        self.rag_service = RAGService()
        
    def get_tools_definitions(self) -> List[Dict]:
        """
        Retorna las definiciones de tools para pasarlas a OpenAI API
        
        Returns:
            Lista de definiciones de tools en formato OpenAI (citas + productos)
        """
        return APPOINTMENT_TOOLS + PRODUCT_TOOLS
    
    def execute_tool(self, tool_name: str, arguments: Dict[str, Any]) -> str:
        """
        Ejecuta una herramienta y retorna el resultado como JSON string
        
        Args:
            tool_name: Nombre de la herramienta a ejecutar
            arguments: Argumentos parseados del LLM
            
        Returns:
            Resultado de la ejecución en formato JSON string
            
        Raises:
            ValueError: Si el tool_name no existe
        """
        _logger.info(f"[OpenAITools] Ejecutando {tool_name} con args: {arguments}")
        
        try:
            if tool_name == "check_availability":
                result = self._tool_check_availability(**arguments)
            elif tool_name == "get_available_slots":
                result = self._tool_get_available_slots(**arguments)
            elif tool_name == "create_appointment":
                result = self._tool_create_appointment(**arguments)
            elif tool_name == "search_products":
                result = self._tool_search_products(**arguments)
            elif tool_name == "create_order":
                result = self._tool_create_order(**arguments)
            else:
                result = {
                    "error": f"Tool '{tool_name}' no implementado",
                    "available_tools": [
                        "check_availability", "get_available_slots", "create_appointment",
                        "search_products", "create_order"
                    ]
                }
            
            _logger.info(f"[OpenAITools] Resultado de {tool_name}: {str(result)[:200]}")
            return json.dumps(result, ensure_ascii=False, default=str)
            
        except Exception as e:
            _logger.error(f"[OpenAITools] Error ejecutando {tool_name}: {e}", exc_info=True)
            return json.dumps({
                "error": str(e),
                "tool_name": tool_name,
                "success": False
            }, ensure_ascii=False)
    
    # ========================================================================
    # IMPLEMENTACIÓN DE TOOLS (Lógica de negocio real)
    # ========================================================================
    
    def _tool_check_availability(
        self,
        service_name: str,
        date: str,
        time: str,
        employee_name: Optional[str] = None
    ) -> Dict:
        """
        Verifica disponibilidad de un horario específico
        
        Esta herramienta llama a AppointmentManagementService.get_available_slots_for_service()
        y verifica si el slot específico está disponible.
        
        Returns:
            {
                "available": bool,
                "slot_status": "available" | "occupied" | "outside_hours" | "service_not_found",
                "message": str,
                "employee": str (si available=true),
                "occupied_by": dict (si occupied),
                "reason": str (si available=false)
            }
        """
        try:
            # 1. Parsear fecha y hora
            target_date = datetime.strptime(date, "%Y-%m-%d").date()
            target_time = datetime.strptime(time, "%H:%M").time()
            
            # 2. Buscar el servicio por nombre
            service = self.db.query(Service).filter(
                Service.business_id == self.business_id,
                Service.name.ilike(f"%{service_name}%"),  # Case-insensitive partial match
                Service.status == ServiceStatus.ACTIVE
            ).first()
            
            if not service:
                return {
                    "available": False,
                    "slot_status": "service_not_found",
                    "message": f"No encontramos el servicio '{service_name}'",
                    "reason": "Servicio no existe o está inactivo"
                }
            
            # 3. Obtener slots disponibles para ese día
            availability_data = self.appointment_service.get_available_slots_for_service(
                business_id=self.business_id,
                service_id=service.id,
                target_date=target_date,
                preferred_employee_id=None,  # Buscar en todos los empleados
                db=self.db
            )
            
            # 4. Verificar si el horario específico está disponible
            for employee_data in availability_data.get("employees", []):
                for slot in employee_data.get("available_slots", []):
                    slot_time_str = slot.get("time", "")
                    
                    # Comparar horarios
                    if slot_time_str == time:
                        # Verificar si el slot puede acomodar el servicio
                        is_available = slot.get("is_available", False)
                        
                        if is_available:
                            return {
                                "available": True,
                                "slot_status": "available",
                                "employee": employee_data.get("employee_name"),
                                "employee_id": employee_data.get("employee_id"),
                                "service": service.name,
                                "datetime": f"{date} {time}",
                                "duration_minutes": service.duration_minutes,
                                "message": f"Horario disponible con {employee_data.get('employee_name')}"
                            }
                        else:
                            # Slot ocupado
                            occupied_info = slot.get("occupied_by", {})
                            return {
                                "available": False,
                                "slot_status": "occupied",
                                "reason": f"El horario {time} ya está ocupado",
                                "occupied_by": occupied_info,
                                "message": "Horario no disponible"
                            }
            
            # 5. Si llegamos aquí, el horario está fuera del horario de atención
            return {
                "available": False,
                "slot_status": "outside_hours",
                "reason": f"El horario {time} está fuera del horario de atención del {date}",
                "message": "Horario fuera de operación",
                "service": service.name,
                "total_available_slots": availability_data.get("total_available_slots", 0)
            }
            
        except ValueError as e:
            return {
                "available": False,
                "slot_status": "invalid_input",
                "reason": f"Formato de fecha/hora inválido: {e}",
                "message": "Error en formato de fecha u hora"
            }
        except Exception as e:
            _logger.error(f"Error en check_availability: {e}", exc_info=True)
            return {
                "available": False,
                "slot_status": "error",
                "reason": str(e),
                "message": "Error verificando disponibilidad"
            }
    
    def _tool_get_available_slots(
        self,
        service_name: str,
        date: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        employee_name: Optional[str] = None
    ) -> Dict:
        """
        Obtiene TODOS los slots disponibles para un servicio en una fecha o rango de fechas
        🆕 Ahora soporta rangos de fechas para evitar múltiples llamadas
        
        Returns:
            Para fecha única:
            {
                "date": str,
                "day_of_week": str,
                "service": str,
                "available_slots": [...],
                "total_available": int
            }
            
            Para rango de fechas:
            {
                "date_range": {"from": str, "to": str},
                "service": str,
                "days": [
                    {
                        "date": str,
                        "day_of_week": str,
                        "available_slots": [...],
                        "total_available": int
                    }
                ],
                "total_slots_in_range": int
            }
        """
        try:
            day_name_es = {
                0: "lunes", 1: "martes", 2: "miércoles",
                3: "jueves", 4: "viernes", 5: "sábado", 6: "domingo"
            }
            
            # 1. Determinar si es fecha única o rango
            if date:
                # Modo fecha única (comportamiento original)
                target_date = datetime.strptime(date, "%Y-%m-%d").date()
                dates_to_check = [target_date]
                is_range = False
            elif date_from and date_to:
                # Modo rango de fechas
                start_date = datetime.strptime(date_from, "%Y-%m-%d").date()
                end_date = datetime.strptime(date_to, "%Y-%m-%d").date()
                
                # Generar lista de fechas
                dates_to_check = []
                current_date = start_date
                while current_date <= end_date:
                    dates_to_check.append(current_date)
                    current_date += timedelta(days=1)
                
                is_range = True
            else:
                return {
                    "error": "Debe proporcionar 'date' O 'date_from'+'date_to'",
                    "message": "Parámetros inválidos"
                }
            
            # Para fecha única, usar comportamiento original
            if not is_range:
                target_date = dates_to_check[0]
                day_week = day_name_es.get(target_date.weekday(), "desconocido")
                
                # 2. Buscar servicio
                service = self.db.query(Service).filter(
                    Service.business_id == self.business_id,
                    Service.name.ilike(f"%{service_name}%"),
                    Service.status == ServiceStatus.ACTIVE
                ).first()
                
                if not service:
                    return {
                        "date": date,
                        "day_of_week": day_week,
                        "service": service_name,
                        "available_slots": [],
                        "total_available": 0,
                        "error": "Servicio no encontrado",
                        "message": f"No encontramos el servicio '{service_name}'"
                    }
                
                # 3. Obtener availability del servicio
                availability_data = self.appointment_service.get_available_slots_for_service(
                    business_id=self.business_id,
                    service_id=service.id,
                    target_date=target_date,
                    preferred_employee_id=None,
                    db=self.db
                )
                
                # 4. Consolidar slots de todos los empleados
                all_slots = []
                for employee_data in availability_data.get("employees", []):
                    employee_name_result = employee_data.get("employee_name")
                    
                    for slot in employee_data.get("available_slots", []):
                        if slot.get("is_available", False):
                            all_slots.append({
                                "time": slot.get("time"),
                                "employee": employee_name_result,
                                "employee_id": employee_data.get("employee_id"),
                                "duration_minutes": slot.get("duration_minutes", service.duration_minutes),
                                "slot_id": slot.get("slot_id")
                            })
                
                # 5. Ordenar por hora
                all_slots.sort(key=lambda x: x["time"])
                
                return {
                    "date": date,
                    "day_of_week": day_week,
                    "service": service.name,
                    "available_slots": all_slots,
                    "total_available": len(all_slots),
                    "message": f"Encontrados {len(all_slots)} horarios disponibles para {service.name} el {day_week} {date}"
                }
            
            # MODO RANGO DE FECHAS - Búsqueda optimizada en múltiples días
            # 2. Buscar servicio
            service = self.db.query(Service).filter(
                Service.business_id == self.business_id,
                Service.name.ilike(f"%{service_name}%"),
                Service.status == ServiceStatus.ACTIVE
            ).first()
            
            if not service:
                return {
                    "date_range": {"from": date_from, "to": date_to},
                    "service": service_name,
                    "days": [],
                    "total_slots_in_range": 0,
                    "error": "Servicio no encontrado",
                    "message": f"No encontramos el servicio '{service_name}'"
                }
            
            # 3. Obtener availability para cada fecha del rango
            days_data = []
            total_slots_count = 0
            
            for check_date in dates_to_check:
                day_week = day_name_es.get(check_date.weekday(), "desconocido")
                
                availability_data = self.appointment_service.get_available_slots_for_service(
                    business_id=self.business_id,
                    service_id=service.id,
                    target_date=check_date,
                    preferred_employee_id=None,
                    db=self.db
                )
                
                # Consolidar slots del día
                day_slots = []
                for employee_data in availability_data.get("employees", []):
                    employee_name_result = employee_data.get("employee_name")
                    
                    for slot in employee_data.get("available_slots", []):
                        if slot.get("is_available", False):
                            day_slots.append({
                                "time": slot.get("time"),
                                "employee": employee_name_result,
                                "employee_id": employee_data.get("employee_id"),
                                "duration_minutes": slot.get("duration_minutes", service.duration_minutes),
                                "slot_id": slot.get("slot_id")
                            })
                
                day_slots.sort(key=lambda x: x["time"])
                total_slots_count += len(day_slots)
                
                days_data.append({
                    "date": check_date.strftime("%Y-%m-%d"),
                    "day_of_week": day_week,
                    "available_slots": day_slots,
                    "total_available": len(day_slots)
                })
            
            return {
                "date_range": {"from": date_from, "to": date_to},
                "service": service.name,
                "days": days_data,
                "total_slots_in_range": total_slots_count,
                "message": f"Encontrados {total_slots_count} horarios disponibles para {service.name} entre {date_from} y {date_to} ({len(dates_to_check)} días)"
            }
            
        except Exception as e:
            _logger.error(f"Error en get_available_slots: {e}", exc_info=True)
            return {
                "date": date,
                "service": service_name,
                "available_slots": [],
                "total_available": 0,
                "error": str(e),
                "message": "Error obteniendo horarios disponibles"
            }
    
    def _tool_create_appointment(
        self,
        service_name: str,
        date: str,
        time: str,
        client_name: str,
        customer_id: Optional[int] = None,
        client_phone: Optional[str] = None,
        employee_name: Optional[str] = None
    ) -> Dict:
        """
        Registra una cita en el sistema (estado: pendiente de confirmación por el negocio)
        
        IMPORTANTE: Esta herramienta hace un INSERT real en la base de datos.
        Solo debe ejecutarse cuando:
        1. check_availability retornó available=true
        2. Cliente confirmó explícitamente
        
        Args:
            service_name: Nombre del servicio
            date: Fecha en formato YYYY-MM-DD
            time: Hora en formato HH:MM
            client_name: Nombre del cliente
            customer_id: ID del cliente (inyectado automáticamente)
            client_phone: Teléfono del cliente
            employee_name: Nombre del empleado preferido (opcional)
        
        Returns:
            {
                "success": bool,
                "appointment_id": int,
                "confirmation_code": str,
                "message": str,
                "details": {...}
            }
        """
        try:
            client_name = client_name.strip()
            client_phone = client_phone.strip() if client_phone else ""

            if not client_phone:
                return {
                    "success": False,
                    "error": "missing_client_phone",
                    "message": "No puedo agendar la cita todavía porque falta el número de teléfono del cliente. Pídelo antes de ejecutar create_appointment."
                }

            # 1. Parsear fecha y hora
            target_date = datetime.strptime(date, "%Y-%m-%d").date()
            target_time = datetime.strptime(time, "%H:%M").time()
            appointment_datetime = datetime.combine(target_date, target_time)
            
            # 2. Buscar servicio
            service = self.db.query(Service).filter(
                Service.business_id == self.business_id,
                Service.name.ilike(f"%{service_name}%"),
                Service.status == ServiceStatus.ACTIVE
            ).first()
            
            if not service:
                return {
                    "success": False,
                    "error": "service_not_found",
                    "message": f"No se pudo crear la cita: servicio '{service_name}' no encontrado"
                }
            
            # 3. Buscar empleado (si se especificó)
            employee_id = None
            if employee_name:
                employee = self.db.query(Employee).filter(
                    Employee.business_id == self.business_id,
                    Employee.full_name == employee_name,
                    Employee.status == EmployeeStatus.ACTIVE
                ).first()
                if employee:
                    employee_id = employee.id
            
            # 4. RE-VERIFICAR disponibilidad (seguridad)
            # Esto previene race conditions si dos clientes intentan agendar simultáneamente
            verification = self._tool_check_availability(
                service_name=service_name,
                date=date,
                time=time,
                employee_name=employee_name
            )
            
            if not verification.get("available", False):
                return {
                    "success": False,
                    "error": "slot_no_longer_available",
                    "message": "Lo siento, el horario ya no está disponible. Alguien más lo reservó justo ahora.",
                    "verification": verification
                }
            
            # 5. Crear la cita usando AppointmentManagementService
            appointment_data = AppointmentCreate(
                business_id=self.business_id,
                service_id=service.id,
                user_id=customer_id if customer_id else 1,  # Usar customer_id o fallback a 1
                employee_id=employee_id,
                appointment_datetime=appointment_datetime,
                duration_minutes=service.duration_minutes,
                notes="",
                client_name=client_name,
                client_phone=client_phone,
                client_email=""
            )
            
            appointment = self.appointment_service.create_appointment(
                appointment_data=appointment_data,
                db=self.db
            )
            
            # 6. 🆕 Crear notificación in-app para los administradores
            from app.services.notification_service import NotificationService
            from app.models.notification import NotificationType
            
            employee_name = verification.get("employee", "Asignado automáticamente")
            
            NotificationService.create_notification(
                business_id=self.business_id,
                notification_type=NotificationType.NEW_APPOINTMENT,
                title="Nueva cita registrada",
                message=f"{client_name} agendó {service.name} para el {date} a las {time} con {employee_name}",
                reference_id=appointment.id,
                reference_type="appointment",
                db=self.db
            )
            
            # 7. Generar código de confirmación
            confirmation_code = f"CONF-{appointment.id:06d}"

            # 8. Leer campos de post-agendamiento del negocio
            business = self.db.query(Business).filter(Business.id == self.business_id).first()
            
            return {
                "success": True,
                "appointment_id": appointment.id,
                "confirmation_code": confirmation_code,
                "message": f"¡Cita agendada! Código: {confirmation_code}",
                "details": {
                    "client_name": client_name,
                    "service": service.name,
                    "date": date,
                    "time": time,
                    "employee": verification.get("employee", "Asignado automáticamente"),
                    "duration_minutes": service.duration_minutes,
                    "status": "pending"
                },
                "post_booking_message": business.post_booking_message if business else None,
                "payment_account_number": business.payment_account_number if business else None,
            }
            
        except ValueError as e:
            return {
                "success": False,
                "error": "validation_error",
                "message": f"Error de validación: {e}"
            }
        except Exception as e:
            _logger.error(f"Error en create_appointment: {e}", exc_info=True)
            return {
                "success": False,
                "error": "creation_failed",
                "message": f"Error creando la cita: {e}"
            }    
    # ========================================================================
    # IMPLEMENTACIÓN DE PRODUCT TOOLS (Lógica de negocio de productos)
    # ========================================================================
    
    def _tool_search_products(
        self,
        query: str,
        limit: int = 5
    ) -> Dict:
        """
        Busca productos en el catálogo usando ChromaDB.
        
        Args:
            query: Término de búsqueda
            limit: Número máximo de resultados
            
        Returns:
            {
                "products": [...],
                "total_found": int,
                "query": str
            }
        """
        try:
            # Buscar en ChromaDB usando RAGService
            collection_name = f"products_{self.business_id}"
            
            # Verificar si el negocio tiene productos
            products_count = self.db.query(Product).filter(
                Product.business_id == self.business_id,
                Product.status == ProductStatus.ACTIVE
            ).count()
            
            if products_count == 0:
                return {
                    "products": [],
                    "total_found": 0,
                    "query": query,
                    "message": "No hay productos disponibles en este momento"
                }
            
            # Buscar usando ChromaDB con el método del RAG service
            _logger.info(f"[search_products] Buscando '{query}' en collection {collection_name}")
            
            # TODO: Mejorar con búsqueda vectorial de ChromaDB cuando esté disponible
            # Por ahora usamos búsqueda SQL simple como fallback (solo en campos text)
            from sqlalchemy import or_
            
            products = self.db.query(Product).filter(
                Product.business_id == self.business_id,
                Product.status == ProductStatus.ACTIVE,
                or_(
                    Product.name.ilike(f"%{query}%"),
                    Product.description.ilike(f"%{query}%")
                )
            ).limit(limit).all()
            
            # Formatear resultados para el LLM
            products_data = []
            for product in products:
                products_data.append({
                    "id": product.id,
                    "name": product.name,
                    "description": product.description or "",
                    "price": float(product.price),
                    "variants": product.variants or [],
                    "status": product.status.value,
                    "is_featured": product.is_featured,
                    "image_url": product.image_url or None
                })
            
            return {
                "products": products_data,
                "total_found": len(products_data),
                "query": query,
                "message": f"Encontrados {len(products_data)} productos" if products_data else "No se encontraron productos"
            }
            
        except Exception as e:
            _logger.error(f"Error en search_products: {e}", exc_info=True)
            return {
                "products": [],
                "total_found": 0,
                "query": query,
                "error": str(e),
                "message": "Error buscando productos"
            }
    
    def _tool_create_order(
        self,
        product_items: List[Dict],
        client_name: str,
        contact_phone: str,
        customer_id: Optional[int] = None,
        requires_delivery: bool = True,
        delivery_zone_name: Optional[str] = None,
        delivery_address: Optional[str] = None,
        notes: Optional[str] = None
    ) -> Dict:
        """
        Crea una orden/pedido confirmado en el sistema.
        
        IMPORTANTE: Esta herramienta hace un INSERT real en la base de datos.
        Solo debe ejecutarse cuando:
        1. Cliente confirmó explícitamente la compra
        2. Se capturaron todos los datos obligatorios
        
        Args:
            product_items: Lista de productos [{product_id, quantity, variant_selection}]
            client_name: Nombre completo del cliente
            contact_phone: Teléfono de contacto
            customer_id: ID del cliente (inyectado automáticamente)
            requires_delivery: Si requiere entrega a domicilio
            delivery_zone_name: Nombre de la zona de entrega (requerido si requires_delivery=True)
            delivery_address: Dirección exacta de entrega (requerido si requires_delivery=True)
            notes: Notas adicionales del cliente
            
        Returns:
            {
                "success": bool,
                "order_id": int,
                "confirmation_code": str,
                "summary": {...},
                "message": str
            }
        """
        try:
            # 1. Validar datos obligatorios
            if not product_items or len(product_items) == 0:
                return {
                    "success": False,
                    "error": "no_products",
                    "message": "Debe especificar al menos un producto"
                }
            
            if requires_delivery:
                if not delivery_zone_name:
                    return {
                        "success": False,
                        "error": "missing_delivery_zone",
                        "message": "Debe especificar la zona de entrega"
                    }
                if not delivery_address:
                    return {
                        "success": False,
                        "error": "missing_delivery_address",
                        "message": "Debe especificar la dirección de entrega"
                    }
            
            # 2. Construir OrderItemCreate para cada producto
            order_items = []
            for item in product_items:
                order_items.append(OrderItemCreate(
                    product_id=item.get("product_id"),
                    quantity=item.get("quantity"),
                    variant_selection=item.get("variant_selection")
                ))
            
            # 3. Construir OrderCreate
            order_data = OrderCreate(
                business_id=self.business_id,
                customer_id=customer_id,  # Usar customer_id (FK relacional)
                customer_name=client_name,
                order_items=order_items,
                contact_phone=contact_phone,
                requires_delivery=requires_delivery,
                delivery_zone_name=delivery_zone_name if requires_delivery else None,
                delivery_address=delivery_address if requires_delivery else None,
                notes=notes or ""
            )
            
            # 4. Crear orden usando OrderService
            _logger.info(f"[create_order] Creando orden para {client_name} con {len(order_items)} productos")
            order = self.order_service.create_order(order_data, self.db)
            
            # 5. Generar código de confirmación
            confirmation_code = f"ORD-{order.id:06d}"
            
            # 6. Calcular resumen para respuesta
            summary = self.order_service.calculate_order_summary(order)
            
            return {
                "success": True,
                "order_id": order.id,
                "confirmation_code": confirmation_code,
                "summary": summary,
                "message": f"¡Pedido confirmado! Código: {confirmation_code}. Total: {summary['total_formatted']}"
            }
            
        except ValueError as e:
            # Errores de validación (productos no encontrados, zona inválida, etc.)
            _logger.warning(f"[create_order] Validación fallida: {e}")
            return {
                "success": False,
                "error": "validation_error",
                "message": f"Error de validación: {str(e)}"
            }
        except Exception as e:
            # Errores inesperados
            _logger.error(f"[create_order] Error creando orden: {e}", exc_info=True)
            return {
                "success": False,
                "error": "creation_failed",
                "message": f"Error creando el pedido. Por favor intente nuevamente."
            }

# ============================================================================
# FUNCIÓN DE UTILIDAD
# ============================================================================

def get_tools_service(business_id: int, db: Session) -> OpenAIToolsService:
    """
    Factory function para crear instancia del servicio de tools
    
    Usar en los endpoints/servicios que necesiten ejecutar tools:
    
    ```python
    tools_service = get_tools_service(business_id=1, db=db)
    result = tools_service.execute_tool("check_availability", {...})
    ```
    """
    return OpenAIToolsService(business_id=business_id, db=db)
