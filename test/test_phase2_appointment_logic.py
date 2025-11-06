"""
Test FASE 2: Lógica de Negocio - Appointment Service con Empleados
Valida:
- get_available_slots_for_service() con empleados
- create_appointment() con validaciones de empleados
- Validaciones de disponibilidad y conflictos
"""

import sys
import os
sys.path.append('/app')

from datetime import datetime, date, time, timedelta, timezone
from app.database import get_database
from app.models import Business, Service, Customer, Employee, EmployeeService, EmployeeSlot, Appointment
from app.models.employee import EmployeeStatus, EmployeeRole
from app.models.business_schedule import DayOfWeek
from app.models.appointment import AppointmentStatus
from app.models.service import ServiceCategory
from app.services.appointment_service import AppointmentManagementService
from app.schemas.appointment import AppointmentCreate
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def setup_test_data(db):
    """Configurar datos de prueba para testing"""
    logger.info("📦 Configurando datos de prueba...")
    
    # Obtener business existente
    business = db.query(Business).first()
    if not business:
        raise Exception("No hay business en la BD para testing")
    
    # Crear servicio de prueba (extensiones de pestañas)
    service_extensions = Service(
        name="Extensiones de Pestañas Volumen",
        description="Extensiones de pestañas con técnica de volumen ruso",
        duration_minutes=120,
        price=120.00,
        category=ServiceCategory.BEAUTY,
        business_id=business.id
    )
    db.add(service_extensions)
    
    # Crear servicio de limpieza facial
    service_facial = Service(
        name="Limpieza Facial Profunda",
        description="Tratamiento facial completo con extracción",
        duration_minutes=60,
        price=80.00,
        category=ServiceCategory.BEAUTY,
        business_id=business.id
    )
    db.add(service_facial)
    db.commit()
    
    # Crear empleados
    maria = Employee(
        business_id=business.id,
        first_name="María",
        last_name="González",
        email="maria.test@example.com",
        role=EmployeeRole.LASHIST,
        specialization="Especialista en extensiones clásicas y volumen",
        status=EmployeeStatus.ACTIVE
    )
    db.add(maria)
    
    ana = Employee(
        business_id=business.id,
        first_name="Ana",
        last_name="Martínez",
        email="ana.test@example.com",
        role=EmployeeRole.FACIALIST,
        specialization="Facialista con 10 años de experiencia",
        status=EmployeeStatus.ACTIVE
    )
    db.add(ana)
    db.commit()
    
    # Asignar servicios a empleados
    # María hace extensiones
    emp_svc_maria = EmployeeService(
        employee_id=maria.id,
        service_id=service_extensions.id,
        business_id=business.id,
        is_active=True
    )
    db.add(emp_svc_maria)
    
    # Ana hace limpieza facial
    emp_svc_ana = EmployeeService(
        employee_id=ana.id,
        service_id=service_facial.id,
        business_id=business.id,
        is_active=True
    )
    db.add(emp_svc_ana)
    db.commit()
    
    # Crear slots para María (Martes 9:00, 11:00, 15:00)
    slots_maria = [
        EmployeeSlot(
            business_id=business.id,
            employee_id=maria.id,
            day_of_week=DayOfWeek.TUESDAY,
            slot_time=time(9, 0),
            is_active=True,
            is_recurring=True
        ),
        EmployeeSlot(
            business_id=business.id,
            employee_id=maria.id,
            day_of_week=DayOfWeek.TUESDAY,
            slot_time=time(11, 0),
            is_active=True,
            is_recurring=True
        ),
        EmployeeSlot(
            business_id=business.id,
            employee_id=maria.id,
            day_of_week=DayOfWeek.TUESDAY,
            slot_time=time(15, 0),
            is_active=True,
            is_recurring=True
        )
    ]
    for slot in slots_maria:
        db.add(slot)
    
    # Crear slots para Ana (Martes 9:00, 10:00, 13:00)
    slots_ana = [
        EmployeeSlot(
            business_id=business.id,
            employee_id=ana.id,
            day_of_week=DayOfWeek.TUESDAY,
            slot_time=time(9, 0),
            is_active=True,
            is_recurring=True
        ),
        EmployeeSlot(
            business_id=business.id,
            employee_id=ana.id,
            day_of_week=DayOfWeek.TUESDAY,
            slot_time=time(10, 0),
            is_active=True,
            is_recurring=True
        ),
        EmployeeSlot(
            business_id=business.id,
            employee_id=ana.id,
            day_of_week=DayOfWeek.TUESDAY,
            slot_time=time(13, 0),
            is_active=True,
            is_recurring=True
        )
    ]
    for slot in slots_ana:
        db.add(slot)
    
    db.commit()
    
    # Obtener o crear customer para citas
    customer = db.query(Customer).first()
    if not customer:
        logger.info("   ⚠️  No hay customer, creando uno de prueba...")
        customer = Customer(
            business_id=business.id,
            telegram_user_id=123456789,
            telegram_username="test_customer",
            first_name="Test",
            last_name="Customer"
        )
        db.add(customer)
        db.commit()
        logger.info(f"   ✅ Customer creado: {customer.telegram_username}")
    
    logger.info(f"   ✅ Business: {business.name} (ID: {business.id})")
    logger.info(f"   ✅ Servicios creados: {service_extensions.name}, {service_facial.name}")
    logger.info(f"   ✅ Empleados creados: {maria.full_name}, {ana.full_name}")
    logger.info(f"   ✅ Slots creados: {len(slots_maria)} para María, {len(slots_ana)} para Ana")
    logger.info(f"   ✅ Customer: {customer.telegram_username or 'N/A'} (ID: {customer.id})")
    
    return {
        "business": business,
        "service_extensions": service_extensions,
        "service_facial": service_facial,
        "maria": maria,
        "ana": ana,
        "customer": customer
    }


