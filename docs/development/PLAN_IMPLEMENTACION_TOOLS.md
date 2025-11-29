# Plan de Implementación: OpenAI Tools para Acciones Deterministas

## 🎯 Objetivo
Reemplazar el sistema actual de "razonamiento sobre acciones" por **ejecución real de tools** que validen disponibilidad y creen citas en la base de datos.

---

## 🔴 Problema Actual (Caso Real del Usuario)

**Conversación:**
```
Usuario: "El martes a las 15 me viene bien"

Sistema (MAL):
  BookingConfirmation: {
    status: "pending",
    validation_errors: ["Horario no disponible"]
  }
  
  Respuesta: "Excelente, agendaremos tu limpieza facial 
             para el martes a las 15:00 con Gretel Gretel.
             ¿Te gustaría recibir un recordatorio?"
```

**Problemas:**
1. ❌ Sistema detecta que NO hay disponibilidad
2. ❌ Pero confirma la cita como si estuviera agendada
3. ❌ Usuario espera recordatorio que nunca llegará
4. ❌ Destruye confianza en el sistema

---

## ✅ Solución con OpenAI Tools

**Conversación Objetivo:**
```
Usuario: "El martes a las 15 me viene bien"

Sistema (BIEN):
  [LLM llama check_availability_tool]
  → Tool ejecuta: SELECT * FROM employee_slots 
                  WHERE day_of_week=1 AND start_time='15:00'
  → Resultado: {"available": false, "alternatives": ["09:00", "11:00"]}
  
  Respuesta: "Uy, el martes a las 15:00 ya está ocupado. 
             Pero tengo disponible el martes a las 9 AM o 11 AM. 
             ¿Te sirve alguna de esas?"
```

**Beneficios:**
1. ✅ Validación en TIEMPO REAL contra base de datos
2. ✅ NO hay alucinaciones ("agendaremos..." cuando no se puede)
3. ✅ Ofrece alternativas reales automáticamente
4. ✅ Usuario confía que el sistema funciona

---

## 📋 Plan de Implementación (3 Días)

### **Día 1: Crear OpenAI Tools Service**

#### Archivo: `app/services/openai_tools_service.py`

