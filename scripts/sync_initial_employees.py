#!/usr/bin/env python3
"""
Script de sincronización inicial de empleados a ChromaDB.

Uso:
    python scripts/sync_initial_employees.py [business_id]
    
Si no se especifica business_id, sincroniza empleados de todos los negocios activos.

Ejemplos:
    # Sincronizar empleados de un negocio específico
    python scripts/sync_initial_employees.py 1
    
    # Sincronizar empleados de todos los negocios
    python scripts/sync_initial_employees.py
"""

import sys
import os
import logging
from pathlib import Path

# Añadir el directorio raíz al path para importaciones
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


def sync_business_employees(business_id: int):
    """Sincroniza empleados de un negocio específico"""
    db = next(get_database())
    try:
        # Verificar que el negocio existe
        business = db.query(Business).filter(Business.id == business_id).first()
        if not business:
            logger.error(f"❌ Negocio con ID {business_id} no encontrado")
            return False
        
        logger.info(f"📋 Negocio: {business.name} (ID: {business_id})")
        
        # Contar empleados activos
        employee_count = db.query(Employee).filter(
            Employee.business_id == business_id,
            Employee.status == EmployeeStatus.ACTIVE
        ).count()
        
        if employee_count == 0:
            logger.warning(f"⚠️  No hay empleados activos para sincronizar en el negocio {business_id}")
            return True
        
        logger.info(f"👥 Encontrados {employee_count} empleados activos para sincronizar")
        
        # Sincronizar empleados
        logger.info("🔄 Iniciando sincronización...")
        sync_employees_to_rag(business_id, db)
        
        logger.info(f"✅ Sincronización completada para negocio {business_id}")
        return True
        
    except Exception as e:
        logger.error(f"❌ Error sincronizando empleados del negocio {business_id}: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()


def sync_all_businesses():
    """Sincroniza empleados de todos los negocios activos"""
    db = next(get_database())
    try:
        # Obtener todos los negocios activos
        businesses = db.query(Business).filter(
            Business.chatbot_enabled == True
        ).all()
        
        if not businesses:
            logger.warning("⚠️  No se encontraron negocios activos")
            return
        
        logger.info(f"🏢 Encontrados {len(businesses)} negocios activos")
        logger.info("=" * 70)
        
        success_count = 0
        fail_count = 0
        
        for business in businesses:
            logger.info(f"\n📍 Procesando negocio: {business.name} (ID: {business.id})")
            logger.info("-" * 70)
            
            if sync_business_employees(business.id):
                success_count += 1
            else:
                fail_count += 1
            
            logger.info("-" * 70)
        
        logger.info("\n" + "=" * 70)
        logger.info(f"📊 RESUMEN DE SINCRONIZACIÓN:")
        logger.info(f"   ✅ Exitosos: {success_count}")
        logger.info(f"   ❌ Fallidos: {fail_count}")
        logger.info(f"   📈 Total: {len(businesses)}")
        logger.info("=" * 70)
        
    except Exception as e:
        logger.error(f"❌ Error en sincronización masiva: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()


def main():
    """Función principal del script"""
    logger.info("=" * 70)
    logger.info("🚀 SINCRONIZACIÓN INICIAL DE EMPLEADOS A CHROMADB")
    logger.info("=" * 70)
    
    # Verificar argumentos
    if len(sys.argv) > 1:
        try:
            business_id = int(sys.argv[1])
            logger.info(f"\n📍 Modo: Sincronización de negocio específico (ID: {business_id})\n")
            sync_business_employees(business_id)
        except ValueError:
            logger.error(f"❌ El argumento debe ser un número entero (business_id)")
            logger.info("\nUso: python scripts/sync_initial_employees.py [business_id]")
            sys.exit(1)
    else:
        logger.info("\n📍 Modo: Sincronización de todos los negocios activos\n")
        sync_all_businesses()
    
    logger.info("\n✨ Proceso completado")


if __name__ == "__main__":
    main()
