"""
Test End-to-End del Flujo Conversacional de Servicios Profesionales

Valida:
- Naturalidad de las conversaciones
- Menciones apropiadas de empleados y disponibilidad
- CTAs conversacionales proactivos
- Timing correcto de botones de agendamiento
- Vocabulario orientado a servicios (no productos)
- Flujo completo: consulta info → pregunta precio → pregunta disponibilidad → agendamiento

Autor: Sistema optimizado para servicios profesionales
Fecha: 2025-01-13
"""

import asyncio
import json
from typing import List, Dict, Tuple
from dataclasses import dataclass

# Simular las dependencias principales
@dataclass
class TestConversation:
    """Representa una conversación de prueba"""
    name: str
    description: str
    messages: List[Tuple[str, List[str]]]  # (user_message, expected_keywords)
    should_show_button: bool
    expected_intention: str
    
    
# ==================== CASOS DE PRUEBA ====================

TEST_CONVERSATIONS = [
    TestConversation(
        name="Consulta Inicial - Extensiones de Pestañas",
        description="Cliente pregunta sobre servicio específico, esperamos mención de profesional y precio",
        messages=[
            (
                "Hola, quisiera información sobre extensiones de pestañas",
                ["extensiones", "pestañas", "precio", "duración", "maría", "especialista"]
            )
        ],
        should_show_button=False,
        expected_intention="SOLICITAR_INFO_GENERAL"
    ),
    
    TestConversation(
        name="Consulta de Precio y Duración",
        description="Cliente pregunta precio específico, esperamos respuesta directa con profesional",
        messages=[
            (
                "¿Cuánto cuesta el servicio de extensiones de pestañas?",
                ["$", "45", "precio", "90", "minutos", "duración", "maría"]
            )
        ],
        should_show_button=False,
        expected_intention="PEDIR_PRECIOS"
    ),
    
    TestConversation(
        name="Consulta de Disponibilidad",
        description="Cliente pregunta disponibilidad, esperamos mención de días y CTA conversacional",
        messages=[
            (
                "¿Cuándo tienen disponible para extensiones de pestañas?",
                ["disponibilidad", "martes", "jueves", "semana", "agendar", "cita", "maría"]
            )
        ],
        should_show_button=True,
        expected_intention="CONSULTAR_DISPONIBILIDAD"
    ),
    
    TestConversation(
        name="Preferencia de Empleado",
        description="Cliente pregunta por profesional específico, esperamos info del empleado",
        messages=[
            (
                "¿María puede hacerme las extensiones?",
                ["maría", "puede", "especialista", "disponibilidad", "volumen ruso"]
            )
        ],
        should_show_button=True,
        expected_intention="PREFERENCIA_EMPLEADO"
    ),
    
    TestConversation(
        name="Intención Directa de Agendar",
        description="Cliente quiere agendar directamente, esperamos inicio de flujo",
        messages=[
            (
                "Quiero agendar una cita para extensiones de pestañas",
                ["agendar", "cita", "servicio", "fecha", "horario", "maría"]
            )
        ],
        should_show_button=True,
        expected_intention="AGENDAR_CITA"
    ),
    
    TestConversation(
        name="Flujo Completo - Consulta a Agendamiento",
        description="Conversación completa desde consulta inicial hasta intención de agendar",
        messages=[
            (
                "Hola, qué servicios de pestañas ofrecen?",
                ["extensiones", "laminado", "lifting", "pestañas"]
            ),
            (
                "Me interesa el servicio de extensiones, cuánto cuesta?",
                ["$", "45", "precio", "90", "minutos"]
            ),
            (
                "¿Cuándo tienen disponible?",
                ["disponibilidad", "martes", "jueves", "agendar", "cita"]
            ),
            (
                "Perfecto, quiero agendar para el martes",
                ["agendar", "cita", "martes", "servicio"]
            )
        ],
        should_show_button=True,
        expected_intention="AGENDAR_CITA"
    ),
    
    TestConversation(
        name="Comparación de Servicios",
        description="Cliente compara múltiples servicios, esperamos info comparativa",
        messages=[
            (
                "¿Cuál es la diferencia entre extensiones y laminado de pestañas?",
                ["extensiones", "laminado", "diferencia", "duración", "precio"]
            )
        ],
        should_show_button=False,
        expected_intention="COMPARAR_OPCIONES"
    ),
    
    TestConversation(
        name="Consulta sobre Empleados",
        description="Cliente pregunta por profesionales disponibles",
        messages=[
            (
                "¿Qué especialistas tienen para extensiones de pestañas?",
                ["maría", "especialista", "profesional", "experta", "volumen ruso"]
            )
        ],
        should_show_button=False,
        expected_intention="PREFERENCIA_EMPLEADO"
    ),
    
    TestConversation(
        name="Consulta Técnica de Servicio",
        description="Cliente pregunta sobre procedimiento técnico",
        messages=[
            (
                "¿Cómo es el procedimiento de extensiones volumen ruso?",
                ["procedimiento", "técnica", "volumen ruso", "duración", "maría"]
            )
        ],
        should_show_button=False,
        expected_intention="CONSULTA_TECNICA"
    ),
    
    TestConversation(
        name="Servicio No Disponible",
        description="Cliente pregunta por servicio que no existe, esperamos alternativas",
        messages=[
            (
                "¿Hacen microblading de cejas?",
                ["no tenemos", "no ofrecemos", "servicios disponibles", "pestañas"]
            )
        ],
        should_show_button=False,
        expected_intention="SOLICITAR_INFO_GENERAL"
    ),
    
    TestConversation(
        name="Consulta de Horarios Específicos",
        description="Cliente pregunta por horarios específicos del negocio",
        messages=[
            (
                "¿A qué hora abren los martes?",
                ["horario", "martes", "disponibilidad", "mañana", "tarde"]
            )
        ],
        should_show_button=False,
        expected_intention="CONSULTAR_DISPONIBILIDAD"
    ),
    
    TestConversation(
        name="Pregunta sobre Requisitos del Servicio",
        description="Cliente pregunta qué debe hacer antes del servicio",
        messages=[
            (
                "¿Necesito prepararme antes de las extensiones de pestañas?",
                ["requisitos", "preparación", "sin maquillaje", "limpio"]
            )
        ],
        should_show_button=False,
        expected_intention="CONSULTA_TECNICA"
    ),
    
    TestConversation(
        name="Interés con Objeción de Precio",
        description="Cliente muestra interés pero objeta precio, esperamos manejo empático",
        messages=[
            (
                "Me interesan las extensiones pero me parece caro $45",
                ["entiendo", "calidad", "certificada", "experta", "duración", "valor"]
            )
        ],
        should_show_button=False,
        expected_intention="EXPRESAR_OBJECION"
    ),
    
    TestConversation(
        name="Consulta Multi-Servicio",
        description="Cliente pregunta por varios servicios a la vez",
        messages=[
            (
                "¿Cuánto cuestan las extensiones, el laminado y el lifting?",
                ["extensiones", "45", "laminado", "30", "lifting", "25", "precio"]
            )
        ],
        should_show_button=False,
        expected_intention="PEDIR_PRECIOS"
    ),
    
    TestConversation(
        name="Cambio de Servicio Durante Conversación",
        description="Cliente cambia de interés de un servicio a otro",
        messages=[
            (
                "Me interesa el laminado de pestañas",
                ["laminado", "30", "60", "minutos"]
            ),
            (
                "Mejor cuéntame sobre las extensiones",
                ["extensiones", "45", "90", "maría", "volumen ruso"]
            )
        ],
        should_show_button=False,
        expected_intention="SOLICITAR_INFO_GENERAL"
    )
]


