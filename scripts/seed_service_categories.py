"""
Script para poblar categorías iniciales de servicios.

Ejecutar:
docker-compose exec app python scripts/seed_service_categories.py
"""

import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.database import get_database
from app.models.service_category import ServiceCategory
import logging

logging.basicConfig(level=logging.INFO)
_logger = logging.getLogger(__name__)


# Categorías iniciales organizadas por vertical
INITIAL_CATEGORIES = [
    # Belleza - Pestañas y Cejas
    {
        "name": "Extensiones De Pestañas",
        "description": "Servicios de extensiones de pestañas, lifting, laminado"
    },
    {
        "name": "Tratamientos De Cejas",
        "description": "Diseño, micropigmentación, laminado de cejas"
    },
    
    # Belleza - Rostro y Piel
    {
        "name": "Tratamientos Faciales",
        "description": "Limpiezas faciales, peelings, hidratación, antiedad"
    },
    {
        "name": "Depilaciones",
        "description": "Depilación láser, cera, IPL"
    },
    {
        "name": "Micropigmentación",
        "description": "Micropigmentación de cejas, labios, delineado"
    },
    
    # Belleza - Manos y Pies
    {
        "name": "Manicura",
        "description": "Manicura clásica, semi-permanente, acrílicas, nail art"
    },
    {
        "name": "Pedicura",
        "description": "Pedicura clásica, spa, tratamientos de pies"
    },
    
    # Spa y Bienestar
    {
        "name": "Masajes",
        "description": "Masajes relajantes, terapéuticos, descontracturantes"
    },
    {
        "name": "Tratamientos Corporales",
        "description": "Envolturas, exfoliaciones, drenaje linfático"
    },
    {
        "name": "Spa",
        "description": "Circuitos spa, hidromasaje, sauna"
    },
    
    # Peluquería
    {
        "name": "Peluquería",
        "description": "Cortes, tintes, mechas, peinados"
    },
    {
        "name": "Tratamientos Capilares",
        "description": "Keratina, botox capilar, hidratación profunda"
    },
    
    # Body Modification
    {
        "name": "Piercings",
        "description": "Perforaciones corporales, joyería"
    },
    {
        "name": "Tatuajes",
        "description": "Tatuajes artísticos, cover-up, eliminación"
    },
    
    # Otros
    {
        "name": "Maquillaje",
        "description": "Maquillaje social, novias, caracterización"
    },
    {
        "name": "Servicios Generales",
        "description": "Otros servicios no categorizados"
    },
]


def seed_categories():
    """Poblar categorías iniciales en la base de datos"""
    db = next(get_database())
    
    try:
        _logger.info("🌱 Iniciando seed de categorías de servicios...")
        
        created_count = 0
        skipped_count = 0
        
        for cat_data in INITIAL_CATEGORIES:
            # Verificar si ya existe
            existing = db.query(ServiceCategory).filter(
                ServiceCategory.name == cat_data["name"]
            ).first()
            
            if existing:
                _logger.info(f"   ⏭️  '{cat_data['name']}' ya existe")
                skipped_count += 1
                continue
            
            # Crear nueva categoría
            category = ServiceCategory(
                name=cat_data["name"],
                description=cat_data.get("description"),
                is_active=True
            )
            db.add(category)
            created_count += 1
            _logger.info(f"   ✅ Creada: '{cat_data['name']}'")
        
        # Commit
        db.commit()
        
        # Resumen
        _logger.info(f"\n{'='*60}")
        _logger.info(f"📊 RESUMEN:")
        _logger.info(f"   • Categorías creadas: {created_count}")
        _logger.info(f"   • Categorías existentes: {skipped_count}")
        _logger.info(f"   • Total en BD: {db.query(ServiceCategory).count()}")
        _logger.info(f"{'='*60}\n")
        
    except Exception as e:
        db.rollback()
        _logger.error(f"❌ Error en seed: {e}", exc_info=True)
    finally:
        db.close()


if __name__ == "__main__":
    seed_categories()
