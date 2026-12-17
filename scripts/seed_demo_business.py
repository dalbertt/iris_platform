#!/usr/bin/env python3
"""
Seed a fictitious demo business so the assistant can be tried end to end.

Creates a SERVICE business with services, employees, weekly slots, opening hours
and knowledge documents, then builds its ChromaDB collections.
All data is invented: no real people, phone numbers or emails.

Usage (inside the app container):
    docker compose exec app python scripts/seed_demo_business.py
    docker compose exec app python scripts/seed_demo_business.py --slug demo

If a business with the slug already exists, nothing is duplicated:
the script only rebuilds its vector collections.

Requires OPENAI_API_KEY (embeddings are generated with OpenAI).
"""

import argparse
import logging
import sys
from datetime import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.database import get_database
from app.models import Business, Employee, EmployeeService, KnowledgeDocument, Service
from app.models.business import BusinessStatus, BusinessType
from app.models.business_schedule import BusinessSchedule, DayOfWeek
from app.models.employee import EmployeeRole, EmployeeStatus
from app.models.employee_slot import EmployeeSlot
from app.models.enums import Currency
from app.models.service import ServiceStatus
from app.services.rag_service import initialize_vector_db_for_business, rag_service

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
_logger = logging.getLogger(__name__)

WORKING_DAYS = [
    DayOfWeek.MONDAY, DayOfWeek.TUESDAY, DayOfWeek.WEDNESDAY,
    DayOfWeek.THURSDAY, DayOfWeek.FRIDAY, DayOfWeek.SATURDAY,
]
SLOT_TIMES = [time(9, 0), time(11, 0), time(14, 0), time(16, 0)]

BUSINESS = {
    "name": "Estudio Aurora (demo)",
    "description": (
        "Estudio de belleza ficticio creado para demostrar Iris: peluquería, "
        "manicura, pestañas y tratamientos faciales con reserva por chat."
    ),
    "address": "Av. Ficticia 1234, Montevideo (dirección de demostración)",
    "welcome_message": (
        "¡Hola! Soy Iris, la asistente de Estudio Aurora. "
        "Puedo contarte sobre nuestros servicios y reservarte un turno."
    ),
    "brand_color_primary": "#7C3AED",
    "brand_color_secondary": "#F5F3FF",
    "brand_color_accent": "#F59E0B",
}

SERVICES = [
    {
        "key": "haircut",
        "name": "Corte y peinado",
        "description": "Corte personalizado según tu tipo de cabello, con lavado y peinado final.",
        "duration_minutes": 45,
        "price": 25,
        "category_name": "Peluquería",
        "keywords": ["corte", "pelo", "cabello", "peinado"],
    },
    {
        "key": "manicure",
        "name": "Manicura semipermanente",
        "description": "Manicura completa con esmaltado semipermanente que dura hasta 3 semanas.",
        "duration_minutes": 60,
        "price": 20,
        "category_name": "Uñas",
        "keywords": ["uñas", "manicura", "esmaltado", "semipermanente"],
    },
    {
        "key": "lashes",
        "name": "Extensión de pestañas clásicas",
        "description": "Aplicación pelo a pelo para un efecto natural. Incluye diseño de mirada.",
        "duration_minutes": 120,
        "price": 45,
        "category_name": "Pestañas",
        "keywords": ["pestañas", "extensiones", "lifting", "mirada"],
        "preparation_instructions": "Venir sin maquillaje en los ojos.",
    },
    {
        "key": "facial",
        "name": "Limpieza facial profunda",
        "description": "Limpieza, exfoliación, extracción e hidratación adaptadas a tu tipo de piel.",
        "duration_minutes": 60,
        "price": 35,
        "category_name": "Facial",
        "keywords": ["facial", "limpieza", "piel", "cutis"],
    },
]

EMPLOYEES = [
    {
        "first_name": "Valentina",
        "last_name": "Ríos",
        "role": EmployeeRole.HAIRSTYLIST,
        "specialization": "Cortes y color",
        "bio": "Estilista con 8 años de experiencia en cortes modernos.",
        "services": ["haircut", "manicure"],
    },
    {
        "first_name": "Camila",
        "last_name": "Sosa",
        "role": EmployeeRole.LASHIST,
        "specialization": "Pestañas y tratamientos faciales",
        "bio": "Lashista y cosmetóloga, especialista en miradas naturales.",
        "services": ["lashes", "facial"],
    },
]