# ==================== VALIDADORES ====================

def validate_response_keywords(response: str, expected_keywords: List[str]) -> Tuple[bool, List[str]]:
    """
    Valida que la respuesta contenga las palabras clave esperadas
    
    Returns:
        (todas_encontradas, keywords_faltantes)
    """
    response_lower = response.lower()
    missing_keywords = [kw for kw in expected_keywords if kw.lower() not in response_lower]
    
    return len(missing_keywords) == 0, missing_keywords


def validate_service_vocabulary(response: str) -> Tuple[bool, List[str]]:
    """
    Valida que se use vocabulario de servicios, no de e-commerce
    
    Returns:
        (vocabulario_correcto, palabras_incorrectas)
    """
    # Vocabulario prohibido (e-commerce)
    forbidden_words = [
        "comprar", "compra", "carrito", "agregar al carrito", "checkout",
        "pedido", "orden", "crear pedido", "envío", "delivery", "pagar"
    ]
    
    response_lower = response.lower()
    incorrect_words = [word for word in forbidden_words if word in response_lower]
    
    return len(incorrect_words) == 0, incorrect_words


def validate_employee_mention_quality(response: str) -> bool:
    """
    Valida que las menciones de empleados sean naturales y contextuales
    """
    # Patrones de mención natural de empleados
    good_patterns = [
        "maría", "nuestra especialista", "experta en", "certificada", 
        "puede atenderte", "profesional"
    ]
    
    response_lower = response.lower()
    mentions = sum(1 for pattern in good_patterns if pattern in response_lower)
    
    # Si menciona empleado, debe hacerlo de forma contextual (al menos 2 patrones)
    if "maría" in response_lower:
        return mentions >= 2
    
    return True


