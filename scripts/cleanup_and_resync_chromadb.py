"""
Script para limpiar ChromaDB corrupto y re-sincronizar desde cero

Este script:
1. Elimina colecciones con nombres incorrectos (businesss_1, knowledges_1)
2. Re-inicializa ChromaDB con nombres correctos
3. Re-sincroniza todos los datos desde PostgreSQL

Ejecutar desde el contenedor Docker:
docker cp scripts/cleanup_and_resync_chromadb.py app-container:/app/
docker-compose exec app python cleanup_and_resync_chromadb.py
"""

import sys
import os
import shutil

# Agregar path del proyecto
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.database import get_database
from app.models.business import Business
from app.services.rag_service import initialize_vector_db_for_business
import logging

logging.basicConfig(level=logging.INFO)
_logger = logging.getLogger(__name__)


def cleanup_chromadb(business_id: int = 1):
    """
    Limpia directorio ChromaDB completo y re-sincroniza.
    
    Args:
        business_id: ID del negocio a limpiar (default: 1)
    """
    chroma_dir = f"./chroma_db/business_{business_id}"
    
    _logger.info(f"🧹 Iniciando limpieza de ChromaDB para business {business_id}")
    
    # Verificar si existe
    if not os.path.exists(chroma_dir):
        _logger.warning(f"⚠️  Directorio {chroma_dir} no existe. No hay nada que limpiar.")
        return
    
    try:
        # ELIMINAR directorio completo
        _logger.info(f"🗑️  Eliminando directorio: {chroma_dir}")
        shutil.rmtree(chroma_dir)
        _logger.info(f"✅ Directorio eliminado exitosamente")
        
        # Esperar un momento
        import time
        time.sleep(1)
        
        # RE-SINCRONIZAR desde PostgreSQL
        _logger.info(f"🔄 Re-inicializando ChromaDB desde PostgreSQL...")
        db = next(get_database())
        
        try:
            business = db.query(Business).filter(Business.id == business_id).first()
            if not business:
                _logger.error(f"❌ Business {business_id} no encontrado en PostgreSQL")
                return
            
            _logger.info(f"✅ Business encontrado: {business.name}")
            
            # Inicializar vector DB (esto sincronizará todo)
            initialize_vector_db_for_business(business_id)
            
            _logger.info(f"✅ ChromaDB re-inicializado exitosamente")
            
        finally:
            db.close()
        
        # Verificar estructura final
        _logger.info(f"\n📂 ESTRUCTURA FINAL:")
        if os.path.exists(chroma_dir):
            for item in os.listdir(chroma_dir):
                item_path = os.path.join(chroma_dir, item)
                if os.path.isdir(item_path):
                    _logger.info(f"   📁 {item}/")
        
        _logger.info(f"\n{'='*60}")
        _logger.info(f"✅ LIMPIEZA Y RE-SINCRONIZACIÓN COMPLETADA")
        _logger.info(f"{'='*60}")
        
    except Exception as e:
        _logger.error(f"❌ Error durante limpieza: {e}", exc_info=True)


if __name__ == "__main__":
    # Confirmar antes de ejecutar
    print("\n⚠️  ADVERTENCIA: Este script eliminará TODOS los datos de ChromaDB")
    print("   y los re-sincronizará desde PostgreSQL.")
    print("\n¿Estás seguro? (escribe 'SI' para confirmar): ", end="")
    
    confirmation = input().strip()
    
    if confirmation == "SI":
        cleanup_chromadb(business_id=1)
    else:
        print("❌ Operación cancelada")
