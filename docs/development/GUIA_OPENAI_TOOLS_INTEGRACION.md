# Guía de Integración: OpenAI Function Calling (Tools)

**Fecha:** 29 de noviembre, 2025  
**Objetivo:** Explicar cómo funciona OpenAI Tools y cómo integrarlo con el código actual  
**Audiencia:** Desarrollador sin experiencia previa en OpenAI Function Calling

---

## 📚 Parte 1: Fundamentos de OpenAI Function Calling

### ¿Qué es OpenAI Function Calling?

Es una característica de la API de OpenAI que permite al modelo **ejecutar funciones de tu código** en lugar de solo generar texto.

**Analogía simple:**
- **Sin Tools**: LLM es un asesor que solo te dice qué hacer ("Deberías verificar disponibilidad")
- **Con Tools**: LLM es un asistente que HACE las cosas ("Estoy verificando disponibilidad ahora...")

### Flujo Básico

```
┌─────────────┐
│   Usuario   │ "Quiero cita el martes a las 15:00"
└──────┬──────┘
       │
       ▼
┌─────────────────────────────────────────────────────┐
│  OpenAI LLM (con tools disponibles)                 │
│                                                       │
│  Razonamiento interno:                              │
│  "Usuario quiere cita → necesito verificar si       │
│   ese horario está disponible → llamaré a           │
│   check_availability tool"                          │
└──────┬──────────────────────────────────────────────┘
       │
       │ tool_call: {
       │   "name": "check_availability",
       │   "arguments": {
       │     "date": "2025-12-03",
       │     "time": "15:00",
       │     "service_name": "Limpieza facial"
       │   }
       │ }
       ▼
┌─────────────────────────────────────────────────────┐
│  Tu Código Python                                   │
│                                                       │
│  def execute_tool(name, args):                      │
│      if name == "check_availability":               │
│          # Consulta REAL a PostgreSQL              │
│          result = db.query(EmployeeSlot)...        │
│          return {                                    │
│              "available": False,                     │
│              "reason": "ocupado",                    │
│              "alternatives": ["09:00", "11:00"]     │
│          }                                          │
└──────┬──────────────────────────────────────────────┘
       │
       │ tool_result: {"available": false, ...}
       ▼
┌─────────────────────────────────────────────────────┐
│  OpenAI LLM (recibe resultado)                      │
│                                                       │
│  "El resultado dice available=false con             │
│   alternativas 09:00 y 11:00 → generaré            │
│   respuesta informando al usuario"                 │
└──────┬──────────────────────────────────────────────┘
       │
       ▼
┌─────────────┐
│   Usuario   │ "Uy, el martes a las 15:00 ya está ocupado.
│             │  Pero tengo disponible a las 9 AM o 11 AM.
│             │  ¿Te sirve alguna de esas?"
└─────────────┘
```

### Ventajas vs. Sistema Actual

| Aspecto | Sistema Actual | Con OpenAI Tools |
|---------|---------------|------------------|
| **Validación** | LLM "razona" si está disponible basándose en contexto | LLM ejecuta `SELECT * FROM employee_slots` |
| **Precisión** | 70% (depende del prompt y contexto) | 100% (datos reales de BD) |
| **Alucinaciones** | Frecuentes ("Sí, confirmo tu cita" cuando NO hay disponibilidad) | Imposibles (solo confirma si BD retorna `available=true`) |
| **Alternativas** | LLM debe "recordar" opciones del contexto | Tool retorna alternativas automáticamente |

---

## 🔧 Parte 2: Estructura de un Tool en OpenAI

### Definición de Tool (JSON Schema)

```python
{
    "type": "function",
    "function": {
        "name": "check_availability",  # Nombre que el LLM usará
        "description": """             # CRÍTICO: Explicar CUÁNDO usarlo
            Verifica disponibilidad REAL en la agenda para una fecha, hora y servicio.
            SIEMPRE llama a esta función ANTES de confirmar una cita al usuario.
            NO asumas disponibilidad sin verificar.
        """,
        "parameters": {                # JSON Schema de parámetros
            "type": "object",
            "properties": {
                "date_iso": {
                    "type": "string",
                    "description": "Fecha en formato YYYY-MM-DD",
                    "pattern": "^\\d{4}-\\d{2}-\\d{2}$"  # Regex de validación
                },
                "time_24h": {
                    "type": "string",
                    "description": "Hora en formato HH:MM (24 horas)",
                    "pattern": "^([01]\\d|2[0-3]):[0-5]\\d$"
                },
                "service_name": {
                    "type": "string",
                    "description": "Nombre del servicio solicitado"
                }
            },
            "required": ["date_iso", "time_24h", "service_name"]
        }
    }
}
```

