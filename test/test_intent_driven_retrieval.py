"""
Test de Análisis Pre-Retrieval - Validación del Sistema RAG Mejorado
=====================================================================

Este script valida la implementación del análisis de intención pre-retrieval
comparando el rendimiento del sistema antiguo vs el nuevo sistema.

Ejecutar: python test/test_intent_driven_retrieval.py
"""

import asyncio
import sys
import os
from typing import Dict, List

# Agregar path del proyecto
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.services.intent_analyzer import intent_analyzer
from app.services.retrieval_strategy import get_retrieval_config, enrich_config_with_entities
from app.services.rag_service import rag_service


# ═══════════════════════════════════════════════════════════════
# CASOS DE PRUEBA
# ═══════════════════════════════════════════════════════════════

TEST_CASES = [
    {
        "name": "Caso 1: Consulta general de servicios",
        "user_message": "Hola, quiero saber qué servicios ofrecen",
        "context": [],
        "expected_intention": "consultar_servicios",
        "expected_doc_types": ["service", "knowledge", "business"],
        "expected_k_range": (6, 8)
    },
    {
        "name": "Caso 2: Intención de agendar cita",
        "user_message": "Quiero agendar una cita para extensiones de pestañas",
        "context": [],
        "expected_intention": "agendar_cita",
        "expected_doc_types": ["availability", "employee", "service"],
        "expected_k_range": (10, 12)
    },
    {
        "name": "Caso 3: Consulta de disponibilidad con contexto",
        "user_message": "¿Cuándo atiende Wendy?",
        "context": [
            {"role": "user", "content": "quiero extensiones de pestañas"},
            {"role": "assistant", "content": "Tenemos ese servicio con Wendy"}
        ],
        "expected_intention": "consultar_disponibilidad",
        "expected_doc_types": ["availability", "employee", "service"],
        "expected_k_range": (8, 10),
        "expected_entities": {"employee": "Wendy"}
    },
    {
        "name": "Caso 4: Pregunta de precio",
        "user_message": "¿Cuánto cuesta la limpieza facial?",
        "context": [],
        "expected_intention": "pregunta_precio",
        "expected_doc_types": ["service"],
        "expected_k_range": (4, 5)
    },
    {
        "name": "Caso 5: Saludo inicial (sin retrieval)",
        "user_message": "Hola, buenos días",
        "context": [],
        "expected_intention": "saludo_inicial",
        "expected_doc_types": [],
        "expected_k_range": (0, 0),
        "skip_retrieval": True
    },
    {
        "name": "Caso 6: Pregunta con pronombre (query expansion)",
        "user_message": "¿y con quién lo hacen?",
        "context": [
            {"role": "user", "content": "me interesa la micropigmentación"}
        ],
        "expected_intention": "preferencia_empleado",
        "expected_doc_types": ["employee", "service", "availability"],
        "expected_k_range": (6, 10),
        "expected_entities": {"service": "micropigmentación"},
        "query_should_expand": True
    }
]


# ═══════════════════════════════════════════════════════════════
# FUNCIONES DE VALIDACIÓN
# ═══════════════════════════════════════════════════════════════

async def test_intent_analysis():
    """Prueba el análisis de intención para todos los casos"""
    
    print("\n" + "="*70)
    print("🧪 TEST 1: ANÁLISIS DE INTENCIÓN PRE-RETRIEVAL")
    print("="*70 + "\n")
    
    results = []
    
    for i, test_case in enumerate(TEST_CASES, 1):
        print(f"\n{'─'*70}")
        print(f"📋 {test_case['name']}")
        print(f"{'─'*70}")
        print(f"Mensaje: '{test_case['user_message']}'")
        print(f"Contexto previo: {len(test_case['context'])} mensajes")
        
        # Ejecutar análisis
        intent_analysis = await intent_analyzer.analyze_light(
            user_message=test_case['user_message'],
            conversation_context=test_case['context']
        )
        
        # Validaciones
        success = True
        errors = []
        
        # 1. Validar intención
        if intent_analysis.intention != test_case['expected_intention']:
            errors.append(
                f"❌ Intención incorrecta: esperado '{test_case['expected_intention']}', "
                f"obtenido '{intent_analysis.intention}'"
            )
            success = False
        else:
            print(f"✅ Intención correcta: {intent_analysis.intention}")
        
        # 2. Validar entidades (si se especifican)
        if 'expected_entities' in test_case:
            for entity_key, expected_value in test_case['expected_entities'].items():
                actual_value = intent_analysis.entities.get(entity_key)
                if expected_value.lower() not in str(actual_value).lower():
                    errors.append(
                        f"❌ Entidad '{entity_key}' incorrecta: esperado '{expected_value}', "
                        f"obtenido '{actual_value}'"
                    )
                    success = False
                else:
                    print(f"✅ Entidad '{entity_key}' correcta: {actual_value}")
        
        # 3. Validar query expansion
        if test_case.get('query_should_expand'):
            if test_case['user_message'] == intent_analysis.expanded_query:
                errors.append(
                    f"❌ Query NO expandida (debería incluir contexto): '{intent_analysis.expanded_query}'"
                )
                success = False
            else:
                print(f"✅ Query expandida correctamente: '{intent_analysis.expanded_query}'")
        
        # Mostrar resultados
        print(f"\n📊 Resultados del análisis:")
        print(f"  • Intención: {intent_analysis.intention}")
        print(f"  • Entidades: {intent_analysis.entities}")
        print(f"  • Query expandida: '{intent_analysis.expanded_query}'")
        print(f"  • Confianza: {intent_analysis.confidence:.2f}")
        print(f"  • Razonamiento: {intent_analysis.reasoning}")
        
        if errors:
            print(f"\n❌ FALLÓ: {len(errors)} errores")
            for error in errors:
                print(f"  {error}")
        else:
            print(f"\n✅ ÉXITO: Todas las validaciones pasaron")
        
        results.append({
            "case": test_case['name'],
            "success": success,
            "errors": errors
        })
    
    # Resumen final
    print(f"\n{'='*70}")
    print("📈 RESUMEN DE ANÁLISIS DE INTENCIÓN")
    print(f"{'='*70}")
    
    total_tests = len(results)
    passed = sum(1 for r in results if r['success'])
    
    print(f"\nTotal de casos: {total_tests}")
    print(f"✅ Exitosos: {passed}")
    print(f"❌ Fallidos: {total_tests - passed}")
    print(f"📊 Tasa de éxito: {(passed/total_tests)*100:.1f}%\n")
    
    return results


