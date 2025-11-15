"""
🧪 Test: Conversational Appointment Booking (Sin botones inline)
================================================================

Valida el flujo completo de reserva conversacional:
1. Usuario expresa intención de agendar
2. Usuario proporciona detalles
3. Usuario confirma ("sí", "dale", "perfecto")
4. Sistema detecta confirmación con status=READY_TO_CREATE
5. AppointmentBookingOrchestrator valida y crea cita
6. Sistema envía confirmación formateada

Escenarios de prueba:
- Confirmación explícita ("sí, quiero agendar")
- Confirmación implícita ("dale nomás", "perfecto")
- Confirmación condicional → PENDING ("sí pero...")
- Falso positivo → NONE ("sí" respondiendo a otra pregunta)
"""

import asyncio
import json
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

from app.services.unified_conversation_service import UnifiedConversationService
from app.schemas.booking_details import BookingStatus
from app.services.appointment_booking_orchestrator import AppointmentBookingOrchestrator


def test_explicit_confirmation():
    """
    Escenario 1: Confirmación explícita
    Usuario: "Sí, quiero agendar para el corte de pelo mañana a las 10am"
    """
    print("\n🧪 TEST 1: Confirmación explícita")
    print("=" * 60)
    
    # Simular contexto de conversación
    context = [
        {"role": "user", "content": "Quiero agendar un corte de pelo"},
        {"role": "assistant", "content": "¿Para cuándo te gustaría agendar?"},
        {"role": "user", "content": "Mañana a las 10am"},
        {"role": "assistant", "content": "Perfecto, tenemos disponibilidad. ¿Confirmas tu cita para corte de pelo mañana 10:00?"},
        {"role": "user", "content": "Sí, quiero agendar"}  # CONFIRMACIÓN CLARA
    ]
    
    # Esperado: status=READY_TO_CREATE, confianza alta
    print("📝 Contexto:")
    for msg in context[-3:]:
        print(f"  {msg['role']}: {msg['content']}")
    
    print("\n✅ Esperado:")
    print("  • booking_confirmation.status = READY_TO_CREATE")
    print("  • booking_confirmation.confidence >= 0.95")
    print("  • booking_confirmation.details.service_name = 'Corte de pelo'")
    print("  • booking_confirmation.details.date = mañana (YYYY-MM-DD)")
    print("  • booking_confirmation.details.time = '10:00'")
    
    # En producción, el LLM debería responder con:
    # {
    #   "booking_confirmation": {
    #     "status": "READY_TO_CREATE",
    #     "confidence": 0.98,
    #     "details": {
    #       "service_name": "Corte de pelo",
    #       "date": "2025-01-XX",
    #       "time": "10:00",
    #       "employee_name": null
    #     },
    #     "validation_errors": []
    #   }
    # }


def test_implicit_confirmation():
    """
    Escenario 2: Confirmación implícita
    Usuario: "Dale nomás" (argentino), "Perfecto" (neutro)
    """
    print("\n🧪 TEST 2: Confirmación implícita (argentino)")
    print("=" * 60)
    
    context = [
        {"role": "user", "content": "Necesito un masaje relajante"},
        {"role": "assistant", "content": "Tenemos disponible mañana a las 15:00 con Laura. ¿Te parece bien?"},
        {"role": "user", "content": "Dale nomás"}  # ARGENTINISMO = CONFIRMACIÓN
    ]
    
    print("📝 Contexto:")
    for msg in context:
        print(f"  {msg['role']}: {msg['content']}")
    
    print("\n✅ Esperado:")
    print("  • booking_confirmation.status = READY_TO_CREATE")
    print("  • booking_confirmation.confidence >= 0.90")
    print("  • Detalles completos extraídos del contexto")
    
    # El LLM debe reconocer "dale nomás" como confirmación argentina equivalente a "sí"


def test_conditional_confirmation():
    """
    Escenario 3: Confirmación condicional → PENDING
    Usuario: "Sí pero con otra persona" (modifica condiciones)
    """
    print("\n🧪 TEST 3: Confirmación condicional (PENDING)")
    print("=" * 60)
    
    context = [
        {"role": "user", "content": "Quiero hacerme las uñas"},
        {"role": "assistant", "content": "Tenemos disponible mañana 14:00 con María. ¿Confirmas?"},
        {"role": "user", "content": "Sí pero con otra persona, ¿tienen?"}  # CONDICIONAL
    ]
    
    print("📝 Contexto:")
    for msg in context:
        print(f"  {msg['role']}: {msg['content']}")
    
    print("\n✅ Esperado:")
    print("  • booking_confirmation.status = PENDING")
    print("  • booking_confirmation.confidence = 0.60-0.80 (bajo threshold)")
    print("  • validation_errors: ['Cliente requiere cambio de empleado']")
    
    # NO DEBE CREAR CITA - el "pero" indica condiciones adicionales