def test_get_available_slots(db, test_data):
    """Test: Consultar disponibilidad por servicio"""
    logger.info("\n✅ Test 1: Consultar disponibilidad de slots")
    
    # Fecha de prueba: próximo martes
    today = date.today()
    days_until_tuesday = (1 - today.weekday()) % 7  # 1 = Tuesday
    if days_until_tuesday == 0:
        days_until_tuesday = 7  # Si hoy es martes, usar el próximo
    target_date = today + timedelta(days=days_until_tuesday)
    
    logger.info(f"   📅 Consultando disponibilidad para: {target_date} (martes)")
    
    # Consultar disponibilidad para extensiones (María)
    result = AppointmentManagementService.get_available_slots_for_service(
        business_id=test_data["business"].id,
        service_id=test_data["service_extensions"].id,
        target_date=target_date,
        db=db
    )
    
    logger.info(f"   📊 Servicio: {result['service_name']}")
    logger.info(f"   📊 Empleados disponibles: {len(result['employees'])}")
    
    for emp in result["employees"]:
        logger.info(f"      👤 {emp['employee_name']} ({emp['employee_role']})")
        logger.info(f"         Slots disponibles: {len([s for s in emp['available_slots'] if s['is_available']])}/{len(emp['available_slots'])}")
        for slot in emp["available_slots"]:
            status = "✅ Disponible" if slot["is_available"] else "❌ Ocupado"
            logger.info(f"         - {slot['time']} ({slot['duration_minutes']} min) {status}")
    
    assert len(result["employees"]) == 1, "Debe haber 1 empleado (María)"
    assert result["employees"][0]["employee_name"] == "María González"
    assert len(result["employees"][0]["available_slots"]) == 3, "María debe tener 3 slots"
    
    logger.info("   ✅ Test 1 PASADO")
    return result


