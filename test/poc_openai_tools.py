"""
Prueba de Concepto: OpenAI Tools para Confirmaciones de Citas

Este script valida que OpenAI Tools resuelve el problema de confirmaciones
falsas al forzar al LLM a ejecutar validaciones reales en la base de datos.

Caso de prueba: "Quiero cita el martes a las 15:00"
- Sistema debe llamar check_availability tool
- Si no disponible → NO generar confirmación
- Ofrecer alternativas basadas en datos reales
"""

import asyncio
import json
import os
from datetime import datetime, date, time, timedelta
from typing import Dict, List, Optional
from pydantic import BaseModel

# Importar OpenAI (asegúrate de tener openai>=1.0.0)
try:
    from openai import AsyncOpenAI
except ImportError:
    print("❌ ERROR: Instala openai>=1.0.0 con: poetry add openai")
    exit(1)


# ============================================================================
# 1. DEFINICIÓN DE TOOLS (JSON Schema)
# ============================================================================

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "check_availability",
            "description": "Verifica si un horario específico está disponible para agendar una cita. SIEMPRE usa esta herramienta ANTES de confirmar una cita.",
            "parameters": {
                "type": "object",
                "properties": {
                    "service_name": {
                        "type": "string",
                        "description": "Nombre del servicio solicitado (ej: 'limpieza facial', 'corte de cabello')"
                    },
                    "date": {
                        "type": "string",
                        "description": "Fecha solicitada en formato YYYY-MM-DD (ej: '2025-12-03')"
                    },
                    "time": {
                        "type": "string",
                        "description": "Hora solicitada en formato HH:MM (ej: '15:00', '09:30')"
                    },
                    "employee_name": {
                        "type": "string",
                        "description": "Nombre del profesional preferido (opcional)"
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
            "description": "Obtiene todos los horarios disponibles para un servicio en una fecha específica. Úsala cuando el cliente pregunta '¿qué horarios tienen?' o cuando check_availability retorna false.",
            "parameters": {
                "type": "object",
                "properties": {
                    "service_name": {
                        "type": "string",
                        "description": "Nombre del servicio"
                    },
                    "date": {
                        "type": "string",
                        "description": "Fecha en formato YYYY-MM-DD"
                    }
                },
                "required": ["service_name", "date"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_appointment",
            "description": "Crea una cita confirmada. SOLO úsala DESPUÉS de que check_availability retorne available=true Y el cliente confirme explícitamente.",
            "parameters": {
                "type": "object",
                "properties": {
                    "service_name": {
                        "type": "string",
                        "description": "Nombre del servicio"
                    },
                    "date": {
                        "type": "string",
                        "description": "Fecha en formato YYYY-MM-DD"
                    },
                    "time": {
                        "type": "string",
                        "description": "Hora en formato HH:MM"
                    },
                    "client_name": {
                        "type": "string",
                        "description": "Nombre completo del cliente"
                    },
                    "client_phone": {
                        "type": "string",
                        "description": "Teléfono del cliente"
                    },
                    "employee_name": {
                        "type": "string",
                        "description": "Profesional asignado (opcional)"
                    }
                },
                "required": ["service_name", "date", "time", "client_name"]
            }
        }
    }
]


# ============================================================================
# 2. SIMULACIÓN DE BASE DE DATOS (Mock)
# ============================================================================

# Simula horarios ocupados (en producción viene de la BD)
OCCUPIED_SLOTS = {
    "2024-12-03": {  # Martes 3 de diciembre 2024
        "15:00": {"service": "Limpieza Facial", "client": "María González"},
        "16:00": {"service": "Manicure", "client": "Ana Pérez"},
        "10:00": {"service": "Corte de Cabello", "client": "Carlos Ruiz"}
    }
}

# Horarios de operación del salón
BUSINESS_HOURS = {
    "monday": [(time(9, 0), time(13, 0)), (time(14, 0), time(18, 0))],
    "tuesday": [(time(9, 0), time(13, 0)), (time(14, 0), time(18, 0))],
    "wednesday": [(time(9, 0), time(13, 0)), (time(14, 0), time(18, 0))],
    "thursday": [(time(9, 0), time(13, 0)), (time(14, 0), time(18, 0))],
    "friday": [(time(9, 0), time(13, 0)), (time(14, 0), time(18, 0))],
    "saturday": [(time(10, 0), time(14, 0))],
}


# ============================================================================
# 3. IMPLEMENTACIÓN DE TOOLS (Lógica de negocio)
# ============================================================================

def tool_check_availability(service_name: str, date: str, time: str, employee_name: str = None) -> Dict:
    """
    Simula AppointmentManagementService.get_available_slots_for_service()
    En producción, esto haría queries a PostgreSQL
    """
    date_str = date
    time_str = time
    print(f"\n🔍 EJECUTANDO: check_availability(service={service_name}, date={date_str}, time={time_str})")
    
    # Validar formato de fecha
    try:
        target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        target_time = datetime.strptime(time_str, "%H:%M").time()
    except ValueError:
        return {
            "available": False,
            "reason": "Formato de fecha/hora inválido",
            "alternatives": []
        }
    
    # Verificar si el slot está ocupado
    date_key = date_str
    time_key = time_str
    
    if date_key in OCCUPIED_SLOTS and time_key in OCCUPIED_SLOTS[date_key]:
        occupied_info = OCCUPIED_SLOTS[date_key][time_key]
        return {
            "available": False,
            "reason": f"El horario {time_str} del {date_str} ya está ocupado por {occupied_info['client']} para {occupied_info['service']}",
            "slot_status": "occupied",
            "occupied_by": occupied_info,
            "message": "Horario no disponible"
        }
    
    # Verificar horario de negocio
    day_name = target_date.strftime("%A").lower()
    if day_name not in BUSINESS_HOURS:
        return {
            "available": False,
            "reason": "El salón está cerrado ese día",
            "slot_status": "closed"
        }
    
    # Slot disponible
    return {
        "available": True,
        "slot_status": "available",
        "employee": employee_name or "Profesional disponible",
        "service": service_name,
        "datetime": f"{date_str} {time_str}",
        "message": "Horario disponible para agendar"
    }


def tool_get_available_slots(service_name: str, date: str) -> Dict:
    """
    Simula obtener todos los slots disponibles para una fecha
    """
    date_str = date
    print(f"\n📅 EJECUTANDO: get_available_slots(service={service_name}, date={date_str})")
    
    try:
        target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return {"available_slots": [], "error": "Formato de fecha inválido"}
    
    day_name = target_date.strftime("%A").lower()
    
    if day_name not in BUSINESS_HOURS:
        return {
            "date": date_str,
            "day_of_week": day_name,
            "available_slots": [],
            "message": "El salón está cerrado ese día"
        }
    
    # Generar slots disponibles (cada 30 min)
    available_slots = []
    for start_time, end_time in BUSINESS_HOURS[day_name]:
        current = datetime.combine(target_date, start_time)
        end = datetime.combine(target_date, end_time)
        
        while current < end:
            time_str = current.strftime("%H:%M")
            
            # Verificar si está ocupado
            is_occupied = (date_str in OCCUPIED_SLOTS and 
                          time_str in OCCUPIED_SLOTS[date_str])
            
            if not is_occupied:
                available_slots.append({
                    "time": time_str,
                    "duration_minutes": 60,
                    "employee": "Profesional disponible"
                })
            
            current += timedelta(minutes=30)
    
    return {
        "date": date_str,
        "day_of_week": day_name,
        "service": service_name,
        "available_slots": available_slots,
        "total_available": len(available_slots),
        "message": f"Encontrados {len(available_slots)} horarios disponibles"
    }


def tool_create_appointment(
    service_name: str, 
    date: str, 
    time: str, 
    client_name: str,
    client_phone: str = None,
    employee_name: str = None
) -> Dict:
    """
    Simula creación de cita (en producción hace INSERT en PostgreSQL)
    """
    date_str = date
    time_str = time
    print(f"\n✅ EJECUTANDO: create_appointment(client={client_name}, service={service_name}, datetime={date_str} {time_str})")
    
    # En producción, esto llamaría a AppointmentManagementService.create_appointment()
    return {
        "success": True,
        "appointment_id": 12345,
        "confirmation_code": "CONF-2025-001",
        "client_name": client_name,
        "service": service_name,
        "datetime": f"{date_str} {time_str}",
        "employee": employee_name or "Asignado automáticamente",
        "status": "confirmed",
        "message": f"Cita confirmada para {client_name} el {date_str} a las {time_str}"
    }


# ============================================================================
# 4. DISPATCHER DE TOOLS
# ============================================================================

def execute_tool(tool_name: str, arguments: Dict) -> str:
    """
    Ejecuta la herramienta solicitada y retorna el resultado como JSON string
    """
    print(f"\n🔧 DISPATCHER: Ejecutando {tool_name} con args: {arguments}")
    
    if tool_name == "check_availability":
        result = tool_check_availability(**arguments)
    elif tool_name == "get_available_slots":
        result = tool_get_available_slots(**arguments)
    elif tool_name == "create_appointment":
        result = tool_create_appointment(**arguments)
    else:
        result = {"error": f"Tool {tool_name} no implementado"}
    
    return json.dumps(result, ensure_ascii=False)


# ============================================================================
# 5. LOOP DE CONVERSACIÓN CON TOOLS
# ============================================================================

async def chat_with_tools(user_message: str, conversation_history: List[Dict] = None):
    """
    Maneja una conversación con soporte para OpenAI Tools
    
    Args:
        user_message: Mensaje del usuario
        conversation_history: Historial previo de mensajes
    """
    
    # Inicializar cliente de OpenAI
    client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    
    # Construir mensajes
    messages = conversation_history or []
    
    # System prompt (crítico para que use tools correctamente)
    if not messages or messages[0]["role"] != "system":
        messages.insert(0, {
            "role": "system",
            "content": """Eres Iris, asistente virtual de un salón de belleza cubano.

REGLAS CRÍTICAS PARA CITAS:
1. SIEMPRE usa check_availability ANTES de confirmar cualquier cita
2. NUNCA confirmes una cita si check_availability retorna available=false
3. Si el horario no está disponible, usa get_available_slots para ofrecer alternativas REALES
4. SOLO usa create_appointment cuando:
   - check_availability retornó available=true
   - El cliente confirmó explícitamente ("sí, perfecto", "dale", etc.)

ESTILO CONVERSACIONAL CUBANO:
- Tutea (tú, no usted)
- Usa diminutivos (horita, rapidito)
- Verbos de acción (dale, vamos, perfecto)
- Empatía: "Te entiendo", "Qué pena", "Me alegra"

Si un horario NO está disponible, responde con empatía:
"Ay, qué pena mi amor, pero ese horario ya está ocupado. Déjame ver qué tengo disponible para ti..."
"""
        })
    
    # Agregar mensaje del usuario
    messages.append({"role": "user", "content": user_message})
    
    print(f"\n💬 USUARIO: {user_message}")
    print("=" * 80)
    
    # Loop de ejecución de tools (máximo 5 iteraciones para evitar loops infinitos)
    max_iterations = 5
    iteration = 0
    
    while iteration < max_iterations:
        iteration += 1
        print(f"\n🔄 ITERACIÓN {iteration}/{max_iterations}")
        
        # Llamar a OpenAI con tools
        response = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",  # El modelo decide si usar tools
            temperature=0.3
        )
        
        assistant_message = response.choices[0].message
        
        # Verificar si el modelo quiere usar tools
        if assistant_message.tool_calls:
            print(f"\n🤖 ASISTENTE quiere ejecutar {len(assistant_message.tool_calls)} tool(s)")
            
            # Agregar mensaje del asistente al historial
            messages.append({
                "role": "assistant",
                "content": assistant_message.content,
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments
                        }
                    }
                    for tc in assistant_message.tool_calls
                ]
            })
            
            # Ejecutar cada tool call
            for tool_call in assistant_message.tool_calls:
                tool_name = tool_call.function.name
                tool_args = json.loads(tool_call.function.arguments)
                
                # Ejecutar el tool
                tool_result = execute_tool(tool_name, tool_args)
                
                print(f"\n📊 RESULTADO: {tool_result[:200]}...")
                
                # Agregar resultado al historial
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": tool_result
                })
            
            # Continuar el loop para que el modelo procese los resultados
            continue
        
        # Si no hay tool calls, el modelo ha terminado
        final_response = assistant_message.content
        print(f"\n✨ IRIS: {final_response}")
        print("=" * 80)
        
        # Agregar respuesta final al historial
        messages.append({"role": "assistant", "content": final_response})
        
        return {
            "response": final_response,
            "conversation_history": messages,
            "iterations": iteration
        }
    
    # Si llegamos aquí, excedimos las iteraciones
    print("\n⚠️ ADVERTENCIA: Se alcanzó el límite de iteraciones")
    return {
        "response": "Lo siento, tuve un problema procesando tu solicitud. ¿Podrías intentarlo de nuevo?",
        "conversation_history": messages,
        "iterations": iteration
    }


