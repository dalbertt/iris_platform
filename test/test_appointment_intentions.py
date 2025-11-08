"""
Test Suite para FASE 3 - Análisis de Intención Mejorado

Este script valida:
1. Detección correcta de intenciones relacionadas con citas
2. Extracción de preferencias de mensajes naturales
3. Coherencia entre etapa, persona e intención
4. Precisión >= 90% en casos de prueba

Ejecutar:
    python test/test_appointment_intentions.py
    
    O dentro del contenedor Docker:
    docker-compose exec app python /app/test/test_appointment_intentions.py
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
import asyncio
from typing import Dict, List

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(levelname)s:%(name)s:%(message)s'
)
_logger = logging.getLogger(__name__)

# Casos de prueba con mensajes reales y intenciones esperadas
TEST_CASES = [
    # Casos: AGENDAR_CITA
    {
        "message": "Quiero agendar una cita para extensiones de pestañas",
        "expected_intention": "agendar_cita",
        "description": "Solicitud directa de cita con servicio específico"
    },
    {
        "message": "Me gustaría reservar un turno para el martes",
        "expected_intention": "agendar_cita",
        "description": "Reserva con preferencia de día"
    },
    {
        "message": "Necesito apartar un horario para micropigmentación",
        "expected_intention": "agendar_cita",
        "description": "Uso de 'apartar' como sinónimo de agendar"
    },
    
    # Casos: CONSULTAR_DISPONIBILIDAD
    {
        "message": "¿Cuándo tienen disponible?",
        "expected_intention": "consultar_disponibilidad",
        "description": "Pregunta genérica de disponibilidad"
    },
    {
        "message": "¿Qué días atienden?",
        "expected_intention": "consultar_disponibilidad",
        "description": "Consulta de días de operación"
    },
    {
        "message": "¿Tienen horarios en la tarde?",
        "expected_intention": "consultar_disponibilidad",
        "description": "Consulta de horarios específicos"
    },
    {
        "message": "¿Están disponibles el fin de semana?",
        "expected_intention": "consultar_disponibilidad",
        "description": "Consulta de disponibilidad por período"
    },
    
    # Casos: PREFERENCIA_EMPLEADO
    {
        "message": "¿Me puede atender María?",
        "expected_intention": "preferencia_empleado",
        "description": "Solicitud de empleado específico por nombre"
    },
    {
        "message": "¿Quién hace las extensiones de pestañas?",
        "expected_intention": "preferencia_empleado",
        "description": "Pregunta sobre quién realiza servicio"
    },
    {
        "message": "Quisiera con la especialista en volumen ruso",
        "expected_intention": "preferencia_empleado",
        "description": "Preferencia por especialización"
    },
    
    # Casos: MODIFICAR_CITA
    {
        "message": "Necesito cambiar mi cita del jueves",
        "expected_intention": "modificar_cita",
        "description": "Solicitud explícita de cambio"
    },
    {
        "message": "¿Puedo mover mi horario para otro día?",
        "expected_intention": "modificar_cita",
        "description": "Pregunta sobre reprogramación"
    },
    {
        "message": "Quiero reprogramar mi reserva",
        "expected_intention": "modificar_cita",
        "description": "Uso de 'reprogramar'"
    },
    
    # Casos: CANCELAR_CITA
    {
        "message": "Tengo que cancelar mi cita",
        "expected_intention": "cancelar_cita",
        "description": "Cancelación directa"
    },
    {
        "message": "Ya no voy a poder ir el martes",
        "expected_intention": "cancelar_cita",
        "description": "Cancelación implícita"
    },
    {
        "message": "Necesito anular mi reserva",
        "expected_intention": "cancelar_cita",
        "description": "Uso de 'anular'"
    },
    
    # Casos: Intenciones NO relacionadas con citas (para validar que no hay falsos positivos)
    {
        "message": "¿Cuánto cuesta el servicio?",
        "expected_intention": "pedir_precios",
        "description": "Consulta de precios (no debe ser intención de cita)"
    },
    {
        "message": "¿En qué consiste la micropigmentación?",
        "expected_intention": "solicitar_informacion_general",
        "description": "Pregunta informativa (no debe ser intención de cita)"
    },
    {
        "message": "Hola, buenos días",
        "expected_intention": "saludo_inicial",
        "description": "Saludo simple (no debe ser intención de cita)"
    },
]

# Casos para extracción de preferencias
PREFERENCE_TEST_CASES = [
    {
        "message": "Quiero agendar con María para extensiones el martes por la tarde",
        "expected_prefs": {
            "service_mentioned": "extensiones",
            "employee_preference": "María",
            "date_preference": "martes",
            "time_preference": "tarde"
        },
        "description": "Mensaje completo con todas las preferencias"
    },
    {
        "message": "Necesito una cita lo antes posible",
        "expected_prefs": {
            "flexibility": "urgent"
        },
        "description": "Urgencia detectada"
    },
    {
        "message": "Cualquier día está bien para mí",
        "expected_prefs": {
            "flexibility": "flexible"
        },
        "description": "Flexibilidad alta"
    },
    {
        "message": "El 15 de marzo a las 14:00 horas",
        "expected_prefs": {
            "date_preference": "15 de marzo",
            "time_preference": "14:00",
            "flexibility": "specific"
        },
        "description": "Fecha y hora específicas"
    },
]


async def test_intention_detection():
    """Test 1: Validar detección de intenciones relacionadas con citas"""
    _logger.info("\n" + "="*60)
    _logger.info("TEST 1: Detección de Intenciones de Citas")
    _logger.info("="*60)
    
    try:
        from app.services.customer_analysis_service import customer_analysis_service
        
        correct = 0
        total = len(TEST_CASES)
        results = []
        
        for i, test_case in enumerate(TEST_CASES, 1):
            _logger.info(f"\n[{i}/{total}] Testing: {test_case['description']}")
            _logger.info(f"   Mensaje: \"{test_case['message']}\"")
            _logger.info(f"   Intención esperada: {test_case['expected_intention']}")
            
            # Analizar mensaje
            analysis = await customer_analysis_service.analyze_customer_state(
                user_message=test_case['message'],
                conversation_context="",
                chat_id=999,
                business_context="Negocio de belleza especializado en pestañas y micropigmentación"
            )
            
            detected_intention = analysis.intention.value
            is_correct = detected_intention == test_case['expected_intention']
            
            if is_correct:
                correct += 1
                _logger.info(f"   ✅ CORRECTO - Detectó: {detected_intention}")
            else:
                _logger.warning(f"   ❌ INCORRECTO - Detectó: {detected_intention} (esperaba: {test_case['expected_intention']})")
            
            results.append({
                "message": test_case['message'],
                "expected": test_case['expected_intention'],
                "detected": detected_intention,
                "correct": is_correct,
                "stage": analysis.stage.value,
                "persona": analysis.recommended_persona.value,
                "confidence": analysis.confidence_score
            })
        
        # Calcular métricas
        accuracy = (correct / total) * 100
        
        _logger.info("\n" + "="*60)
        _logger.info("RESULTADOS TEST 1")
        _logger.info("="*60)
        _logger.info(f"Casos correctos: {correct}/{total}")
        _logger.info(f"Precisión: {accuracy:.1f}%")
        
        # Mostrar casos incorrectos
        incorrect_cases = [r for r in results if not r['correct']]
        if incorrect_cases:
            _logger.warning(f"\n⚠️ {len(incorrect_cases)} casos incorrectos:")
            for case in incorrect_cases:
                _logger.warning(f"  - \"{case['message'][:50]}...\"")
                _logger.warning(f"    Esperado: {case['expected']} | Detectado: {case['detected']}")
        
        # Validar criterio de aceptación (>= 90%)
        if accuracy >= 90:
            _logger.info(f"\n✅ TEST 1 PASADO - Precisión {accuracy:.1f}% >= 90%")
            return True
        else:
            _logger.error(f"\n❌ TEST 1 FALLIDO - Precisión {accuracy:.1f}% < 90%")
            return False
            
    except Exception as e:
        _logger.error(f"❌ TEST 1 FALLIDO: {e}", exc_info=True)
        return False


async def test_preference_extraction():
    """Test 2: Validar extracción de preferencias de citas"""
    _logger.info("\n" + "="*60)
    _logger.info("TEST 2: Extracción de Preferencias")
    _logger.info("="*60)
    
    try:
        from app.services.customer_analysis_service import customer_analysis_service
        
        correct = 0
        total = len(PREFERENCE_TEST_CASES)
        
        for i, test_case in enumerate(PREFERENCE_TEST_CASES, 1):
            _logger.info(f"\n[{i}/{total}] Testing: {test_case['description']}")
            _logger.info(f"   Mensaje: \"{test_case['message']}\"")
            
            # Extraer preferencias
            prefs = await customer_analysis_service.extract_appointment_preferences(
                user_message=test_case['message'],
                conversation_context=""
            )
            
            _logger.info(f"   Preferencias extraídas:")
            _logger.info(f"     - Servicio: {prefs.get('service_mentioned')}")
            _logger.info(f"     - Empleado: {prefs.get('employee_preference')}")
            _logger.info(f"     - Fecha: {prefs.get('date_preference')}")
            _logger.info(f"     - Hora: {prefs.get('time_preference')}")
            _logger.info(f"     - Flexibilidad: {prefs.get('flexibility')}")
            _logger.info(f"     - Confianza: {prefs.get('confidence', 0):.2f}")
            
            # Validar preferencias esperadas
            is_correct = True
            for key, expected_value in test_case['expected_prefs'].items():
                actual_value = prefs.get(key)
                
                # Validación flexible (contiene el texto esperado)
                if expected_value and actual_value:
                    if isinstance(expected_value, str) and isinstance(actual_value, str):
                        if expected_value.lower() not in actual_value.lower():
                            _logger.warning(f"   ⚠️ {key}: esperaba '{expected_value}', obtuvo '{actual_value}'")
                            is_correct = False
                    elif expected_value != actual_value:
                        _logger.warning(f"   ⚠️ {key}: esperaba '{expected_value}', obtuvo '{actual_value}'")
                        is_correct = False
                elif expected_value and not actual_value:
                    _logger.warning(f"   ⚠️ {key}: esperaba '{expected_value}', obtuvo None")
                    is_correct = False
            
            if is_correct:
                correct += 1
                _logger.info(f"   ✅ CORRECTO")
            else:
                _logger.warning(f"   ❌ INCORRECTO - Revisa los warnings arriba")
        
        # Calcular métricas
        accuracy = (correct / total) * 100
        
        _logger.info("\n" + "="*60)
        _logger.info("RESULTADOS TEST 2")
        _logger.info("="*60)
        _logger.info(f"Casos correctos: {correct}/{total}")
        _logger.info(f"Precisión: {accuracy:.1f}%")
        
        # Validar criterio de aceptación (>= 75% - más flexible porque es extracción compleja)
        if accuracy >= 75:
            _logger.info(f"\n✅ TEST 2 PASADO - Precisión {accuracy:.1f}% >= 75%")
            return True
        else:
            _logger.error(f"\n❌ TEST 2 FALLIDO - Precisión {accuracy:.1f}% < 75%")
            return False
            
    except Exception as e:
        _logger.error(f"❌ TEST 2 FALLIDO: {e}", exc_info=True)
        return False


async def test_coherence():
    """Test 3: Validar coherencia entre etapa, persona e intención"""
    _logger.info("\n" + "="*60)
    _logger.info("TEST 3: Coherencia de Análisis")
    _logger.info("="*60)
    
    try:
        from app.services.customer_analysis_service import customer_analysis_service
        
        # Casos que prueban coherencia
        coherence_cases = [
            {
                "message": "Hola, quisiera saber qué servicios ofrecen",
                "expected_stage": "conciencia",  # awareness en español
                "expected_persona": "explorador",  # explorador en español
                "description": "Mensaje exploratorio inicial"
            },
            {
                "message": "Cuéntame más sobre las extensiones de pestañas, cómo funcionan",
                "expected_stage": "educacion",  # education en español
                "expected_persona": "guia",  # guia en español
                "description": "Búsqueda de información educativa"
            },
            {
                "message": "Quiero agendar una cita para el martes",
                "description": "Intención de cita no fuerza etapa ACCION"
            },
        ]
        
        coherent = 0
        total = len(coherence_cases)
        
        for i, test_case in enumerate(coherence_cases, 1):
            _logger.info(f"\n[{i}/{total}] Testing: {test_case['description']}")
            _logger.info(f"   Mensaje: \"{test_case['message']}\"")
            
            analysis = await customer_analysis_service.analyze_customer_state(
                user_message=test_case['message'],
                conversation_context="",
                chat_id=999,
                business_context="Negocio de belleza"
            )
            
            _logger.info(f"   Análisis:")
            _logger.info(f"     - Etapa: {analysis.stage.value}")
            _logger.info(f"     - Persona: {analysis.recommended_persona.value}")
            _logger.info(f"     - Intención: {analysis.intention.value}")
            _logger.info(f"     - Confianza: {analysis.confidence_score:.2f}")
            
            is_coherent = True
            
            # Validar expectativas si existen
            if 'expected_stage' in test_case and analysis.stage.value != test_case['expected_stage']:
                _logger.warning(f"   ⚠️ Etapa esperada: {test_case['expected_stage']}, obtuvo: {analysis.stage.value}")
                is_coherent = False
            
            if 'expected_persona' in test_case and analysis.recommended_persona.value != test_case['expected_persona']:
                _logger.warning(f"   ⚠️ Persona esperada: {test_case['expected_persona']}, obtuvo: {analysis.recommended_persona.value}")
                is_coherent = False
            
            # Validar que confianza sea razonable
            if analysis.confidence_score < 0.3:
                _logger.warning(f"   ⚠️ Confianza muy baja: {analysis.confidence_score:.2f}")
                is_coherent = False
            
            if is_coherent:
                coherent += 1
                _logger.info(f"   ✅ COHERENTE")
            else:
                _logger.warning(f"   ❌ INCOHERENTE")
        
        accuracy = (coherent / total) * 100
        
        _logger.info("\n" + "="*60)
        _logger.info("RESULTADOS TEST 3")
        _logger.info("="*60)
        _logger.info(f"Casos coherentes: {coherent}/{total}")
        _logger.info(f"Coherencia: {accuracy:.1f}%")
        
        if accuracy >= 80:
            _logger.info(f"\n✅ TEST 3 PASADO - Coherencia {accuracy:.1f}% >= 80%")
            return True
        else:
            _logger.error(f"\n❌ TEST 3 FALLIDO - Coherencia {accuracy:.1f}% < 80%")
            return False
            
    except Exception as e:
        _logger.error(f"❌ TEST 3 FALLIDO: {e}", exc_info=True)
        return False


async def run_all_tests():
    """Ejecuta todos los tests y reporta resultados"""
    _logger.info("\n" + "🚀"*30)
    _logger.info("INICIANDO TEST SUITE - FASE 3: Análisis de Intención Mejorado")
    _logger.info("🚀"*30 + "\n")
    
    results = {
        "Test 1 - Detección de Intenciones": await test_intention_detection(),
        "Test 2 - Extracción de Preferencias": await test_preference_extraction(),
        "Test 3 - Coherencia de Análisis": await test_coherence()
    }
    
    # Resumen final
    _logger.info("\n" + "="*60)
    _logger.info("RESUMEN DE RESULTADOS")
    _logger.info("="*60)
    
    passed = sum(1 for result in results.values() if result)
    total = len(results)
    
    for test_name, result in results.items():
        status = "✅ PASADO" if result else "❌ FALLIDO"
        _logger.info(f"{test_name}: {status}")
    
    _logger.info("="*60)
    _logger.info(f"Total: {passed}/{total} tests pasados ({passed/total*100:.1f}%)")
    _logger.info("="*60)
    
    if passed == total:
        _logger.info("🎉 ¡TODOS LOS TESTS PASARON!")
        _logger.info("✅ FASE 3 - Análisis de Intención Mejorado: COMPLETADA")
    else:
        _logger.error(f"⚠️ {total - passed} test(s) fallaron")
        _logger.error("Por favor revisa los logs arriba para detalles")


if __name__ == "__main__":
    asyncio.run(run_all_tests())