def test_create_appointment_success(db, test_data):
    """Test: Crear cita exitosamente"""
    logger.info("\n✅ Test 2: Crear cita exitosamente")
    
    # Fecha de prueba: próximo martes a las 9:00 (con timezone UTC)
    today = date.today()
    days_until_tuesday = (1 - today.weekday()) % 7
    if days_until_tuesday == 0:
        days_until_tuesday = 7
    target_date = today + timedelta(days=days_until_tuesday)
    appointment_datetime = datetime.combine(target_date, time(9, 0), tzinfo=timezone.utc)
    
    logger.info(f"   📅 Creando cita para: {appointment_datetime}")
    logger.info(f"   👤 Empleado: {test_data['maria'].full_name}")
    logger.info(f"   💼 Servicio: {test_data['service_extensions'].name}")
    
    appointment_data = AppointmentCreate(
        business_id=test_data["business"].id,
        service_id=test_data["service_extensions"].id,
        user_id=test_data["customer"].id,
        employee_id=test_data["maria"].id,
        appointment_datetime=appointment_datetime,
        client_name="Cliente Prueba",
        client_phone="+56912345678",
        notes="Cita de prueba - extensiones volumen"
    )
    
    appointment = AppointmentManagementService.create_appointment(appointment_data, db)
    
    logger.info(f"   ✅ Cita creada con ID: {appointment.id}")
    logger.info(f"   ✅ Estado: {appointment.status.value}")
    logger.info(f"   ✅ Empleado asignado: {appointment.employee.full_name if appointment.employee else 'N/A'}")
    logger.info(f"   ✅ Slot asignado ID: {appointment.employee_slot_id}")
    
    assert appointment.id is not None
    assert appointment.employee_id == test_data["maria"].id
    assert appointment.employee_slot_id is not None
    assert appointment.status == AppointmentStatus.PENDING
    
    logger.info("   ✅ Test 2 PASADO")
    return appointment


def test_create_simultaneous_appointments(db, test_data):
    """Test: Crear citas simultáneas para diferentes empleados"""
    logger.info("\n✅ Test 3: Crear citas simultáneas (diferentes empleados)")
    
    # Ambas citas a las 9:00 AM del martes (con timezone UTC)
    today = date.today()
    days_until_tuesday = (1 - today.weekday()) % 7
    if days_until_tuesday == 0:
        days_until_tuesday = 7
    target_date = today + timedelta(days=days_until_tuesday)
    appointment_datetime = datetime.combine(target_date, time(9, 0), tzinfo=timezone.utc)
    
    logger.info(f"   📅 Horario: {appointment_datetime}")
    
    # Cita 2: Ana - Limpieza facial (debe permitirse)
    logger.info(f"   👤 Creando cita para Ana (limpieza facial)...")
    
    appointment_data_ana = AppointmentCreate(
        business_id=test_data["business"].id,
        service_id=test_data["service_facial"].id,
        user_id=test_data["customer"].id,
        employee_id=test_data["ana"].id,
        appointment_datetime=appointment_datetime,
        client_name="Cliente Prueba 2",
        client_phone="+56987654321",
        notes="Cita de prueba - limpieza facial"
    )
    
    appointment_ana = AppointmentManagementService.create_appointment(appointment_data_ana, db)
    
    logger.info(f"   ✅ Cita de Ana creada con ID: {appointment_ana.id}")
    logger.info(f"   ✅ VALIDACIÓN: Dos citas simultáneas permitidas (diferentes empleados)")
    
    # Verificar que ambas existen
    count = db.query(Appointment).filter(
        Appointment.appointment_datetime == appointment_datetime,
        Appointment.status.in_([AppointmentStatus.PENDING, AppointmentStatus.CONFIRMED])
    ).count()
    
    logger.info(f"   📊 Total de citas a las 9:00 AM: {count}")
    assert count == 2, "Deben existir 2 citas simultáneas"
    
    logger.info("   ✅ Test 3 PASADO")


def test_create_appointment_conflict(db, test_data):
    """Test: Intentar crear cita en horario ocupado (mismo empleado)"""
    logger.info("\n✅ Test 4: Validar rechazo de cita en horario ocupado")
    
    # Intentar crear OTRA cita para María a las 9:00 (ya está ocupada) con timezone UTC
    today = date.today()
    days_until_tuesday = (1 - today.weekday()) % 7
    if days_until_tuesday == 0:
        days_until_tuesday = 7
    target_date = today + timedelta(days=days_until_tuesday)
    appointment_datetime = datetime.combine(target_date, time(9, 0), tzinfo=timezone.utc)
    
    logger.info(f"   📅 Intentando crear cita para María a las 9:00 (ocupada)...")
    
    appointment_data = AppointmentCreate(
        business_id=test_data["business"].id,
        service_id=test_data["service_extensions"].id,
        user_id=test_data["customer"].id,
        employee_id=test_data["maria"].id,
        appointment_datetime=appointment_datetime,
        client_name="Cliente Conflicto",
        client_phone="+56999999999"
    )
    
    try:
        AppointmentManagementService.create_appointment(appointment_data, db)
        logger.error("   ❌ ERROR: No se rechazó la cita duplicada!")
        assert False, "Debió lanzar ValueError"
    except ValueError as e:
        logger.info(f"   ✅ Cita rechazada correctamente: {str(e)}")
        assert "ya tiene una cita" in str(e).lower()
    
    logger.info("   ✅ Test 4 PASADO")