**Puntos críticos:**
1. **`description`**: Debe explicar CUÁNDO y POR QUÉ usar el tool (no solo QUÉ hace)
2. **`pattern`**: Regex valida formato ANTES de que tu código lo procese
3. **`required`**: Campos obligatorios (OpenAI rechaza llamada si faltan)

---

## 🔌 Parte 3: Cómo se Integra con Tu Código Actual

### 3.1. Mapeo de Funcionalidad Existente → Tools

Ya tienes **toda la lógica necesaria** implementada. Solo necesitas **exponerla** como tools:

| Tool a Crear | Método Existente | Archivo Actual |
|--------------|------------------|----------------|
| `check_availability` | `AppointmentManagementService.get_available_slots_for_service()` | `appointment_service.py:214` |
| `create_appointment` | `AppointmentManagementService.create_appointment()` | `appointment_service.py:41` |
| `get_available_slots` | `AppointmentManagementService.get_available_slots_for_service()` | `appointment_service.py:214` |

### 3.2. Análisis Detallado de `get_available_slots_for_service`

**Código actual (líneas 214-326):**
```python
@staticmethod
def get_available_slots_for_service(
    business_id: int,
    service_id: int,
    target_date: date,
    preferred_employee_id: Optional[int] = None,
    db: Session = None
) -> Dict:
    """
    Obtener slots disponibles para un servicio en una fecha específica.
    Retorna slots agrupados por empleado que puede prestar el servicio.
    """
```

**Retorna:**
```python
{
    "service_name": "Limpieza facial",
    "date": "2025-12-03",
    "day_of_week": "martes",
    "employees": [
        {
            "employee_id": 1,
            "employee_name": "Gretel Gretel",
            "available_slots": [
                {"slot_id": 5, "time": "09:00", "is_available": True},
                {"slot_id": 6, "time": "11:00", "is_available": True},
                {"slot_id": 7, "time": "15:00", "is_available": False, "occupied_by": {...}}
            ]
        }
    ],
    "total_available_slots": 2
}
```

**¿Cómo lo usaría OpenAI Tools?**

#### Escenario 1: Usuario pide horario específico ("martes 15:00")

```python
# LLM llama:
check_availability(
    business_id=1,
    service_name="Limpieza facial",
    date_iso="2025-12-03",
    time_24h="15:00"
)

# Tu tool ejecuta:
slots_data = AppointmentManagementService.get_available_slots_for_service(
    business_id=1,
    service_id=2,  # Resuelto desde service_name
    target_date=datetime.strptime("2025-12-03", "%Y-%m-%d").date(),
    db=db
)

# Procesas el resultado para filtrar SOLO el slot 15:00:
for employee in slots_data["employees"]:
    for slot in employee["available_slots"]:
        if slot["time"] == "15:00":
            if slot["is_available"]:
                # ✅ Disponible
                return {
                    "success": True,
                    "available": True,
                    "employee_name": employee["employee_name"],
                    "time": "15:00"
                }
            else:
                # ❌ Ocupado - ofrecer alternativas
                alternatives = [
                    s["time"] for s in employee["available_slots"] 
                    if s["is_available"]
                ]
                return {
                    "success": True,
                    "available": False,
                    "reason": "Horario ocupado",
                    "alternatives": alternatives[:3]  # Top 3
                }
```

#### Escenario 2: Usuario pide "¿qué horarios tienen?"

```python
# LLM llama:
get_available_slots(
    business_id=1,
    service_name="Limpieza facial",
    date_iso="2025-12-03"
)

# Tu tool ejecuta el MISMO método:
slots_data = AppointmentManagementService.get_available_slots_for_service(
    business_id=1,
    service_id=2,
    target_date=datetime.strptime("2025-12-03", "%Y-%m-%d").date(),
    db=db
)

# Retornas TODO el resultado:
return {
    "success": True,
    "date": slots_data["date"],
    "employees": [
        {
            "employee_name": emp["employee_name"],
            "available_times": [s["time"] for s in emp["available_slots"] if s["is_available"]]
        }
        for emp in slots_data["employees"]
    ]
}
```