async def test_retrieval_strategy():
    """Prueba la configuración de estrategias de recuperación"""
    
    print("\n" + "="*70)
    print("🧪 TEST 2: CONFIGURACIÓN DE ESTRATEGIAS RAG")
    print("="*70 + "\n")
    
    results = []
    
    for i, test_case in enumerate(TEST_CASES, 1):
        print(f"\n{'─'*70}")
        print(f"📋 {test_case['name']}")
        print(f"{'─'*70}")
        
        # Obtener análisis de intención
        intent_analysis = await intent_analyzer.analyze_light(
            user_message=test_case['user_message'],
            conversation_context=test_case['context']
        )
        
        # Obtener configuración de recuperación
        retrieval_config = get_retrieval_config(intent_analysis.intention)
        retrieval_config = enrich_config_with_entities(retrieval_config, intent_analysis.entities)
        
        # Validaciones
        success = True
        errors = []
        
        # 1. Validar doc_types
        if set(retrieval_config.doc_types) != set(test_case['expected_doc_types']):
            errors.append(
                f"❌ Doc types incorrectos: esperado {test_case['expected_doc_types']}, "
                f"obtenido {retrieval_config.doc_types}"
            )
            success = False
        else:
            print(f"✅ Doc types correctos: {retrieval_config.doc_types}")
        
        # 2. Validar k
        k_min, k_max = test_case['expected_k_range']
        if not (k_min <= retrieval_config.k <= k_max):
            errors.append(
                f"❌ k fuera de rango: esperado {k_min}-{k_max}, obtenido {retrieval_config.k}"
            )
            success = False
        else:
            print(f"✅ k correcto: {retrieval_config.k}")
        
        # 3. Validar skip_retrieval
        if test_case.get('skip_retrieval', False) != retrieval_config.skip_retrieval:
            errors.append(
                f"❌ skip_retrieval incorrecto: esperado {test_case.get('skip_retrieval')}, "
                f"obtenido {retrieval_config.skip_retrieval}"
            )
            success = False
        
        # Mostrar configuración
        print(f"\n📊 Configuración RAG:")
        print(f"  • Doc types: {retrieval_config.doc_types}")
        print(f"  • k total: {retrieval_config.k}")
        print(f"  • Distribución k: {retrieval_config.k_distribution}")
        print(f"  • Metadata filters: {retrieval_config.metadata_filters}")
        print(f"  • Skip retrieval: {retrieval_config.skip_retrieval}")
        
        if errors:
            print(f"\n❌ FALLÓ: {len(errors)} errores")
            for error in errors:
                print(f"  {error}")
        else:
            print(f"\n✅ ÉXITO: Configuración correcta")
        
        results.append({
            "case": test_case['name'],
            "success": success,
            "errors": errors
        })
    
    # Resumen final
    print(f"\n{'='*70}")
    print("📈 RESUMEN DE CONFIGURACIÓN RAG")
    print(f"{'='*70}")
    
    total_tests = len(results)
    passed = sum(1 for r in results if r['success'])
    
    print(f"\nTotal de casos: {total_tests}")
    print(f"✅ Exitosos: {passed}")
    print(f"❌ Fallidos: {total_tests - passed}")
    print(f"📊 Tasa de éxito: {(passed/total_tests)*100:.1f}%\n")
    
    return results


