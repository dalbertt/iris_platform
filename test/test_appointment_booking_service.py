"""
Booking rules enforced by AppointmentManagementService against PostgreSQL.

These are the guarantees the LLM relies on when it calls the booking tools:
whatever the model says, an appointment is only stored if the employee offers
the service, has a slot at that time and is not already booked.
"""
from datetime import datetime, time, timezone

import pytest

from app.models.appointment import AppointmentStatus
from app.models.business_schedule import DayOfWeek
from app.models.employee_slot import EmployeeSlot
from app.schemas.appointment import AppointmentCreate
from app.services.appointment_service import AppointmentManagementService as Booking

pytestmark = pytest.mark.db


def booking_request(salon, service, at: time, employee=None, client_name="Test Client"):
    return AppointmentCreate(
        business_id=salon.business.id,
        service_id=service.id,
        user_id=salon.customer.id,
        employee_id=employee.id if employee else None,
        appointment_datetime=datetime.combine(salon.tuesday, at, tzinfo=timezone.utc),
        client_name=client_name,
        client_phone="099000000",
    )


def slots_by_employee(result) -> dict:
    return {
        e["employee_name"]: {s["time"]: s["is_available"] for s in e["available_slots"]}
        for e in result["employees"]
    }


def test_availability_lists_only_employees_who_offer_the_service(db, salon):
    result = Booking.get_available_slots_for_service(
        business_id=salon.business.id, service_id=salon.lashes.id, target_date=salon.tuesday, db=db,
    )

    assert slots_by_employee(result) == {
        "Maria Test": {"09:00": True, "11:00": True, "15:00": True},
        "Lucia Test": {"09:00": True},
    }


def test_booked_slot_is_reported_as_occupied(db, salon):
    Booking.create_appointment(booking_request(salon, salon.lashes, time(9), salon.maria), db)

    result = Booking.get_available_slots_for_service(
        business_id=salon.business.id, service_id=salon.lashes.id, target_date=salon.tuesday, db=db,
    )

    assert slots_by_employee(result)["Maria Test"]["09:00"] is False
    assert slots_by_employee(result)["Lucia Test"]["09:00"] is True


def test_booking_is_stored_pending_and_linked_to_the_slot(db, salon):
    appointment = Booking.create_appointment(booking_request(salon, salon.lashes, time(11), salon.maria), db)

    assert appointment.id is not None
    assert appointment.status == AppointmentStatus.PENDING
    assert appointment.employee_id == salon.maria.id
    assert appointment.employee_slot_id is not None
    assert appointment.duration_minutes == 120
    assert appointment.price_snapshot == salon.lashes.price


def test_different_employees_can_be_booked_at_the_same_time(db, salon):
    Booking.create_appointment(booking_request(salon, salon.lashes, time(9), salon.maria), db)
    second = Booking.create_appointment(booking_request(salon, salon.facial, time(9), salon.ana), db)

    assert second.employee_id == salon.ana.id


def test_same_employee_cannot_be_double_booked(db, salon):
    Booking.create_appointment(booking_request(salon, salon.lashes, time(9), salon.maria), db)

    with pytest.raises(ValueError, match="ya tiene una cita"):
        Booking.create_appointment(booking_request(salon, salon.lashes, time(9), salon.maria), db)


def test_employee_must_offer_the_requested_service(db, salon):
    with pytest.raises(ValueError, match="no está habilitado"):
        Booking.create_appointment(booking_request(salon, salon.facial, time(11), salon.maria), db)


def test_booking_outside_the_employee_slots_is_rejected(db, salon):
    with pytest.raises(ValueError, match="no tiene disponibilidad"):
        Booking.create_appointment(booking_request(salon, salon.lashes, time(10), salon.maria), db)


def test_service_longer_than_the_slot_is_rejected(db, salon):
    db.query(EmployeeSlot).filter(
        EmployeeSlot.employee_id == salon.maria.id,
        EmployeeSlot.day_of_week == DayOfWeek.TUESDAY,
        EmployeeSlot.slot_time == time(15),
    ).update({"max_duration_minutes": 60})
    db.commit()

    with pytest.raises(ValueError, match="requiere 120 minutos"):
        Booking.create_appointment(booking_request(salon, salon.lashes, time(15), salon.maria), db)


def test_auto_assignment_prefers_the_highest_priority_employee(db, salon):
    appointment = Booking.create_appointment(booking_request(salon, salon.lashes, time(9)), db)

    assert appointment.employee_id == salon.maria.id


def test_auto_assignment_falls_back_to_the_next_free_employee(db, salon):
    Booking.create_appointment(booking_request(salon, salon.lashes, time(9), salon.maria), db)

    appointment = Booking.create_appointment(booking_request(salon, salon.lashes, time(9)), db)

    assert appointment.employee_id == salon.lucia.id


def test_auto_assignment_fails_when_nobody_is_free(db, salon):
    Booking.create_appointment(booking_request(salon, salon.lashes, time(9), salon.maria), db)
    Booking.create_appointment(booking_request(salon, salon.lashes, time(9), salon.lucia), db)

    with pytest.raises(ValueError, match="No hay empleados disponibles"):
        Booking.create_appointment(booking_request(salon, salon.lashes, time(9)), db)