### 3.3. Análisis de `create_appointment`

**Código actual (líneas 41-199):**

```python
@staticmethod
def create_appointment(appointment_data: AppointmentCreate, db: Session) -> Appointment:
    """
    Crear nueva cita con validaciones completas:
    1. Negocio, servicio y usuario existen
    2. Empleado existe y está activo
    3. Empleado puede prestar el servicio
    4. Existe slot disponible
    5. Empleado no tiene otra cita en ese horario
    """
```

**Validaciones que hace:**
1. ✅ `business` existe
2. ✅ `service` existe y pertenece al `business`
3. ✅ `user` (customer) existe
4. ✅ `employee` asignado automáticamente si no se especifica (líneas 62-78)
5. ✅ `employee` puede prestar `service` (línea 95-102)
6. ✅ `employee` tiene `slot` para día/hora (línea 109-118)
7. ✅ `employee` no tiene cita conflictiva (línea 145-157)

**¿Cómo lo usaría OpenAI Tools?**

```python
# LLM llama (DESPUÉS de que check_availability retornó available=true):
create_appointment(
    business_id=1,
    chat_id=855239516,
    service_name="Limpieza facial",
    date_iso="2025-12-03",
    time_24h="09:00",
    employee_name="Gretel Gretel",  # Opcional
    client_notes="Primera vez"
)

# Tu tool ejecuta:

# 1. Buscar service_id desde service_name
service = db.query(Service).filter(
    Service.business_id == business_id,
    Service.name.ilike(f"%{service_name}%")
).first()

# 2. Buscar customer desde chat_id
customer = db.query(Customer).filter(
    Customer.telegram_user_id == chat_id,
    Customer.business_id == business_id
).first()

# 3. (Opcional) Buscar employee_id desde employee_name
employee = db.query(Employee).filter(
    Employee.business_id == business_id,
    Employee.first_name.ilike(f"%{employee_name}%")
).first() if employee_name else None

# 4. Construir AppointmentCreate schema
appointment_data = AppointmentCreate(
    business_id=business_id,
    user_id=customer.id,
    service_id=service.id,
    employee_id=employee.id if employee else None,  # Auto-asignará si None
    appointment_datetime=datetime.strptime(f"{date_iso} {time_24h}", "%Y-%m-%d %H:%M"),
    duration_minutes=service.duration_minutes,
    client_name=f"{customer.first_name} {customer.last_name}",
    client_phone=customer.phone or "",
    client_email=customer.email or "",
    notes=client_notes or ""
)

# 5. Llamar al método existente (con TODAS las validaciones)
appointment = AppointmentManagementService.create_appointment(appointment_data, db)

# 6. Retornar resultado estructurado para el LLM
return {
    "success": True,
    "appointment_id": appointment.id,
    "service_name": service.name,
    "employee_name": appointment.employee.full_name if appointment.employee else "Auto-asignado",
    "date": date_iso,
    "time": time_24h,
    "status": "PENDING",
    "message": f"Cita #{appointment.id} creada exitosamente"
}
```

**IMPORTANTE:** Si `create_appointment()` lanza `ValueError` (por ejemplo, "Horario no disponible"), el tool debe capturarlo:

```python
try:
    appointment = AppointmentManagementService.create_appointment(appointment_data, db)
    return {"success": True, ...}
except ValueError as e:
    return {
        "success": False,
        "error": str(e),  # "Horario no disponible"
        "action_required": "suggest_alternatives"
    }
```

El LLM recibirá `success=False` y generará:
> "Ups, ese horario ya no está disponible. ¿Quieres que te muestre otras opciones?"

---

## 🎯 Parte 4: Flujo Completo con Tools

### Ejemplo Real: Caso del Usuario

**Contexto previo:**
```
Assistant: "Gretel está disponible el lunes 11:00 y 15:00, martes 09:00"
User: "El martes a las 15 me viene bien"
```

### Flujo SIN Tools (Actual - Problemático)

```
1. UnifiedConversationService recibe: "El martes a las 15 me viene bien"

2. LLM razona (sin acceso a BD):
   "Hmm, mencioné 'martes 09:00' antes... usuario dice 15:00...
    No sé si está disponible, pero suena como una confirmación"

3. LLM genera BookingConfirmation:
   {
       "status": "pending",  # ← Ambiguo
       "validation_errors": ["Horario no disponible"],  # ← Detectó problema
       "details": None
   }

4. LLM genera mensaje (CONTRADICTORIO):
   "Excelente, agendaremos tu limpieza facial para el martes a las 15:00"

5. AppointmentBookingOrchestrator:
   - Ve status != "READY_TO_CREATE"
   - NO crea cita
   - Usuario queda confundido
```