# ============================================================================
# 6. CASOS DE PRUEBA
# ============================================================================

async def test_case_occupied_slot():
    """
    TEST CRÍTICO: Reproducir el bug de "martes 15:00"
    
    Comportamiento esperado:
    1. Usuario pide cita martes 15:00
    2. Sistema llama check_availability
    3. check_availability retorna available=false (slot ocupado)
    4. Sistema NO confirma la cita
    5. Sistema ofrece horarios alternativos usando get_available_slots
    """
    print("\n" + "="*80)
    print("🧪 TEST CASE 1: Horario Ocupado (Bug 'martes 15:00')")
    print("="*80)
    
    result = await chat_with_tools(
        "Hola, quiero agendar una limpieza facial para el martes 3 de diciembre a las 15:00"
    )
    
    # Validaciones
    response_lower = result["response"].lower()
    
    print("\n" + "="*80)
    print("📋 VALIDACIÓN DE RESULTADOS:")
    print("="*80)
    
    # ✅ NO debe contener palabras de confirmación
    confirmation_words = ["confirmada", "agendada", "lista", "perfecto", "excelente"]
    has_confirmation = any(word in response_lower for word in confirmation_words)
    
    # ✅ DEBE mencionar que el horario está ocupado o no disponible
    unavailable_words = ["ocupado", "no disponible", "no está disponible", "ya está", "pena"]
    mentions_unavailable = any(word in response_lower for word in unavailable_words)
    
    # ✅ DEBE ofrecer alternativas
    offers_alternatives = "alternativ" in response_lower or "otro" in response_lower or "disponible" in response_lower
    
    print(f"❌ Contiene confirmación falsa: {has_confirmation}")
    print(f"✅ Menciona horario no disponible: {mentions_unavailable}")
    print(f"✅ Ofrece alternativas: {offers_alternatives}")
    
    if not has_confirmation and mentions_unavailable:
        print("\n✅ ¡TEST EXITOSO! El problema está resuelto.")
    else:
        print("\n❌ TEST FALLIDO: El sistema aún genera confirmaciones falsas")
    
    return result