def validate_cta_naturalness(response: str, should_have_cta: bool) -> Tuple[bool, str]:
    """
    Valida que los CTAs sean naturales y conversacionales
    
    Returns:
        (cta_apropiado, mensaje_validacion)
    """
    # CTAs naturales esperados
    natural_ctas = [
        "¿te gustaría", "¿qué día", "¿quieres agendar", "podemos agendarte",
        "¿prefieres", "te viene mejor", "puedo ayudarte a agendar"
    ]
    
    # CTAs robóticos o muy forzados
    robotic_ctas = [
        "haga clic", "presione el botón", "use el botón", "pulse agendar"
    ]
    
    response_lower = response.lower()
    
    has_natural_cta = any(cta in response_lower for cta in natural_ctas)
    has_robotic_cta = any(cta in response_lower for cta in robotic_ctas)
    
    if should_have_cta:
        if has_natural_cta and not has_robotic_cta:
            return True, "CTA natural detectado correctamente"
        elif has_robotic_cta:
            return False, "CTA demasiado robótico detectado"
        else:
            return False, "Falta CTA conversacional esperado"
    else:
        if has_robotic_cta:
            return False, "CTA robótico detectado cuando no debería haber"
        return True, "Sin CTA forzado (correcto)"


# ==================== RUNNER DE TESTS ====================

def run_test_conversation(test: TestConversation) -> Dict:
    """
    Ejecuta una conversación de prueba y retorna resultados
    
    En un entorno real, esto llamaría al RAG pipeline.
    Por ahora, valida la estructura del test.
    """
    print(f"\n{'='*80}")
    print(f"TEST: {test.name}")
    print(f"{'='*80}")
    print(f"Descripción: {test.description}")
    print(f"Mensajes: {len(test.messages)}")
    print(f"Debe mostrar botón: {test.should_show_button}")
    print(f"Intención esperada: {test.expected_intention}")
    
    results = {
        "test_name": test.name,
        "passed": True,
        "validations": []
    }
    
    for i, (user_msg, expected_kw) in enumerate(test.messages, 1):
        print(f"\n--- Mensaje {i} ---")
        print(f"Usuario: {user_msg}")
        print(f"Keywords esperadas: {', '.join(expected_kw)}")
        
        # En producción, aquí se llamaría al RAG pipeline
        # response, customer_analysis = await query_rag_pipeline(user_msg, business_id, context, chat_id)
        
        # Por ahora, validamos la estructura del test
        validation = {
            "message_num": i,
            "user_message": user_msg,
            "expected_keywords": expected_kw,
            "status": "READY_FOR_EXECUTION"
        }
        
        results["validations"].append(validation)
    
    return results


def run_all_tests():
    """
    Ejecuta todos los tests de conversación
    """
    print("="*80)
    print("TEST END-TO-END: FLUJO CONVERSACIONAL DE SERVICIOS PROFESIONALES")
    print("="*80)
    print(f"\nTotal de tests: {len(TEST_CONVERSATIONS)}")
    print(f"Fecha: 2025-01-13")
    
    all_results = []
    
    for test in TEST_CONVERSATIONS:
        result = run_test_conversation(test)
        all_results.append(result)
    
    # Resumen
    print(f"\n{'='*80}")
    print("RESUMEN DE TESTS")
    print(f"{'='*80}")
    
    for result in all_results:
        status = "✅ READY" if result["passed"] else "❌ FAIL"
        print(f"{status} - {result['test_name']}")
    
    print(f"\n{'='*80}")
    print("INSTRUCCIONES PARA EJECUCIÓN MANUAL:")
    print(f"{'='*80}")
    print("""
1. Iniciar Docker: docker-compose up -d
2. Verificar logs: docker-compose logs -f app
3. Crear business de prueba en /docs (business_id=1)
4. Sincronizar empleados: POST /api/v1/rag-test/sync-employees/1
5. Sincronizar disponibilidad: POST /api/v1/rag-test/sync-availability/1
6. Abrir Telegram y chatear con el bot
7. Ejecutar cada conversación de prueba manualmente
8. Validar:
   - Naturalidad de respuestas
   - Menciones de empleados por nombre
   - Menciones de disponibilidad
   - CTAs conversacionales (no robóticos)
   - Botón aparece solo cuando se espera
   - Vocabulario de servicios (NO e-commerce)
   - Flujo completo sin interrupciones

CRITERIOS DE ÉXITO:
✅ 100% de respuestas usan vocabulario de servicios
✅ 90%+ de respuestas mencionan empleados cuando es relevante
✅ 90%+ de respuestas incluyen CTAs conversacionales naturales
✅ Botones aparecen solo en intenciones de agendamiento
✅ Flujos completos funcionan sin fricciones
✅ Respuestas son empáticas y personalizadas según etapa del cliente
""")


# ==================== MAIN ====================

if __name__ == "__main__":
    print("""
    ╔════════════════════════════════════════════════════════════════════╗
    ║  TEST DE FLUJO CONVERSACIONAL - SERVICIOS PROFESIONALES            ║
    ║  Sistema optimizado para agendamiento de citas                     ║
    ╚════════════════════════════════════════════════════════════════════╝
    """)
    
    run_all_tests()
    
    print("""
    ╔════════════════════════════════════════════════════════════════════╗
    ║  Tests preparados exitosamente                                     ║
    ║  Ejecutar manualmente en Telegram para validación completa         ║
    ╚════════════════════════════════════════════════════════════════════╝
    """)
