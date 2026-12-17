"""
Shared fixtures.

Unit tests need no services. Tests marked `db` need PostgreSQL with migrations
applied (`DATABASE_URL`); each one works inside its own throwaway business,
so they never read or delete other data in the database.
"""
import os
import uuid
from dataclasses import dataclass
from datetime import date, time, timedelta

# Some services build OpenAI clients at import time; a placeholder key lets
# them import. Tests never call OpenAI.
os.environ.setdefault("OPENAI_API_KEY", "sk-test-placeholder")

import pytest

from app.database import SessionLocal
from app.models import (
    Appointment, Business, Customer, Employee, EmployeeService, EmployeeSlot, Service,
)
from app.models.business import BusinessStatus, BusinessType
from app.models.business_schedule import DayOfWeek
from app.models.employee import EmployeeRole, EmployeeStatus


def next_weekday(weekday: int) -> date:
    """Next date (never today) falling on `weekday` (Monday=0)."""
    days_ahead = (weekday - date.today().weekday()) % 7 or 7
    return date.today() + timedelta(days=days_ahead)


@dataclass
class Salon:
    """A small salon: two lash artists (Maria preferred) and one facialist, all working Tuesdays."""
    business: Business
    lashes: Service
    facial: Service
    maria: Employee
    lucia: Employee
    ana: Employee
    customer: Customer
    tuesday: date


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture
def salon(db) -> Salon:
    business = Business(
        name="Test Salon",
        slug=f"test-{uuid.uuid4().hex[:12]}",
        business_type=BusinessType.SERVICE,
        status=BusinessStatus.ACTIVE,
    )
    db.add(business)
    db.flush()

    lashes = Service(business_id=business.id, name="Lash extensions", duration_minutes=120, price=45)
    facial = Service(business_id=business.id, name="Deep facial", duration_minutes=60, price=35)
    db.add_all([lashes, facial])
    db.flush()

    def employee(first_name, role):
        emp = Employee(
            business_id=business.id, first_name=first_name, last_name="Test",
            role=role, status=EmployeeStatus.ACTIVE,
        )
        db.add(emp)
        db.flush()
        return emp

    maria = employee("Maria", EmployeeRole.LASHIST)
    lucia = employee("Lucia", EmployeeRole.LASHIST)
    ana = employee("Ana", EmployeeRole.FACIALIST)

    db.add_all([
        EmployeeService(employee_id=maria.id, service_id=lashes.id, business_id=business.id, priority=10),
        EmployeeService(employee_id=lucia.id, service_id=lashes.id, business_id=business.id, priority=1),
        EmployeeService(employee_id=ana.id, service_id=facial.id, business_id=business.id),
    ])
    slots = {maria: [time(9), time(11), time(15)], lucia: [time(9)], ana: [time(9), time(10), time(13)]}
    for emp, times in slots.items():
        for slot_time in times:
            db.add(EmployeeSlot(
                business_id=business.id, employee_id=emp.id,
                day_of_week=DayOfWeek.TUESDAY, slot_time=slot_time,
            ))

    customer = Customer(business_id=business.id, session_id=f"test-{uuid.uuid4().hex}", first_name="Test")
    db.add(customer)
    db.commit()

    yield Salon(business, lashes, facial, maria, lucia, ana, customer, next_weekday(1))

    db.rollback()
    bid = business.id
    for model in (Appointment, EmployeeSlot, EmployeeService, Employee, Service, Customer):
        db.query(model).filter(model.business_id == bid).delete(synchronize_session=False)
    db.query(Business).filter(Business.id == bid).delete(synchronize_session=False)
    db.commit()