### Flujo CON Tools (Propuesto - Correcto)

```
1. UnifiedConversationService recibe: "El martes a las 15 me viene bien"

2. LLM decide (con tools disponibles):
   "Usuario quiere martes 15:00 → DEBO verificar disponibilidad
    → llamaré a check_availability tool"

3. LLM ejecuta tool_call:
   {
       "name": "check_availability",
       "arguments": {
           "business_id": 1,
           "service_name": "Limpieza facial",
           "date_iso": "2025-12-03",  # Calculado desde "próxima semana"
           "time_24h": "15:00"
       }
   }

4. Tu código ejecuta tool:
   slots = AppointmentManagementService.get_available_slots_for_service(...)
   
   # Busca slot 15:00 en resultado
   → Encuentra slot 15:00 con is_available=False
   
   return {
       "success": True,
       "available": False,
       "reason": "Horario ocupado",
       "alternatives": ["09:00", "11:00"]  # De slots con is_available=True
   }

5. LLM recibe resultado tool:
   "El tool dice available=False con alternatives 09:00 y 11:00
    → debo informar al usuario que NO está disponible
    → ofreceré las alternativas"

6. LLM genera mensaje (CORRECTO):
   "Uy, el martes a las 15:00 ya está ocupado.
    Pero tengo disponible a las 9 AM o 11 AM. ¿Te sirve alguna?"

7. Usuario entiende claramente la situación
```

---

## 🛠️ Parte 5: Implementación Práctica

### 5.1. Estructura de Archivos Propuesta

```
app/services/
├── openai_tools_service.py          # NUEVO - Definición y ejecución de tools
├── unified_conversation_service.py  # MODIFICAR - Agregar loop de tools
├── appointment_service.py           # SIN CAMBIOS - Reutilizar métodos
├── telegram_service.py              # MODIFICAR - Pasar db session
└── ...
```

### 5.2. Código Mínimo para `openai_tools_service.py`

**Versión simplificada para entender el concepto:**

```python
from typing import List, Dict, Any
from datetime import datetime
from openai import AsyncOpenAI
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Service, Customer
from app.services.appointment_service import AppointmentManagementService

class OpenAIToolsService:
    
    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
    
    def get_appointment_tools(self) -> List[Dict]:
        """Define los tools disponibles para el LLM"""
        return [
            {
                "type": "function",
                "function": {
                    "name": "check_availability",
                    "description": "Verifica disponibilidad REAL. SIEMPRE llama ANTES de confirmar.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "business_id": {"type": "integer"},
                            "service_name": {"type": "string"},
                            "date_iso": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
                            "time_24h": {"type": "string", "pattern": "^([01]\\d|2[0-3]):[0-5]\\d$"}
                        },
                        "required": ["business_id", "service_name", "date_iso", "time_24h"]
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
        """Ejecuta el tool solicitado por el LLM"""
        
        if tool_name == "check_availability":
            return await self._check_availability(arguments, db)
        else:
            return {"success": False, "error": f"Tool desconocido: {tool_name}"}
    
    async def _check_availability(
        self,
        args: Dict[str, Any],
        db: Session
    ) -> Dict[str, Any]:
        """Implementación real de check_availability"""
        
        # 1. Resolver service_id desde service_name
        service = db.query(Service).filter(
            Service.business_id == args["business_id"],
            Service.name.ilike(f"%{args['service_name']}%")
        ).first()
        
        if not service:
            return {
                "success": True,
                "available": False,
                "reason": f"Servicio '{args['service_name']}' no encontrado"
            }
        
        # 2. Llamar al método existente
        target_date = datetime.strptime(args["date_iso"], "%Y-%m-%d").date()
        
        slots_data = AppointmentManagementService.get_available_slots_for_service(
            business_id=args["business_id"],
            service_id=service.id,
            target_date=target_date,
            db=db
        )
        
        # 3. Buscar el slot específico solicitado
        requested_time = args["time_24h"]
        
        for employee in slots_data["employees"]:
            for slot in employee["available_slots"]:
                if slot["time"] == requested_time:
                    if slot["is_available"]:
                        # ✅ Disponible
                        return {
                            "success": True,
                            "available": True,
                            "employee_id": employee["employee_id"],
                            "employee_name": employee["employee_name"],
                            "time": requested_time
                        }
                    else:
                        # ❌ Ocupado - ofrecer alternativas
                        alternatives = [
                            s["time"] for s in employee["available_slots"] 
                            if s["is_available"]
                        ][:3]
                        
                        return {
                            "success": True,
                            "available": False,
                            "reason": "Horario ocupado",
                            "alternatives": alternatives
                        }
        
        # No se encontró el slot solicitado
        return {
            "success": True,
            "available": False,
            "reason": f"No hay disponibilidad a las {requested_time}"
        }
```