KNOWLEDGE = [
    {
        "title": "Política de cancelación",
        "category": "POLICIES",
        "content": (
            "Podés cancelar o reprogramar tu turno sin costo hasta 24 horas antes. "
            "Las cancelaciones con menos de 24 horas o las ausencias sin aviso "
            "pueden requerir una seña para el próximo turno."
        ),
        "tags": ["cancelación", "reprogramar", "seña"],
    },
    {
        "title": "Formas de pago",
        "category": "FAQ",
        "content": (
            "Aceptamos efectivo, tarjetas de débito y crédito y transferencia bancaria. "
            "El pago se realiza al finalizar el servicio."
        ),
        "tags": ["pago", "tarjeta", "efectivo", "transferencia"],
    },
    {
        "title": "Cuidados después de las extensiones de pestañas",
        "category": "SERVICES",
        "content": (
            "Durante las primeras 24 horas evitá mojar las pestañas, el vapor y el maquillaje "
            "en los ojos. Cepillalas cada mañana y hacé un retoque cada 2 o 3 semanas."
        ),
        "tags": ["pestañas", "cuidados", "retoque"],
    },
]


def create_demo_business(db, slug: str) -> Business:
    """Insert the demo business and all its related data in one transaction."""
    business = Business(
        slug=slug,
        business_type=BusinessType.SERVICE,
        status=BusinessStatus.ACTIVE,
        default_currency=Currency.USD,
        chatbot_enabled=True,
        **BUSINESS,
    )
    db.add(business)
    db.flush()

    for day in DayOfWeek:
        db.add(BusinessSchedule(
            business_id=business.id,
            day_of_week=day,
            opening_time=time(9, 0),
            closing_time=time(18, 0),
            is_open=day in WORKING_DAYS,
        ))

    services_by_key = {}
    for data in SERVICES:
        fields = {k: v for k, v in data.items() if k != "key"}
        service = Service(
            business_id=business.id,
            currency=Currency.USD,
            status=ServiceStatus.ACTIVE,
            **fields,
        )
        db.add(service)
        services_by_key[data["key"]] = service
    db.flush()

    for data in EMPLOYEES:
        fields = {k: v for k, v in data.items() if k != "services"}
        employee = Employee(business_id=business.id, status=EmployeeStatus.ACTIVE, **fields)
        db.add(employee)
        db.flush()

        for key in data["services"]:
            db.add(EmployeeService(
                employee_id=employee.id,
                service_id=services_by_key[key].id,
                business_id=business.id,
                is_active=True,
            ))
        for day in WORKING_DAYS:
            for slot_time in SLOT_TIMES:
                db.add(EmployeeSlot(
                    business_id=business.id,
                    employee_id=employee.id,
                    day_of_week=day,
                    slot_time=slot_time,
                    is_active=True,
                ))

    for data in KNOWLEDGE:
        db.add(KnowledgeDocument(business_id=business.id, is_active=True, **data))

    db.commit()
    return business


def count_indexed_services(business_id: int) -> int:
    """initialize_vector_db_for_business logs errors instead of raising, so check the result."""
    store = rag_service.get_vector_store(business_id, "service")
    return store._collection.count() if store else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed a fictitious demo business.")
    parser.add_argument("--slug", default="demo", help="URL slug of the demo business (default: demo)")
    args = parser.parse_args()

    db = next(get_database())
    try:
        business = db.query(Business).filter(Business.slug == args.slug).first()
        if business:
            _logger.info(f"Business '{args.slug}' already exists (id={business.id}); rebuilding its vector collections only")
        else:
            business = create_demo_business(db, args.slug)
            _logger.info(f"Created demo business '{business.name}' (id={business.id})")
        business_id = business.id
    except Exception:
        db.rollback()
        _logger.exception("Could not create the demo business")
        return 1
    finally:
        db.close()

    initialize_vector_db_for_business(business_id)
    indexed = count_indexed_services(business_id)
    if indexed == 0:
        _logger.error("No services were indexed in ChromaDB: check OPENAI_API_KEY and the app logs")
        return 1
    _logger.info(f"{indexed} service documents indexed in ChromaDB")

    _logger.info(f"Done. Chat: /chat/{args.slug}  Catalog: /{args.slug}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