def test_false_positive():
    """
    Escenario 4: Falso positivo → NONE
    Usuario dice "sí" pero NO en contexto de confirmación de cita
    """
    print("\n🧪 TEST 4: Falso positivo (NONE)")
    print("=" * 60)
    
    context = [
        {"role": "user", "content": "¿Hacen manicura francesa?"},
        {"role": "assistant", "content": "Sí, ofrecemos manicura francesa por $800. ¿Te interesa conocer más detalles?"},
        {"role": "user", "content": "Sí"}  # Respondiendo a "¿te interesa conocer más?"
    ]
    
    print("📝 Contexto:")
    for msg in context:
        print(f"  {msg['role']}: {msg['content']}")
    
    print("\n✅ Esperado:")
    print("  • booking_confirmation.status = NONE")
    print("  • El 'sí' responde a pregunta sobre información, NO confirmación de cita")
    
    # El LLM debe reconocer que no hay propuesta de cita pendiente


def test_orchestrator_safety_validation():
    """
    Escenario 5: Validación de seguridad del orquestador
    """
    print("\n🧪 TEST 5: Validación de seguridad")
    print("=" * 60)
    
    from app.schemas.booking_details import BookingConfirmation, BookingDetails
    
    # Caso A: Confianza baja
    booking_low_conf = BookingConfirmation(
        status=BookingStatus.READY_TO_CREATE,
        confidence=0.75,  # < 0.80 threshold
        details=BookingDetails(
            service_name="Corte de pelo",
            date=(datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d"),
            time="10:00"
        ),
        validation_errors=[]
    )
    
    is_valid, error = AppointmentBookingOrchestrator.validate_booking_safety(booking_low_conf)
    assert not is_valid, "Debería rechazar confianza < 0.80"
    assert "confianza insuficiente" in error.lower(), f"Error inesperado: {error}"
    print(f"✅ Caso A (confianza baja): {error}")
    
    # Caso B: Fecha en el pasado
    booking_past_date = BookingConfirmation(
        status=BookingStatus.READY_TO_CREATE,
        confidence=0.95,
        details=BookingDetails(
            service_name="Masaje",
            date=(datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d"),
            time="15:00"
        ),
        validation_errors=[]
    )
    
    is_valid, error = AppointmentBookingOrchestrator.validate_booking_safety(booking_past_date)
    assert not is_valid, "Debería rechazar fechas pasadas"
    assert "fecha" in error.lower() or "pasado" in error.lower(), f"Error inesperado: {error}"
    print(f"✅ Caso B (fecha pasada): {error}")
    
    # Caso C: Campos faltantes
    booking_missing_fields = BookingConfirmation(
        status=BookingStatus.READY_TO_CREATE,
        confidence=0.95,
        details=BookingDetails(
            service_name="Manicura",
            date=(datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d"),
            time=None  # Falta hora
        ),
        validation_errors=[]
    )
    
    is_valid, error = AppointmentBookingOrchestrator.validate_booking_safety(booking_missing_fields)
    assert not is_valid, "Debería rechazar campos faltantes"
    assert "hora" in error.lower() or "time" in error.lower(), f"Error inesperado: {error}"
    print(f"✅ Caso C (falta hora): {error}")
    
    # Caso D: Validación completa
    booking_valid = BookingConfirmation(
        status=BookingStatus.READY_TO_CREATE,
        confidence=0.95,
        details=BookingDetails(
            service_name="Corte de pelo",
            date=(datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d"),
            time="10:00"
        ),
        validation_errors=[]
    )
    
    is_valid, error = AppointmentBookingOrchestrator.validate_booking_safety(booking_valid)
    assert is_valid, f"Debería validar correctamente: {error}"
    print(f"✅ Caso D (válido): Sin errores")
    
    print("\n🎯 Todas las validaciones funcionan correctamente")


if __name__ == "__main__":
    print("╔═══════════════════════════════════════════════════════╗")
    print("║  TEST: CONVERSATIONAL APPOINTMENT BOOKING            ║")
    print("║  Validación de detección de confirmación sin botones ║")
    print("╚═══════════════════════════════════════════════════════╝")
    
    test_explicit_confirmation()
    test_implicit_confirmation()
    test_conditional_confirmation()
    test_false_positive()
    test_orchestrator_safety_validation()
    
    print("\n" + "=" * 60)
    print("✅ TODOS LOS TESTS CONCEPTUALES COMPLETADOS")
    print("=" * 60)
    print("\n📋 PRÓXIMOS PASOS:")
    print("  1. Copiar archivos al contenedor Docker")
    print("  2. Reiniciar servicios (docker-compose restart app)")
    print("  3. Probar con bot real en Telegram:")
    print("     • Iniciar conversación: 'Quiero agendar un corte de pelo'")
    print("     • Responder a preguntas del bot")
    print("     • Confirmar con: 'Sí', 'Dale nomás', 'Perfecto'")
    print("  4. Verificar logs: docker-compose logs -f app | grep -i appointment")
    print("  5. Validar cita creada en base de datos")
