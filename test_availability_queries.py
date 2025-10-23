#!/usr/bin/env python3
"""
Test de consultas de disponibilidad en el sistema RAG
Verifica que el chatbot responda adecuadamente a preguntas sobre horarios y citas
"""

import asyncio
import sys
import os

# Configurar path para importar módulos de la app
sys.path.append(os.path.join(os.path.dirname(__file__), 'app'))

from app.services.rag_service import RAGService
from app.database import get_database

async def test_availability_queries():
    """Test de consultas sobre disponibilidad y horarios"""
    
    print("\n🗣️  TESTING CONSULTAS DE DISPONIBILIDAD")
    print("=" * 60)
    
    # Inicializar servicio RAG
    rag_service = RAGService()
    
    # Chat ID de prueba 
    chat_id = 999001
    business_id = 1
    
    # Consultas de prueba para disponibilidad
    queries = [
        "¿Qué horarios tienen para extensiones de pestañas?",
        "Necesito agendar una cita para extensiones",
        "¿Cuándo están disponibles para servicios de belleza?",
        "Quiero saber los horarios de atención",
        "¿Trabajan los fines de semana?",
        "¿A qué hora abren y cierran?"
    ]
    
    for i, query in enumerate(queries, 1):
        print(f"\n🔍 Consulta {i}: '{query}'")
        print("-" * 50)
        
        try:
            # Realizar consulta RAG
            response = await rag_service.query_rag_pipeline(
                query=query,
                chat_id=chat_id,
                business_id=business_id,
                user_name="Usuario Test"
            )
            
            print(f"✅ Respuesta generada ({len(response)} caracteres):")
            
            # Mostrar los primeros 300 caracteres para verificar contenido
            preview = response[:300] + "..." if len(response) > 300 else response
            print(f"   {preview}")
            
            # Verificar si contiene información de horarios
            availability_indicators = [
                "horario", "hora", "disponible", "cita", "agendar", 
                "lunes", "martes", "miércoles", "jueves", "viernes",
                "09:00", "18:00", "contacta"
            ]
            
            found_indicators = [ind for ind in availability_indicators if ind.lower() in response.lower()]
            
            if found_indicators:
                print(f"   📅 Indicadores de disponibilidad encontrados: {', '.join(found_indicators[:5])}")
            else:
                print("   ⚠️  No se encontraron indicadores claros de disponibilidad")
                
        except Exception as e:
            print(f"   ❌ Error en consulta RAG: {e}")
        
        # Pequeña pausa entre consultas
        await asyncio.sleep(0.5)
    
    print("\n" + "=" * 60)
    print("✅ TEST DE CONSULTAS DE DISPONIBILIDAD COMPLETADO")

if __name__ == "__main__":
    asyncio.run(test_availability_queries())