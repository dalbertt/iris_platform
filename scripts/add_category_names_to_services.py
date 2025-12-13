"""
Script para agregar category_name a servicios existentes del business_id=1

Este script:
1. Consulta todos los servicios del negocio
2. Asigna categorías basadas en el nombre del servicio
3. Actualiza la base de datos
4. Re-sincroniza el negocio al RAG para actualizar el resumen de categorías

Ejecutar desde el contenedor Docker:
docker-compose exec app python scripts/add_category_names_to_services.py
"""

import sys
import os

# Agregar path del proyecto
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.database import get_database
from app.models.service import Service, ServiceStatus
from app.models.business import Business
from app.services.rag_service import sync_business_to_rag, sync_service_to_rag
import logging

logging.basicConfig(level=logging.INFO)
_logger = logging.getLogger(__name__)


# Mapeo de nombres de servicios a categorías
# Ajustar según los servicios reales del negocio
SERVICE_CATEGORY_MAPPING = {
    # Extensiones de pestañas
    "extensiones": "Extensiones De Pestañas",
    "pestañas": "Extensiones De Pestañas",
    "lashes": "Extensiones De Pestañas",
    "lifting": "Extensiones De Pestañas",
    
    # Depilaciones
    "depilación": "Depilaciones",
    "depilacion": "Depilaciones",
    "láser": "Depilaciones",
    "laser": "Depilaciones",
    "cera": "Depilaciones",
    
    # Tratamientos faciales
    "facial": "Tratamientos Faciales",
    "limpieza": "Tratamientos Faciales",
    "peeling": "Tratamientos Faciales",
    "hidratación": "Tratamientos Faciales",
    
    # Piercings
    "piercing": "Piercings",
    "perforación": "Piercings",
    
    # Micropigmentación
    "micropigmentación": "Micropigmentación",
    "micropigmentacion": "Micropigmentación",
    "cejas": "Micropigmentación",
    "labios": "Micropigmentación",
    
    # Manicura/Pedicura
    "manicura": "Manicura Y Pedicura",
    "pedicura": "Manicura Y Pedicura",
    "uñas": "Manicura Y Pedicura",
    
    # Masajes
    "masaje": "Masajes",
    "relajación": "Masajes",
    "terapia": "Masajes",
    
    # Default
    "default": "Servicios Generales"
}


def infer_category_from_name(service_name: str) -> str:
    """
    Infiere la categoría basándose en el nombre del servicio.
    
    Args:
        service_name: Nombre del servicio
        
    Returns:
        str: Categoría inferida
    """
    service_name_lower = service_name.lower()
    
    # Buscar coincidencias en el mapeo
    for keyword, category in SERVICE_CATEGORY_MAPPING.items():
        if keyword in service_name_lower:
            return category
    
    # Si no hay coincidencia, retornar categoría por defecto
    return SERVICE_CATEGORY_MAPPING["default"]


def add_categories_to_services(business_id: int = 1):
    """
    Agrega categorías a todos los servicios de un negocio.
    
    Args:
        business_id: ID del negocio (default: 1)
    """
    db = next(get_database())
    
    try:
        _logger.info(f"🚀 Iniciando script para agregar categorías a servicios del business {business_id}")
        
        # Verificar que el negocio existe
        business = db.query(Business).filter(Business.id == business_id).first()
        if not business:
            _logger.error(f"❌ Business {business_id} no encontrado")
            return
        
        _logger.info(f"✅ Business encontrado: {business.name}")
        
        # Obtener todos los servicios del negocio
        services = db.query(Service).filter(
            Service.business_id == business_id
        ).all()
        
        _logger.info(f"📋 Encontrados {len(services)} servicios en total")
        
        # Contador de servicios actualizados
        updated_count = 0
        skipped_count = 0
        
        for service in services:
            # Si ya tiene categoría, saltar
            if service.category_name:
                _logger.info(f"   ⏭️  '{service.name}' ya tiene categoría: {service.category_name}")
                skipped_count += 1
                continue
            
            # Inferir categoría del nombre
            inferred_category = infer_category_from_name(service.name)
            
            # Actualizar servicio
            service.category_name = inferred_category
            updated_count += 1
            
            _logger.info(f"   ✅ '{service.name}' → {inferred_category}")
            
            # Sincronizar servicio al RAG
            try:
                sync_service_to_rag(service)
            except Exception as e:
                _logger.warning(f"   ⚠️  Error sincronizando servicio {service.id} al RAG: {e}")
        
        # Commit de cambios
        db.commit()
        _logger.info(f"💾 Cambios guardados en la base de datos")
        
        # Re-sincronizar negocio al RAG para actualizar resumen de categorías
        _logger.info(f"🔄 Re-sincronizando negocio al RAG con categorías actualizadas...")
        try:
            sync_business_to_rag(business, db_session=db)
            _logger.info(f"✅ Negocio re-sincronizado exitosamente")
        except Exception as e:
            _logger.error(f"❌ Error re-sincronizando negocio al RAG: {e}")
        
        # Resumen
        _logger.info(f"\n" + "="*60)
        _logger.info(f"📊 RESUMEN:")
        _logger.info(f"   • Total de servicios: {len(services)}")
        _logger.info(f"   • Servicios actualizados: {updated_count}")
        _logger.info(f"   • Servicios saltados (ya tenían categoría): {skipped_count}")
        _logger.info(f"="*60)
        
        # Mostrar resumen de categorías
        _logger.info(f"\n📂 CATEGORÍAS ASIGNADAS:")
        category_counts = {}
        for service in services:
            if service.category_name:
                category_counts[service.category_name] = category_counts.get(service.category_name, 0) + 1
        
        for category, count in sorted(category_counts.items()):
            _logger.info(f"   • {category}: {count} servicio{'s' if count > 1 else ''}")
        
    except Exception as e:
        db.rollback()
        _logger.error(f"❌ Error ejecutando script: {e}", exc_info=True)
    finally:
        db.close()


if __name__ == "__main__":
    # Ejecutar script para business_id=1
    add_categories_to_services(business_id=1)
