"""
Test Suite para FASE 2 - Sincronización de Disponibilidad al RAG

Este script valida:
1. Generación de resumen de disponibilidad
2. Creación de documento para embeddings
3. Sincronización a ChromaDB
4. Búsqueda semántica de disponibilidad

Ejecutar:
    python test/test_availability_rag_sync.py
    
    O dentro del contenedor Docker:
    docker-compose exec app python /app/test/test_availability_rag_sync.py
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
from datetime import datetime

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(levelname)s:%(name)s:%(message)s'
)
_logger = logging.getLogger(__name__)

def test_generate_availability_summary():
    """Test 1: Validar que se genera correctamente el resumen de disponibilidad"""
    _logger.info("\n" + "="*60)
    _logger.info("TEST 1: Generación de Resumen de Disponibilidad")
    _logger.info("="*60)
    
    try:
        from app.database import get_database
        from app.services.appointment_service import AppointmentManagementService
        
        db = next(get_database())
        
        # Usar business_id = 1 (ajustar si es diferente)
        business_id = 1
        
        _logger.info(f"Generando resumen de disponibilidad para negocio {business_id}...")
        
        summary = AppointmentManagementService._generate_availability_summary(
            business_id=business_id,
            db=db
        )
        
        _logger.info(f"✅ Resumen generado exitosamente")
        _logger.info(f"📊 Negocio: {summary['business_name']}")
        _logger.info(f"📅 Generado: {summary['generated_at'][:10]}")
        _logger.info(f"🔧 Servicios con disponibilidad: {len(summary['services'])}")
        
        if summary['services']:
            for service in summary['services']:
                _logger.info(f"\n  📍 {service['service_name']} ({service['category']})")
                _logger.info(f"     Empleados: {service['total_employees']}")
                _logger.info(f"     Slots semanales: {service['total_weekly_slots']}")
                _logger.info(f"     Mejores días: {', '.join(service['best_days'])}")
                
                for emp in service['employees_available']:
                    _logger.info(f"     • {emp['employee_name']} ({emp['expertise_level']})")
                    total_slots_emp = sum(len(times) for times in emp['weekly_availability'].values())
                    _logger.info(f"       {total_slots_emp} horarios/semana")
        
        db.close()
        
        # Validaciones
        assert summary['business_id'] == business_id, "Business ID incorrecto"
        assert 'generated_at' in summary, "Falta timestamp de generación"
        assert 'services' in summary, "Falta lista de servicios"
        
        _logger.info("\n✅ TEST 1 PASADO - Resumen generado correctamente")
        return True
        
    except Exception as e:
        _logger.error(f"❌ TEST 1 FALLIDO: {e}", exc_info=True)
        return False


def test_create_availability_document():
    """Test 2: Validar que se crea correctamente el documento para embeddings"""
    _logger.info("\n" + "="*60)
    _logger.info("TEST 2: Creación de Documento de Disponibilidad")
    _logger.info("="*60)
    
    try:
        from app.database import get_database
        from app.services.appointment_service import AppointmentManagementService
        from app.services.rag_service import rag_service
        
        db = next(get_database())
        business_id = 1
        
        # Generar resumen
        summary = AppointmentManagementService._generate_availability_summary(
            business_id=business_id,
            db=db
        )
        
        # Crear documento
        _logger.info("Creando documento de disponibilidad...")
        document = rag_service._create_availability_document(summary)
        
        _logger.info(f"✅ Documento creado: {len(document)} caracteres")
        _logger.info("\n--- PREVIEW DEL DOCUMENTO ---")
        _logger.info(document[:800] + "..." if len(document) > 800 else document)
        _logger.info("--- FIN PREVIEW ---\n")
        
        db.close()
        
        # Validaciones
        assert len(document) > 100, "Documento muy corto"
        assert summary['business_name'] in document, "No incluye nombre del negocio"
        assert "DISPONIBILIDAD" in document.upper(), "No incluye información de disponibilidad"
        
        _logger.info("✅ TEST 2 PASADO - Documento creado correctamente")
        return True
        
    except Exception as e:
        _logger.error(f"❌ TEST 2 FALLIDO: {e}", exc_info=True)
        return False


def test_sync_to_chromadb():
    """Test 3: Validar sincronización a ChromaDB"""
    _logger.info("\n" + "="*60)
    _logger.info("TEST 3: Sincronización a ChromaDB")
    _logger.info("="*60)
    
    try:
        from app.database import get_database
        from app.services.rag_service import sync_availability_to_rag, rag_service
        
        db = next(get_database())
        business_id = 1
        
        _logger.info(f"Sincronizando disponibilidad del negocio {business_id}...")
        
        # Sincronizar
        sync_availability_to_rag(business_id=business_id, db_session=db)
        
        _logger.info("✅ Sincronización completada")
        
        # Verificar que se creó el documento en ChromaDB
        vector_store = rag_service.get_vector_store(business_id)
        
        if vector_store:
            # Buscar documentos de tipo "availability"
            results = vector_store.get(
                where={"$and": [
                    {"business_id": {"$eq": business_id}},
                    {"type": {"$eq": "availability"}}
                ]}
            )
            
            doc_count = len(results['ids']) if results and results.get('ids') else 0
            
            _logger.info(f"📊 Documentos de disponibilidad en ChromaDB: {doc_count}")
            
            if doc_count > 0:
                # Mostrar metadata del primer documento
                _logger.info(f"📋 Metadata del documento:")
                metadata = results['metadatas'][0]
                for key, value in metadata.items():
                    _logger.info(f"   {key}: {value}")
        
        db.close()
        
        # Validaciones
        assert doc_count > 0, "No se creó documento en ChromaDB"
        
        _logger.info("✅ TEST 3 PASADO - Sincronización exitosa")
        return True
        
    except Exception as e:
        _logger.error(f"❌ TEST 3 FALLIDO: {e}", exc_info=True)
        return False


def test_semantic_search():
    """Test 4: Validar búsqueda semántica de disponibilidad"""
    _logger.info("\n" + "="*60)
    _logger.info("TEST 4: Búsqueda Semántica de Disponibilidad")
    _logger.info("="*60)
    
    try:
        from app.services.rag_service import rag_service
        
        business_id = 1
        
        # Queries de prueba
        test_queries = [
            "¿Cuándo puedo agendar una cita?",
            "¿Qué días están disponibles?",
            "¿Tienen horarios en la tarde?",
            "¿Cuál es el mejor día para reservar?"
        ]
        
        vector_store = rag_service.get_vector_store(business_id)
        
        if not vector_store:
            _logger.error("No se pudo obtener vector store")
            return False
        
        for query in test_queries:
            _logger.info(f"\n🔍 Query: '{query}'")
            
            results = vector_store.similarity_search(
                query,
                k=3,
                filter={"type": "availability"}
            )
            
            if results:
                _logger.info(f"   ✅ Encontrados {len(results)} resultados")
                
                # Mostrar preview del primer resultado
                if results[0].page_content:
                    preview = results[0].page_content[:200].replace("\n", " ")
                    _logger.info(f"   📄 Preview: {preview}...")
            else:
                _logger.warning(f"   ⚠️ Sin resultados")
        
        # Validaciones
        assert len(results) > 0, "Búsqueda semántica no retorna resultados"
        
        _logger.info("\n✅ TEST 4 PASADO - Búsqueda semántica funciona")
        return True
        
    except Exception as e:
        _logger.error(f"❌ TEST 4 FALLIDO: {e}", exc_info=True)
        return False


def run_all_tests():
    """Ejecuta todos los tests y reporta resultados"""
    _logger.info("\n" + "🚀"*30)
    _logger.info("INICIANDO TEST SUITE - FASE 2: Disponibilidad RAG")
    _logger.info("🚀"*30 + "\n")
    
    results = {
        "Test 1 - Generación de Resumen": test_generate_availability_summary(),
        "Test 2 - Creación de Documento": test_create_availability_document(),
        "Test 3 - Sincronización ChromaDB": test_sync_to_chromadb(),
        "Test 4 - Búsqueda Semántica": test_semantic_search()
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
        _logger.info("✅ FASE 2 - Disponibilidad RAG: COMPLETADA")
    else:
        _logger.error(f"⚠️ {total - passed} test(s) fallaron")
        _logger.error("Por favor revisa los logs arriba para detalles")


if __name__ == "__main__":
    run_all_tests()