```python
"""
OpenAI Tools Service - Ejecución determinista de acciones
Responsabilidades:
- Definición de tools (schemas JSON)
- Ejecución de tools (llamadas a BD)
- Validación de parámetros
"""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, date, time
from openai import AsyncOpenAI
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Service, Employee, EmployeeSlot, Appointment
from app.models.employee_slot import DayOfWeek
from app.schemas.appointment import AppointmentCreate
from app.services.appointment_service import AppointmentManagementService

_logger = logging.getLogger(__name__)


class OpenAIToolsService:
    """Servicio para ejecutar tools de OpenAI con acceso a BD"""
    
    def __init__(self):
        if settings.OPENAI_API_KEY:
            self.client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
            _logger.info("OpenAIToolsService inicializado")
        else:
            self.client = None
            _logger.warning("OpenAI API key no configurada - Tools deshabilitados")
    
    def get_appointment_tools(self) -> List[Dict]:
        """
        Define las herramientas disponibles para el LLM
        
        Returns:
            Lista de definiciones de tools en formato OpenAI
        """
        return [
            {
                "type": "function",
                "function": {
                    "name": "check_availability",
                    "description": """
                    Verifica disponibilidad REAL en la agenda para una fecha, hora y servicio.
                    SIEMPRE llama a esta función ANTES de confirmar una cita al usuario.
                    NO asumas disponibilidad sin verificar.
                    """,
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "business_id": {
                                "type": "integer",
                                "description": "ID del negocio"
                            },
                            "service_name": {
                                "type": "string",
                                "description": "Nombre del servicio solicitado"
                            },
                            "date_iso": {
                                "type": "string",
                                "description": "Fecha en formato YYYY-MM-DD (ISO 8601)",
                                "pattern": "^\\d{4}-\\d{2}-\\d{2}$"
                            },
                            "time_24h": {
                                "type": "string",
                                "description": "Hora en formato HH:MM (24 horas)",
                                "pattern": "^([01]\\d|2[0-3]):[0-5]\\d$"
                            },
                            "employee_name": {
                                "type": "string",
                                "description": "Nombre del empleado preferido (opcional)",
                                "nullable": True
                            }
                        },
                        "required": ["business_id", "service_name", "date_iso", "time_24h"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "create_appointment",
                    "description": """
                    Crea una cita CONFIRMADA en la base de datos.
                    Solo llama a esta función DESPUÉS de:
                    1. check_availability retornó available=true
                    2. Usuario confirmó explícitamente (dijo "sí", "dale", "confirma", etc.)
                    """,
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "business_id": {
                                "type": "integer",
                                "description": "ID del negocio"
                            },
                            "chat_id": {
                                "type": "integer",
                                "description": "Chat ID de Telegram del usuario"
                            },
                            "service_name": {
                                "type": "string",
                                "description": "Nombre del servicio"
                            },
                            "date_iso": {
                                "type": "string",
                                "description": "Fecha YYYY-MM-DD"
                            },
                            "time_24h": {
                                "type": "string",
                                "description": "Hora HH:MM"
                            },
                            "employee_name": {
                                "type": "string",
                                "description": "Empleado asignado (opcional)",
                                "nullable": True
                            },
                            "client_notes": {
                                "type": "string",
                                "description": "Notas del cliente",
                                "nullable": True
                            }
                        },
                        "required": ["business_id", "chat_id", "service_name", "date_iso", "time_24h"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_available_slots",
                    "description": """
                    Obtiene lista de horarios disponibles para un servicio en una fecha.
                    Usa esta función cuando:
                    - Usuario pregunta "¿qué horarios tienen?"
                    - check_availability retorna available=false (para ofrecer alternativas)
                    """,
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "business_id": {
                                "type": "integer"
                            },
                            "service_name": {
                                "type": "string"
                            },
                            "date_iso": {
                                "type": "string",
                                "description": "Fecha YYYY-MM-DD"
                            },
                            "employee_name": {
                                "type": "string",
                                "nullable": True
                            }
                        },
                        "required": ["business_id", "service_name", "date_iso"]
                    }
                }
            }
        ]
    
    async def execute_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        db: Session
    ) -> Dict[str, Any]:
        """
        Ejecuta la herramienta solicitada por el LLM
        
        Args:
            tool_name: Nombre de la función a ejecutar
            arguments: Parámetros pasados por el LLM
            db: Sesión de base de datos
        
        Returns:
            Resultado estructurado para que el LLM lo interprete
        """
        
        _logger.info(f"[Tools] Ejecutando {tool_name} con args: {arguments}")
        
        try:
            if tool_name == "check_availability":
                return await self._check_availability(arguments, db)
            
            elif tool_name == "create_appointment":
                return await self._create_appointment(arguments, db)
            
            elif tool_name == "get_available_slots":
                return await self._get_available_slots(arguments, db)
            
            else:
                return {
                    "success": False,
                    "error": f"Herramienta desconocida: {tool_name}"
                }
        
        except Exception as e:
            _logger.error(f"[Tools] Error ejecutando {tool_name}: {e}", exc_info=True)
            return {
                "success": False,
                "error": f"Error interno: {str(e)}"
            }
    
    async def _check_availability(
        self,
        args: Dict[str, Any],
        db: Session
    ) -> Dict[str, Any]:
        """Verifica disponibilidad real en employee_slots + appointments"""
        
        business_id = args["business_id"]
        service_name = args["service_name"]
        date_str = args["date_iso"]
        time_str = args["time_24h"]
        employee_name = args.get("employee_name")
        
        # 1. Parsear fecha y hora
        appointment_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        appointment_time = datetime.strptime(time_str, "%H:%M").time()
        day_of_week = DayOfWeek(appointment_date.weekday())
        
        _logger.info(
            f"[check_availability] Verificando {service_name} "
            f"para {date_str} ({day_of_week.value}) a las {time_str}"
        )
        
        # 2. Buscar servicio
        service = db.query(Service).filter(
            Service.business_id == business_id,
            Service.name.ilike(f"%{service_name}%")
        ).first()
        
        if not service:
            return {
                "success": True,
                "available": False,
                "reason": f"No encontramos el servicio '{service_name}'",
                "alternatives": []
            }
        
        # 3. Buscar empleado (si se especificó)
        employee_query = db.query(Employee).filter(
            Employee.business_id == business_id
        )
        
        if employee_name:
            employee_query = employee_query.filter(
                Employee.first_name.ilike(f"%{employee_name}%")
            )
        
        employees = employee_query.all()
        
        if not employees:
            return {
                "success": True,
                "available": False,
                "reason": f"No hay empleados disponibles para {service_name}",
                "alternatives": []
            }
        
        # 4. Verificar slots de cada empleado
        for employee in employees:
            # Buscar slot del empleado para ese día y hora
            slot = db.query(EmployeeSlot).filter(
                EmployeeSlot.employee_id == employee.id,
                EmployeeSlot.service_id == service.id,
                EmployeeSlot.day_of_week == day_of_week,
                EmployeeSlot.start_time == appointment_time
            ).first()
            
            if not slot:
                continue
            
            # Verificar si hay cita conflictiva
            appointment_datetime = datetime.combine(appointment_date, appointment_time)
            
            conflicting_appointment = db.query(Appointment).filter(
                Appointment.employee_id == employee.id,
                Appointment.appointment_datetime == appointment_datetime,
                Appointment.status.in_(["PENDING", "CONFIRMED"])
            ).first()
            
            if not conflicting_appointment:
                # ¡Disponible!
                return {
                    "success": True,
                    "available": True,
                    "employee_id": employee.id,
                    "employee_name": f"{employee.first_name} {employee.last_name}",
                    "service_id": service.id,
                    "service_name": service.name,
                    "date": date_str,
                    "time": time_str,
                    "duration_minutes": service.duration_minutes
                }
        
        # 5. No hay disponibilidad - buscar alternativas
        alternatives = await self._get_available_slots(
            {
                "business_id": business_id,
                "service_name": service_name,
                "date_iso": date_str,
                "employee_name": employee_name
            },
            db
        )
        
        return {
            "success": True,
            "available": False,
            "reason": f"El horario {time_str} ya está ocupado",
            "alternatives": alternatives.get("slots", [])[:3]  # Top 3 alternativas
        }
    
    async def _create_appointment(
        self,
        args: Dict[str, Any],
        db: Session
    ) -> Dict[str, Any]:
        """Crea cita en BD usando AppointmentManagementService"""
        
        business_id = args["business_id"]
        chat_id = args["chat_id"]
        service_name = args["service_name"]
        date_str = args["date_iso"]
        time_str = args["time_24h"]
        employee_name = args.get("employee_name")
        client_notes = args.get("client_notes", "")
        
        _logger.info(
            f"[create_appointment] Creando cita: {service_name} "
            f"el {date_str} a las {time_str}"
        )
        
        # 1. RE-VERIFICAR disponibilidad (seguridad crítica)
        availability = await self._check_availability(
            {
                "business_id": business_id,
                "service_name": service_name,
                "date_iso": date_str,
                "time_24h": time_str,
                "employee_name": employee_name
            },
            db
        )
        
        if not availability["available"]:
            return {
                "success": False,
                "error": "El horario ya NO está disponible",
                "reason": availability.get("reason"),
                "alternatives": availability.get("alternatives", [])
            }
        
        # 2. Buscar customer desde chat_id
        from app.models import Customer
        
        customer = db.query(Customer).filter(
            Customer.telegram_user_id == chat_id,
            Customer.business_id == business_id
        ).first()
        
        if not customer:
            return {
                "success": False,
                "error": "No encontramos tu perfil de cliente. Usa /start primero."
            }
        
        # 3. Construir AppointmentCreate
        appointment_datetime = datetime.strptime(
            f"{date_str} {time_str}",
            "%Y-%m-%d %H:%M"
        )
        
        appointment_data = AppointmentCreate(
            business_id=business_id,
            user_id=customer.id,
            service_id=availability["service_id"],
            employee_id=availability["employee_id"],
            appointment_datetime=appointment_datetime,
            duration_minutes=availability["duration_minutes"],
            client_name=f"{customer.first_name or ''} {customer.last_name or ''}".strip(),
            client_phone=customer.phone or "",
            client_email=customer.email or "",
            client_notes=client_notes or f"Reserva vía Telegram (chat_id: {chat_id})",
            status="PENDING"
        )
        
        # 4. Crear cita
        appointment_service = AppointmentManagementService()
        appointment = appointment_service.create_appointment(appointment_data, db)
        
        _logger.info(
            f"[create_appointment] ✅ Cita creada exitosamente - ID: {appointment.id}"
        )
        
        # 5. Formatear respuesta para el LLM
        return {
            "success": True,
            "appointment_id": appointment.id,
            "service_name": availability["service_name"],
            "employee_name": availability["employee_name"],
            "date": date_str,
            "time": time_str,
            "duration_minutes": availability["duration_minutes"],
            "status": "PENDING",
            "message": "Cita creada exitosamente"
        }
    
    async def _get_available_slots(
        self,
        args: Dict[str, Any],
        db: Session
    ) -> Dict[str, Any]:
        """Obtiene lista de horarios disponibles"""
        
        business_id = args["business_id"]
        service_name = args["service_name"]
        date_str = args["date_iso"]
        employee_name = args.get("employee_name")
        
        appointment_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        day_of_week = DayOfWeek(appointment_date.weekday())
        
        # Buscar servicio
        service = db.query(Service).filter(
            Service.business_id == business_id,
            Service.name.ilike(f"%{service_name}%")
        ).first()
        
        if not service:
            return {
                "success": True,
                "slots": []
            }
        
        # Buscar todos los slots del día
        slots_query = db.query(EmployeeSlot).join(Employee).filter(
            Employee.business_id == business_id,
            EmployeeSlot.service_id == service.id,
            EmployeeSlot.day_of_week == day_of_week
        )
        
        if employee_name:
            slots_query = slots_query.filter(
                Employee.first_name.ilike(f"%{employee_name}%")
            )
        
        all_slots = slots_query.all()
        
        # Filtrar solo los disponibles
        available_slots = []
        
        for slot in all_slots:
            appointment_datetime = datetime.combine(
                appointment_date,
                slot.start_time
            )
            
            # Verificar conflictos
            conflict = db.query(Appointment).filter(
                Appointment.employee_id == slot.employee_id,
                Appointment.appointment_datetime == appointment_datetime,
                Appointment.status.in_(["PENDING", "CONFIRMED"])
            ).first()
            
            if not conflict:
                available_slots.append({
                    "time": slot.start_time.strftime("%H:%M"),
                    "employee_name": f"{slot.employee.first_name} {slot.employee.last_name}"
                })
        
        # Ordenar por hora
        available_slots.sort(key=lambda x: x["time"])
        
        return {
            "success": True,
            "date": date_str,
            "slots": available_slots
        }


# Instancia global
openai_tools_service = OpenAIToolsService()
```

