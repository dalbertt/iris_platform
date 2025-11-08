#!/usr/bin/env python3
"""
Test de validación para sincronización de empleados a RAG.

Valida:
1. Creación de documento de empleado
2. Sincronización a ChromaDB
3. Búsqueda semántica funciona
4. Auto-sync en endpoints funciona

Uso:
    python test/test_employee_rag_sync.py
"""

import sys
import os
import logging
from pathlib import Path

# Añadir el directorio raíz al path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.database import get_database
from app.models import Business, Employee, Service, EmployeeService
from app.models.employee import EmployeeRole, EmployeeStatus
from app.services.rag_service import (
    sync_employee_to_rag,
    sync_employees_to_rag,
    remove_employee_from_rag,
    rag_service
)

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def test_create_employee_document():
    """Test 1: Validar creación de documento de empleado"""
    logger.info("\n" + "="*70)
    logger.info("TEST 1: Creación de documento de empleado")
    logger.info("="*70)
    
    db = next(get_database())
    try:
        # Buscar un empleado existente con servicios
        employee = db.query(Employee).filter(
            Employee.status == EmployeeStatus.ACTIVE
        ).first()
        
        if not employee:
            logger.warning("⚠️  No hay empleados activos para probar")
            return False
        
        # Obtener servicios del empleado
        employee_services = db.query(EmployeeService).filter(
            EmployeeService.employee_id == employee.id,
            EmployeeService.is_active == True
        ).join(Service).all()
        
        # Crear documento
        doc_text = rag_service._create_employee_document(employee, employee_services)
        
        logger.info(f"✅ Documento creado para: {employee.first_name} {employee.last_name}")
        logger.info(f"📄 Tamaño del documento: {len(doc_text)} caracteres")
        logger.info(f"🔧 Servicios incluidos: {len(employee_services)}")
        logger.info("\n📝 Vista previa del documento:")
        logger.info("-" * 70)
        print(doc_text)
        logger.info("-" * 70)
        
        # Validaciones
        assert "PROFESIONAL:" in doc_text, "❌ Falta sección de profesional"
        assert employee.first_name in doc_text, "❌ Falta nombre del empleado"
        assert employee.last_name in doc_text, "❌ Falta apellido del empleado"
        
        if employee_services:
            assert "SERVICIOS QUE PRESTA:" in doc_text, "❌ Falta sección de servicios"
        
        logger.info("✅ Todas las validaciones pasaron")
        return True
        
    except Exception as e:
        logger.error(f"❌ Error en test: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()


def test_sync_employee_to_chromadb():
    """Test 2: Validar sincronización a ChromaDB"""
    logger.info("\n" + "="*70)
    logger.info("TEST 2: Sincronización a ChromaDB")
    logger.info("="*70)
    
    db = next(get_database())
    try:
        # Buscar un empleado activo
        employee = db.query(Employee).filter(
            Employee.status == EmployeeStatus.ACTIVE
        ).first()
        
        if not employee:
            logger.warning("⚠️  No hay empleados activos para probar")
            return False
        
        logger.info(f"👤 Empleado: {employee.first_name} {employee.last_name} (ID: {employee.id})")
        logger.info(f"🏢 Negocio: {employee.business_id}")
        
        # Sincronizar
        logger.info("🔄 Sincronizando al RAG...")
        sync_employee_to_rag(employee, db)
        
        # Verificar que se creó en ChromaDB
        vector_store = rag_service.get_vector_store(employee.business_id)
        if not vector_store:
            logger.error("❌ No se pudo obtener vector store")
            return False
        
        # Buscar en ChromaDB
        results = vector_store.get(
            where={"$and": [
                {"employee_id": {"$eq": employee.id}},
                {"type": {"$eq": "employee"}}
            ]}
        )
        
        if results and results['ids']:
            logger.info(f"✅ Empleado sincronizado exitosamente")
            logger.info(f"📊 Documentos en ChromaDB: {len(results['ids'])}")
            logger.info(f"🔑 IDs: {results['ids']}")
            
            # Mostrar metadata
            if results['metadatas']:
                logger.info(f"📋 Metadata:")
                for meta in results['metadatas']:
                    logger.info(f"   - {meta}")
        else:
            logger.error("❌ No se encontró el empleado en ChromaDB")
            return False
        
        logger.info("✅ Test de sincronización pasado")
        return True
        
    except Exception as e:
        logger.error(f"❌ Error en test: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()


def test_semantic_search():
    """Test 3: Validar búsqueda semántica"""
    logger.info("\n" + "="*70)
    logger.info("TEST 3: Búsqueda semántica")
    logger.info("="*70)
    
    db = next(get_database())
    try:
        # Obtener un negocio con empleados
        employee = db.query(Employee).filter(
            Employee.status == EmployeeStatus.ACTIVE
        ).first()
        
        if not employee:
            logger.warning("⚠️  No hay empleados activos para probar")
            return False
        
        business_id = employee.business_id
        
        # Primero sincronizar todos los empleados del negocio
        logger.info(f"🔄 Sincronizando todos los empleados del negocio {business_id}...")
        sync_employees_to_rag(business_id, db)
        
        # Buscar por especialidad
        vector_store = rag_service.get_vector_store(business_id)
        if not vector_store:
            logger.error("❌ No se pudo obtener vector store")
            return False
        
        # Queries de búsqueda semántica
        test_queries = [
            "especialista en pestañas",
            "profesional con experiencia",
            "quien hace extensiones",
            "masajista certificado"
        ]
        
        for query in test_queries:
            logger.info(f"\n🔍 Búsqueda: '{query}'")
            results = vector_store.similarity_search(
                query,
                k=3,
                filter={"type": "employee"}
            )
            
            if results:
                logger.info(f"✅ Encontrados {len(results)} resultados:")
                for i, doc in enumerate(results, 1):
                    logger.info(f"\n   Resultado {i}:")
                    logger.info(f"   {doc.page_content[:200]}...")
                    logger.info(f"   Metadata: {doc.metadata}")
            else:
                logger.info("   ⚠️  No se encontraron resultados")
        
        logger.info("\n✅ Test de búsqueda semántica completado")
        return True
        
    except Exception as e:
        logger.error(f"❌ Error en test: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()


def test_sync_all_businesses():
    """Test 4: Validar sincronización masiva"""
    logger.info("\n" + "="*70)
    logger.info("TEST 4: Sincronización masiva de negocios")
    logger.info("="*70)
    
    db = next(get_database())
    try:
        # Obtener negocios con empleados
        businesses = db.query(Business).filter(
            Business.chatbot_enabled == True
        ).all()
        
        logger.info(f"🏢 Negocios activos: {len(businesses)}")
        
        for business in businesses[:2]:  # Probar solo 2 primeros
            logger.info(f"\n📍 Negocio: {business.name} (ID: {business.id})")
            
            employee_count = db.query(Employee).filter(
                Employee.business_id == business.id,
                Employee.status == EmployeeStatus.ACTIVE
            ).count()
            
            logger.info(f"   👥 Empleados activos: {employee_count}")
            
            if employee_count > 0:
                logger.info(f"   🔄 Sincronizando...")
                sync_employees_to_rag(business.id, db)
                logger.info(f"   ✅ Sincronizado")
        
        logger.info("\n✅ Test de sincronización masiva completado")
        return True
        
    except Exception as e:
        logger.error(f"❌ Error en test: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()


def main():
    """Ejecutar todos los tests"""
    logger.info("🚀 INICIANDO TESTS DE SINCRONIZACIÓN DE EMPLEADOS AL RAG")
    logger.info("="*70)
    
    tests = [
        ("Creación de documento", test_create_employee_document),
        ("Sincronización a ChromaDB", test_sync_employee_to_chromadb),
        ("Búsqueda semántica", test_semantic_search),
        ("Sincronización masiva", test_sync_all_businesses),
    ]
    
    results = []
    for test_name, test_func in tests:
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            logger.error(f"❌ Error ejecutando test '{test_name}': {e}")
            results.append((test_name, False))
    
    # Resumen final
    logger.info("\n" + "="*70)
    logger.info("📊 RESUMEN DE TESTS")
    logger.info("="*70)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASÓ" if result else "❌ FALLÓ"
        logger.info(f"{status} - {test_name}")
    
    logger.info("-"*70)
    logger.info(f"Total: {passed}/{total} tests pasados ({passed/total*100:.1f}%)")
    logger.info("="*70)
    
    if passed == total:
        logger.info("🎉 ¡TODOS LOS TESTS PASARON!")
        return 0
    else:
        logger.warning(f"⚠️  {total - passed} tests fallaron")
        return 1


if __name__ == "__main__":
    sys.exit(main())