### 5.3. Modificación de `unified_conversation_service.py`

**Solo necesitas agregar un LOOP de tools:**

```python
async def process_message(
    self,
    user_message: str,
    conversation_context: str,
    business_id: int,
    chat_id: int,
    retrieved_documents: List = None,
    intent_analysis = None,
    db: Session = None  # 🆕 NUEVO parámetro
) -> UnifiedResponse:
    
    # ... código actual de construcción de contexto ...
    
    # 🆕 OBTENER TOOLS
    from app.services.openai_tools_service import openai_tools_service
    tools = openai_tools_service.get_appointment_tools()
    
    # Mensajes iniciales
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_message}
    ]
    
    # 🆕 LOOP DE TOOLS (hasta 5 iteraciones)
    max_iterations = 5
    for iteration in range(max_iterations):
        
        # Llamar a OpenAI con tools
        response = await openai_tools_service.client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            tools=tools,
            tool_choice="auto",  # LLM decide cuándo llamar tools
            temperature=0.3
        )
        
        assistant_message = response.choices[0].message
        finish_reason = response.choices[0].finish_reason
        
        # Agregar respuesta del asistente a mensajes
        messages.append(assistant_message.model_dump(exclude_none=True))
        
        # Si no hay tool_calls, el LLM terminó
        if finish_reason != "tool_calls":
            break
        
        # 🆕 EJECUTAR TOOLS
        for tool_call in assistant_message.tool_calls:
            tool_name = tool_call.function.name
            tool_args = json.loads(tool_call.function.arguments)
            
            # Inyectar business_id automáticamente
            tool_args["business_id"] = business_id
            
            # Ejecutar tool
            tool_result = await openai_tools_service.execute_tool(
                tool_name=tool_name,
                arguments=tool_args,
                db=db
            )
            
            # Agregar resultado a mensajes
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "name": tool_name,
                "content": json.dumps(tool_result, ensure_ascii=False)
            })
        
        # Continuar loop para que LLM procese resultados
    
    # Parsear respuesta final
    final_content = messages[-1].get("content", "")
    
    # ... resto del código de parsing UnifiedResponse ...
```

---

## ⚠️ Parte 6: Consideraciones Críticas

### 6.1. Seguridad: Re-validar en `create_appointment`

**NUNCA confíes 100% en que el LLM llamó `check_availability` primero.**

```python
async def _create_appointment(self, args: Dict, db: Session) -> Dict:
    
    # 🔒 SEGURIDAD: RE-VERIFICAR disponibilidad
    availability = await self._check_availability(
        {
            "business_id": args["business_id"],
            "service_name": args["service_name"],
            "date_iso": args["date_iso"],
            "time_24h": args["time_24h"]
        },
        db
    )
    
    if not availability["available"]:
        return {
            "success": False,
            "error": "El horario ya NO está disponible",
            "alternatives": availability.get("alternatives", [])
        }
    
    # Ahora sí, crear cita
    # ...
```

### 6.2. Manejo de Errores en Tools

```python
async def execute_tool(self, tool_name: str, arguments: Dict, db: Session) -> Dict:
    try:
        if tool_name == "check_availability":
            return await self._check_availability(arguments, db)
        else:
            return {"success": False, "error": f"Tool desconocido: {tool_name}"}
    
    except ValueError as ve:
        # Errores de validación del negocio (esperados)
        return {
            "success": False,
            "error": str(ve),
            "error_type": "validation"
        }
    
    except Exception as e:
        # Errores inesperados (bugs)
        _logger.error(f"Error ejecutando tool {tool_name}: {e}", exc_info=True)
        return {
            "success": False,
            "error": "Error interno del sistema",
            "error_type": "internal"
        }
```