---

### **Día 2: Integrar Tools en UnifiedConversationService**

#### Modificar: `app/services/unified_conversation_service.py`

**Cambios necesarios:**

1. **Importar OpenAI client y tools service**
2. **Llamar a LLM con `tools` parameter**
3. **Loop de ejecución de tools**
4. **Retornar resultado final**

```python
# unified_conversation_service.py

from app.services.openai_tools_service import openai_tools_service

class UnifiedConversationService:
    
    async def process_message(
        self,
        user_message: str,
        conversation_context: str,
        business_id: int,
        chat_id: int,
        retrieved_documents: List = None,
        intent_analysis = None,
        db: Session = None  # 🆕 AGREGAR parámetro db
    ) -> UnifiedResponse:
        """
        Procesa mensaje con Tools de OpenAI para acciones deterministas
        """
        
        if not self.llm:
            return self._get_fallback_response(user_message)
        
        if not db:
            _logger.error("DB session requerida para tools")
            return self._get_fallback_response(user_message)
        
        try:
            # Construir contexto (igual que antes)
            business_context = await self._get_business_context(business_id)
            # ... resto del contexto
            
            # Construir prompt (igual que antes)
            system_prompt = self._build_unified_prompt(
                business_context=business_context,
                # ...
            )
            
            # 🆕 OBTENER TOOLS
            tools = openai_tools_service.get_appointment_tools()
            
            # Mensajes iniciales
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ]
            
            # 🆕 LOOP DE TOOLS (hasta 5 iteraciones máximo)
            max_iterations = 5
            iteration = 0
            
            while iteration < max_iterations:
                iteration += 1
                
                _logger.info(f"[UnifiedService] Iteración {iteration} - Llamando a LLM")
                
                # Llamar a OpenAI con tools
                response = await openai_tools_service.client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=messages,
                    tools=tools,
                    tool_choice="auto",
                    temperature=0.3
                )
                
                assistant_message = response.choices[0].message
                finish_reason = response.choices[0].finish_reason
                
                # Agregar respuesta del asistente a mensajes
                messages.append(assistant_message.model_dump(exclude_none=True))
                
                # Si no hay tool_calls, el LLM terminó
                if finish_reason != "tool_calls" or not assistant_message.tool_calls:
                    _logger.info("[UnifiedService] LLM terminó sin más tool calls")
                    break
                
                # 🆕 EJECUTAR TOOLS
                for tool_call in assistant_message.tool_calls:
                    tool_name = tool_call.function.name
                    tool_args = json.loads(tool_call.function.arguments)
                    
                    # Inyectar business_id y chat_id automáticamente
                    tool_args["business_id"] = business_id
                    if "chat_id" not in tool_args and tool_name == "create_appointment":
                        tool_args["chat_id"] = chat_id
                    
                    _logger.info(
                        f"[UnifiedService] Ejecutando tool: {tool_name} "
                        f"con args: {tool_args}"
                    )
                    
                    # Ejecutar tool
                    tool_result = await openai_tools_service.execute_tool(
                        tool_name=tool_name,
                        arguments=tool_args,
                        db=db
                    )
                    
                    _logger.info(f"[UnifiedService] Tool result: {tool_result}")
                    
                    # Agregar resultado a mensajes
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "name": tool_name,
                        "content": json.dumps(tool_result, ensure_ascii=False)
                    })
                
                # Continuar loop para que LLM procese resultados
            
            # Parsear respuesta final del LLM
            final_content = messages[-1].get("content", "")
            
            if not final_content:
                # Si última respuesta fue tool call, hacer una llamada más
                _logger.info("[UnifiedService] Solicitando respuesta final del LLM")
                
                final_response = await openai_tools_service.client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=messages,
                    temperature=0.3
                )
                
                final_content = final_response.choices[0].message.content
            
            # Parsear UnifiedResponse del contenido final
            # (Aquí podrías usar structured outputs si prefieres)
            
            return UnifiedResponse(
                # ... parsear final_content
                messages=[{
                    "content": final_content,
                    "type": "response",
                    "delay_seconds": 1.0
                }],
                # ... resto de campos
            )
        
        except Exception as e:
            _logger.error(f"Error en process_message: {e}", exc_info=True)
            return self._get_fallback_response(user_message)
```