def test_invalid_employee_service(db, test_data):
    """Test: Validar rechazo cuando empleado no puede prestar el servicio"""
    logger.info("\n✅ Test 5: Validar rechazo de empleado no habilitado para servicio")
    
    # Intentar asignar a María un servicio que no hace (limpieza facial) con timezone UTC
    today = date.today()
    days_until_tuesday = (1 - today.weekday()) % 7
    if days_until_tuesday == 0:
        days_until_tuesday = 7
    target_date = today + timedelta(days=days_until_tuesday)
    appointment_datetime = datetime.combine(target_date, time(11, 0), tzinfo=timezone.utc)
    
    logger.info(f"   👤 Intentando asignar limpieza facial a María (no habilitada)...")
    
    appointment_data = AppointmentCreate(
        business_id=test_data["business"].id,
        service_id=test_data["service_facial"].id,  # Servicio de Ana
        user_id=test_data["customer"].id,
        employee_id=test_data["maria"].id,  # María no lo hace
        appointment_datetime=appointment_datetime,
        client_name="Cliente Inválido"
    )
    
    try:
        AppointmentManagementService.create_appointment(appointment_data, db)
        logger.error("   ❌ ERROR: No se rechazó empleado no habilitado!")
        assert False, "Debió lanzar ValueError"
    except ValueError as e:
        logger.info(f"   ✅ Rechazado correctamente: {str(e)}")
        assert "no está habilitado" in str(e).lower()
    
    logger.info("   ✅ Test 5 PASADO")


def cleanup_test_data(db, test_data):
    """Limpiar datos de prueba"""
    logger.info("\n🧹 Limpiando datos de prueba...")
    
    # Eliminar citas
    db.query(Appointment).filter(
        Appointment.business_id == test_data["business"].id
    ).delete()
    
    # Eliminar slots
    db.query(EmployeeSlot).filter(
        EmployeeSlot.business_id == test_data["business"].id
    ).delete()
    
    # Eliminar employee services
    db.query(EmployeeService).filter(
        EmployeeService.business_id == test_data["business"].id
    ).delete()
    
    # Eliminar empleados
    db.query(Employee).filter(
        Employee.business_id == test_data["business"].id
    ).delete()
    
    # Eliminar servicios de prueba
    db.query(Service).filter(
        Service.name.in_([
            "Extensiones de Pestañas Volumen",
            "Limpieza Facial Profunda"
        ])
    ).delete()
    
    db.commit()
    logger.info("   ✅ Datos de prueba eliminados")


if __name__ == "__main__":
    logger.info("=" * 60)
    logger.info("🧪 TEST FASE 2: Lógica de Negocio - Appointment Service")
    logger.info("=" * 60)
    
    db = next(get_database())
    
    try:
        # Setup
        test_data = setup_test_data(db)
        
        # Tests
        test_get_available_slots(db, test_data)
        test_create_appointment_success(db, test_data)
        test_create_simultaneous_appointments(db, test_data)
        test_create_appointment_conflict(db, test_data)
        test_invalid_employee_service(db, test_data)
        
        # Cleanup
        cleanup_test_data(db, test_data)
        
        logger.info("\n" + "=" * 60)
        logger.info("✅ FASE 2 COMPLETADA EXITOSAMENTE")
        logger.info("=" * 60)
        logger.info("\n📊 RESUMEN:")
        logger.info("✅ get_available_slots_for_service() - OK")
        logger.info("✅ create_appointment() con empleados - OK")
        logger.info("✅ Validación de disponibilidad - OK")
        logger.info("✅ Validación de conflictos - OK")
        logger.info("✅ Validación de empleado-servicio - OK")
        logger.info("✅ Citas simultáneas (diferentes empleados) - OK")
        logger.info("\n🚀 Listo para continuar con FASE 3: API REST Endpoints")
        
    except Exception as e:
        logger.error(f"\n❌ Error en testing: {e}")
        import traceback
        traceback.print_exc()
        
        # Intentar cleanup aunque falle
        try:
            if 'test_data' in locals():
                cleanup_test_data(db, test_data)
        except:
            pass
    finally:
        db.close()