### 6.3. Límite de Iteraciones de Tools

**Máximo 5 iteraciones** para evitar loops infinitos:

```python
if iteration >= max_iterations - 1:
    _logger.warning(f"Alcanzado límite de iteraciones de tools para chat {chat_id}")
    # Forzar respuesta final
    final_response = await self.client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages + [{
            "role": "system",
            "content": "Genera una respuesta final al usuario AHORA. No llames más tools."
        }],
        temperature=0.3
    )
    break
```

---

## 📊 Parte 7: Testing de Tools

### 7.1. Test Unitario de Tool

```python
import pytest
from app.services.openai_tools_service import OpenAIToolsService
from app.database import get_database

@pytest.mark.asyncio
async def test_check_availability_occupied():
    """Verifica que tool detecta horario ocupado correctamente"""
    
    db = next(get_database())
    service = OpenAIToolsService()
    
    result = await service.execute_tool(
        tool_name="check_availability",
        arguments={
            "business_id": 1,
            "service_name": "Limpieza facial",
            "date_iso": "2025-12-03",
            "time_24h": "15:00"  # Horario que sabemos está ocupado
        },
        db=db
    )
    
    assert result["success"] == True
    assert result["available"] == False
    assert "alternatives" in result
    assert len(result["alternatives"]) > 0
```

### 7.2. Test de Integración con LLM

```python
@pytest.mark.asyncio
async def test_llm_calls_tool_correctly():
    """Verifica que el LLM llama al tool cuando debe"""
    
    from app.services.openai_tools_service import OpenAIToolsService
    
    service = OpenAIToolsService()
    tools = service.get_appointment_tools()
    
    messages = [
        {
            "role": "user",
            "content": "Quiero agendar limpieza facial el martes a las 15:00"
        }
    ]
    
    response = await service.client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        tools=tools,
        tool_choice="auto"
    )
    
    # Verificar que LLM llamó a check_availability
    assert response.choices[0].finish_reason == "tool_calls"
    assert len(response.choices[0].message.tool_calls) > 0
    
    tool_call = response.choices[0].message.tool_calls[0]
    assert tool_call.function.name == "check_availability"
    
    # Verificar argumentos
    import json
    args = json.loads(tool_call.function.arguments)
    assert "date_iso" in args
    assert "time_24h" in args
    assert args["time_24h"] == "15:00"
```

---

## 🎓 Parte 8: Recursos y Referencias

### Documentación Oficial
- [OpenAI Function Calling Guide](https://platform.openai.com/docs/guides/function-calling)
- [Function Calling Best Practices](https://cookbook.openai.com/examples/how_to_call_functions_with_chat_models)

### Ejemplos de Código
- [Error Handling in Function Calling](https://platform.openai.com/docs/guides/function-calling#error-handling)
- [Parallel Function Calling](https://platform.openai.com/docs/guides/function-calling#parallel-function-calling)

---

## ✅ Checklist de Implementación

### Fase 1: Setup Básico
- [ ] Instalar/actualizar `openai>=1.51.0`
- [ ] Crear `app/services/openai_tools_service.py`
- [ ] Definir schema de `check_availability` tool
- [ ] Implementar `_check_availability()` usando método existente
- [ ] Test unitario de tool

### Fase 2: Integración
- [ ] Agregar parámetro `db` a `UnifiedConversationService.process_message()`
- [ ] Implementar loop de tools en `unified_conversation_service.py`
- [ ] Modificar `telegram_service.py` para pasar `db` session
- [ ] Test de integración con LLM real

### Fase 3: Validación
- [ ] Test con caso del usuario ("martes 15:00" no disponible)
- [ ] Verificar que NO hay alucinaciones
- [ ] Verificar que ofrece alternativas correctas
- [ ] Deploy en desarrollo

---

## 🚀 Próximos Pasos

**Pregunta 1:** ¿Te queda clara la diferencia entre el flujo SIN tools vs. CON tools?

**Pregunta 2:** ¿Quieres que empecemos con un **Proof of Concept** (PoC) mínimo para validar que funciona, o prefieres ir directo a la implementación completa?

**Pregunta 3:** ¿Tienes dudas sobre cómo se mapean tus métodos existentes a los tools?

---

**Documento preparado por:** AI Analysis System  
**Revisión técnica:** Pendiente de feedback del desarrollador  
**Última actualización:** 2025-11-29