---

### **Día 3: Testing y Ajustes**

#### Test Case: `test_tools_appointment_flow.py`

```python
import pytest
from app.services.unified_conversation_service import unified_conversation_service
from app.database import get_database

@pytest.mark.asyncio
async def test_appointment_with_unavailable_time():
    """
    Reproduce el error del usuario:
    - Usuario pide martes 15:00
    - NO hay disponibilidad
    - Sistema debe ofrecer alternativas, NO confirmar
    """
    
    db = next(get_database())
    
    # Simular conversación previa
    context = """
    Assistant: La limpieza facial cuesta $8 y dura 1 hora.
    User: ¿Cómo la agendo?
    Assistant: Gretel está disponible lunes 11:00 y 15:00, martes 09:00.
    """
    
    # Usuario pide horario NO disponible
    user_message = "El martes a las 15 me viene bien"
    
    response = await unified_conversation_service.process_message(
        user_message=user_message,
        conversation_context=context,
        business_id=1,
        chat_id=855239516,
        db=db
    )
    
    # Validaciones
    assert response.booking_confirmation.status != "READY_TO_CREATE"
    
    # NO debe decir "agendaremos"
    response_text = " ".join([msg["content"] for msg in response.messages])
    assert "agendaremos" not in response_text.lower()
    assert "agendar" not in response_text.lower() or "no" in response_text.lower()
    
    # DEBE mencionar alternativas
    assert "09:00" in response_text or "9" in response_text
    assert "ocupado" in response_text.lower() or "disponible" in response_text.lower()
    
    _logger.info(f"✅ Test passed - Response: {response_text}")


@pytest.mark.asyncio
async def test_appointment_with_available_time():
    """
    Flujo exitoso:
    - Usuario pide martes 09:00 (disponible)
    - Sistema verifica y confirma
    - Usuario dice "sí"
    - Sistema crea cita real
    """
    
    db = next(get_database())
    
    # Mensaje 1: Usuario pide horario disponible
    response1 = await unified_conversation_service.process_message(
        user_message="Quiero limpieza facial el martes a las 9 AM",
        conversation_context="",
        business_id=1,
        chat_id=855239516,
        db=db
    )
    
    # Debe VERIFICAR disponibilidad con tool
    assert "martes" in " ".join([msg["content"] for msg in response1.messages]).lower()
    assert "9" in " ".join([msg["content"] for msg in response1.messages])
    
    # Mensaje 2: Usuario confirma
    response2 = await unified_conversation_service.process_message(
        user_message="Sí, confírmala",
        conversation_context=str(response1.messages),
        business_id=1,
        chat_id=855239516,
        db=db
    )
    
    # Debe CREAR cita con tool
    response_text = " ".join([msg["content"] for msg in response2.messages])
    assert "cita" in response_text.lower() and "creada" in response_text.lower() or \
           "agendada" in response_text.lower() or "confirmada" in response_text.lower()
    
    # Verificar en BD que se creó
    from app.models import Appointment
    appointment = db.query(Appointment).filter(
        Appointment.user_id == customer_id  # Obtener de customer con chat_id
    ).order_by(Appointment.created_at.desc()).first()
    
    assert appointment is not None
    assert appointment.status == "PENDING"
    
    _logger.info(f"✅ Test passed - Cita ID: {appointment.id}")
```