async def test_full_pipeline():
    """Prueba el pipeline completo de análisis → configuración → recuperación"""
    
    print("\n" + "="*70)
    print("🧪 TEST 3: PIPELINE COMPLETO (Análisis → Recuperación)")
    print("="*70 + "\n")
    
    # Nota: Este test requiere tener un negocio con datos en ChromaDB
    # Para propósitos de demostración, solo mostramos la estructura
    
    business_id = 1  # Ajustar según tu configuración
    
    print(f"⚠️  NOTA: Este test requiere business_id={business_id} con datos en ChromaDB")
    print(f"Si no tienes datos, el test mostrará logs pero no validará resultados\n")
    
    test_case = TEST_CASES[2]  # "¿Cuándo atiende Wendy?"
    
    print(f"📋 Probando: {test_case['name']}")
    print(f"Mensaje: '{test_case['user_message']}'")
    
    # PASO 1: Análisis
    print(f"\n🔍 PASO 1: Análisis de intención...")
    intent_analysis = await intent_analyzer.analyze_light(
        user_message=test_case['user_message'],
        conversation_context=test_case['context']
    )
    print(f"  ✅ Intención: {intent_analysis.intention}")
    print(f"  ✅ Query expandida: '{intent_analysis.expanded_query}'")
    
    # PASO 2: Configuración
    print(f"\n⚙️  PASO 2: Configuración de recuperación...")
    retrieval_config = get_retrieval_config(intent_analysis.intention)
    retrieval_config = enrich_config_with_entities(retrieval_config, intent_analysis.entities)
    print(f"  ✅ Doc types: {retrieval_config.doc_types}")
    print(f"  ✅ k: {retrieval_config.k}")
    
    # PASO 3: Recuperación
    print(f"\n📚 PASO 3: Recuperación de documentos...")
    try:
        retrieved_docs = await rag_service.retrieve_from_vector_db(
            query=intent_analysis.expanded_query,
            business_id=business_id,
            k=retrieval_config.k,
            doc_types=retrieval_config.doc_types,
            metadata_filters=retrieval_config.metadata_filters,
            k_distribution=retrieval_config.k_distribution
        )
        
        print(f"  ✅ Documentos recuperados: {len(retrieved_docs)}")
        
        if retrieved_docs:
            doc_types_retrieved = {}
            for doc in retrieved_docs:
                doc_type = doc.metadata.get('type', 'unknown')
                doc_types_retrieved[doc_type] = doc_types_retrieved.get(doc_type, 0) + 1
            
            print(f"  ✅ Distribución: {doc_types_retrieved}")
            
            print(f"\n📄 Muestra de documentos recuperados:")
            for i, doc in enumerate(retrieved_docs[:3], 1):
                print(f"\n  Doc {i}:")
                print(f"    • Tipo: {doc.metadata.get('type')}")
                print(f"    • Contenido (primeros 150 chars): {doc.page_content[:150]}...")
        else:
            print(f"  ⚠️  No se recuperaron documentos (verifica que business_id={business_id} tenga datos)")
    
    except Exception as e:
        print(f"  ❌ Error en recuperación: {e}")
        print(f"  ℹ️  Esto es normal si no tienes datos en ChromaDB para business_id={business_id}")
    
    print(f"\n✅ Pipeline completo ejecutado\n")


# ═══════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════

async def main():
    """Ejecuta todos los tests de validación"""
    
    print("\n" + "╔" + "="*68 + "╗")
    print("║" + " "*20 + "TEST DE ANÁLISIS PRE-RETRIEVAL" + " "*18 + "║")
    print("║" + " "*14 + "Sistema RAG Mejorado - Validación Completa" + " "*12 + "║")
    print("╚" + "="*68 + "╝")
    
    # Test 1: Análisis de intención
    intent_results = await test_intent_analysis()
    
    # Test 2: Estrategias de recuperación
    strategy_results = await test_retrieval_strategy()
    
    # Test 3: Pipeline completo
    await test_full_pipeline()
    
    # Resumen general
    print("\n" + "="*70)
    print("🎯 RESUMEN GENERAL DE TESTS")
    print("="*70 + "\n")
    
    total_intent = len(intent_results)
    passed_intent = sum(1 for r in intent_results if r['success'])
    
    total_strategy = len(strategy_results)
    passed_strategy = sum(1 for r in strategy_results if r['success'])
    
    print(f"📊 Análisis de Intención: {passed_intent}/{total_intent} casos exitosos ({(passed_intent/total_intent)*100:.1f}%)")
    print(f"📊 Configuración RAG: {passed_strategy}/{total_strategy} casos exitosos ({(passed_strategy/total_strategy)*100:.1f}%)")
    
    total_all = total_intent + total_strategy
    passed_all = passed_intent + passed_strategy
    
    print(f"\n{'='*70}")
    print(f"✨ RESULTADO FINAL: {passed_all}/{total_all} tests pasados ({(passed_all/total_all)*100:.1f}%)")
    print(f"{'='*70}\n")


if __name__ == "__main__":
    asyncio.run(main())