async def test_case_available_slot():
    """
    TEST: Horario disponible (flujo exitoso)
    """
    print("\n" + "="*80)
    print("🧪 TEST CASE 2: Horario Disponible (Flujo Exitoso)")
    print("="*80)
    
    conversation_history = []
    
    # Primera interacción
    result1 = await chat_with_tools(
        "Quiero una manicure para el martes 3 de diciembre a las 11:00",
        conversation_history
    )
    conversation_history = result1["conversation_history"]
    
    # Confirmación del usuario
    result2 = await chat_with_tools(
        "Sí, dale, confírmala por favor. Mi nombre es Laura Pérez",
        conversation_history
    )
    
    print("\n" + "="*80)
    print("📋 VALIDACIÓN:")
    print("="*80)
    print(f"✅ Iteraciones: {result2['iterations']}")
    print(f"✅ Respuesta final contiene confirmación: {'confirmada' in result2['response'].lower()}")
    
    return result2


async def test_case_ask_availability():
    """
    TEST: Cliente pregunta qué horarios hay disponibles
    """
    print("\n" + "="*80)
    print("🧪 TEST CASE 3: Consultar Disponibilidad")
    print("="*80)
    
    result = await chat_with_tools(
        "¿Qué horarios tienes disponibles para corte de cabello el miércoles?"
    )
    
    return result