---

## 🎯 Resultado Esperado (Después de Implementación)

**Caso del Usuario (Arreglado):**

```
Usuario: "El martes a las 15 me viene bien"

Sistema:
  [LLM llama check_availability_tool]
  → Tool: SELECT ... WHERE time='15:00' AND day=martes
  → Result: {"available": false, "reason": "ocupado", 
             "alternatives": ["09:00", "11:00"]}
  
  [LLM procesa resultado]
  
  Respuesta: "Uy, el martes a las 3 PM ya está ocupado. 
             Pero tengo disponible a las 9 AM y 11 AM. 
             ¿Te sirve alguna de esas?"
```

**Métricas de Éxito:**
- ✅ 0% alucinaciones (citas confirmadas que no existen)
- ✅ 100% validación real contra BD
- ✅ Alternativas automáticas cuando no hay disponibilidad
- ✅ Confianza del usuario restaurada

---

## 📝 Checklist de Implementación

### Día 1
- [ ] Crear `app/services/openai_tools_service.py`
- [ ] Definir schemas de 3 tools (check_availability, create_appointment, get_available_slots)
- [ ] Implementar métodos de ejecución con acceso a BD
- [ ] Validar que tools se pueden llamar manualmente (test unitario)

### Día 2
- [ ] Modificar `unified_conversation_service.py`
- [ ] Agregar parámetro `db` a `process_message()`
- [ ] Implementar loop de tools (max 5 iteraciones)
- [ ] Actualizar llamadas en `telegram_service.py` para pasar `db`