# ============================================================================
# 7. MAIN
# ============================================================================

async def main():
    """
    Ejecuta los casos de prueba
    """
    print("\n" + "🎯"*40)
    print("PRUEBA DE CONCEPTO: OpenAI Tools para Sistema de Citas")
    print("🎯"*40)
    
    # Verificar API key
    if not os.getenv("OPENAI_API_KEY"):
        print("\n❌ ERROR: Variable OPENAI_API_KEY no configurada")
        print("Configúrala con: $env:OPENAI_API_KEY='sk-...'")
        return
    
    try:
        # Test 1: El caso crítico (bug actual)
        await test_case_occupied_slot()
        
        print("\n\n" + "⏳"*40)
        print("Esperando 3 segundos antes del siguiente test...")
        print("⏳"*40)
        await asyncio.sleep(3)
        
        # Test 2: Flujo exitoso
        await test_case_available_slot()
        
        print("\n\n" + "⏳"*40)
        print("Esperando 3 segundos antes del siguiente test...")
        print("⏳"*40)
        await asyncio.sleep(3)
        
        # Test 3: Consulta de disponibilidad
        await test_case_ask_availability()
        
        print("\n\n" + "✅"*40)
        print("PRUEBAS COMPLETADAS")
        print("✅"*40)
        
    except Exception as e:
        print(f"\n❌ ERROR DURANTE LA EJECUCIÓN: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