### Día 3
- [ ] Escribir tests de integración (`test_tools_appointment_flow.py`)
- [ ] Reproducir caso del usuario y validar que ahora funciona
- [ ] Deploy en ambiente de desarrollo
- [ ] Pruebas manuales con casos edge:
  - [ ] Horario no disponible → ofrece alternativas
  - [ ] Horario disponible → confirma y pregunta
  - [ ] Usuario confirma → crea cita real
  - [ ] Usuario cancela → no crea nada

### Día 4 (Buffer)
- [ ] Ajustar prompts según comportamiento observado
- [ ] Agregar logging detallado de tool calls
- [ ] Documentar casos de uso en README
- [ ] Deploy a producción (rollout gradual 20% → 100%)

---

## 🚨 Consideraciones Críticas

### 1. **Siempre Re-verificar Disponibilidad Antes de Crear**
```python
# En create_appointment_tool
availability = await self._check_availability(args, db)
if not availability["available"]:
    return {"success": False, "error": "Ya no disponible"}
```

### 2. **Manejo de Race Conditions**
Si 2 usuarios intentan agendar mismo slot simultáneamente:
```python
# Usar transacción con lock
from sqlalchemy import select, func

with db.begin():
    # Lock pessimistic para evitar doble-booking
    existing = db.query(Appointment).with_for_update().filter(...).first()
    if existing:
        raise ValueError("Slot ya ocupado")
    
    new_appointment = Appointment(...)
    db.add(new_appointment)
```

### 3. **Límite de Iteraciones de Tools**
- Máximo 5 iteraciones para evitar loops infinitos
- Si LLM sigue llamando tools después de 5, retornar error graceful

### 4. **Costos de OpenAI**
- Tools agregan ~300-500 tokens por llamada (schema definitions)
- Estima +15% costo vs. sistema actual
- Para 1,000 conversaciones/mes: ~$1.50/mes adicional (aceptable)

---

## 🎓 Recursos de Aprendizaje

- [OpenAI Function Calling Guide](https://platform.openai.com/docs/guides/function-calling)
- [Best Practices for Function Calling](https://cookbook.openai.com/examples/how_to_call_functions_with_chat_models)
- [Error Handling in Tools](https://platform.openai.com/docs/guides/function-calling#error-handling)

---

**Próxima Acción:** ¿Procedemos con la implementación del Día 1 (OpenAI Tools Service)?
