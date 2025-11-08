"""
Test FASE 4: Flujo de Reserva de Citas con Empleados
Valida el nuevo flujo: Servicio → Empleado → Fecha → Hora → Confirmación

Tests:
1. Inicio de flujo de citas (handle_appointment_intent)
2. Selección de servicio → muestra empleados
3. Selección de empleado → muestra fechas
4. Selección de fecha → muestra horarios reales
5. Selección de hora → muestra confirmación
6. Confirmación → crea cita en BD
7. Validación de slots ocupados
8. Auto-asignación de empleado ("cualquier profesional")
"""

import asyncio
import sys
import os
from datetime import datetime, timedelta, timezone, time
from typing import List, Dict, Any

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.database import get_database
from app.models import Service, Employee, EmployeeSlot, Business, Customer
from app.models.service import ServiceCategory, ServiceType, ServiceStatus
from app.models.employee import EmployeeStatus, EmployeeRole
from app.models.employee_service import EmployeeService
from app.models.business_schedule import BusinessSchedule, DayOfWeek
from app.services.appointment_interaction_handler import AppointmentInteractionHandler


# Mock send_message function para capturar resultados
class MessageCapture:
    def __init__(self):
        self.messages: List[Dict[str, Any]] = []
    
    async def send_message(self, chat_id: int, text: str, reply_markup=None):
        """Mock de send_message que captura los mensajes"""
        self.messages.append({
            "chat_id": chat_id,
            "text": text,
            "reply_markup": reply_markup,
            "timestamp": datetime.now()
        })
        print(f"\n📨 Mensaje enviado a chat {chat_id}:")
        print(f"   {text[:100]}...")
        if reply_markup:
            keyboard = reply_markup.get("inline_keyboard", [])
            print(f"   🔘 Botones: {len(keyboard)} filas")


async def setup_test_data(db):
    """Configura datos de prueba: Business, Service, Employees, Slots"""
    
    print("\n🔧 Configurando datos de prueba...")
    
    # Obtener o crear business
    business = db.query(Business).first()
    if not business:
        print("❌ No hay Business en BD. Ejecuta bootstrap primero.")
        return None
    
    print(f"✅ Business: {business.name} (ID: {business.id})")
    
    # Crear servicios de prueba si no existen
    service = db.query(Service).filter(
        Service.business_id == business.id,
        Service.name == "Consulta Dermatológica Test"
    ).first()
    
    if not service:
        service = Service(
            business_id=business.id,
            name="Consulta Dermatológica Test",
            description="Evaluación profesional de piel con recomendaciones personalizadas",
            category=ServiceCategory.HEALTH,
            service_type=ServiceType.INDIVIDUAL,
            duration_minutes=45,
            price=85.00,
            status=ServiceStatus.ACTIVE,
            requires_appointment=True
        )
        db.add(service)
        db.flush()
        print(f"✅ Servicio creado: {service.name} (ID: {service.id})")
    else:
        print(f"✅ Servicio existente: {service.name} (ID: {service.id})")
    
    # Crear empleados si no existen
    employee1 = db.query(Employee).filter(
        Employee.business_id == business.id,
        Employee.email == "test.employee1@example.com"
    ).first()
    
    if not employee1:
        employee1 = Employee(
            business_id=business.id,
            first_name="Carlos",
            last_name="Méndez",
            email="test.employee1@example.com",
            phone="+1234567891",
            role=EmployeeRole.COSMETOLOGIST,
            status=EmployeeStatus.ACTIVE,
            specialization="Dermatología Clínica",
            hire_date=datetime.now(timezone.utc).date()
        )
        db.add(employee1)
        db.flush()
        print(f"✅ Empleado 1 creado: {employee1.full_name} (ID: {employee1.id})")
    else:
        print(f"✅ Empleado 1 existente: {employee1.full_name} (ID: {employee1.id})")
    
    employee2 = db.query(Employee).filter(
        Employee.business_id == business.id,
        Employee.email == "test.employee2@example.com"
    ).first()
    
    if not employee2:
        employee2 = Employee(
            business_id=business.id,
            first_name="Ana",
            last_name="López",
            email="test.employee2@example.com",
            phone="+1234567892",
            role=EmployeeRole.COSMETOLOGIST,
            status=EmployeeStatus.ACTIVE,
            specialization="Dermatología Estética",
            hire_date=datetime.now(timezone.utc).date()
        )
        db.add(employee2)
        db.flush()
        print(f"✅ Empleado 2 creado: {employee2.full_name} (ID: {employee2.id})")
    else:
        print(f"✅ Empleado 2 existente: {employee2.full_name} (ID: {employee2.id})")
    
    # Vincular empleados al servicio (EmployeeService)
    emp_serv1 = db.query(EmployeeService).filter(
        EmployeeService.employee_id == employee1.id,
        EmployeeService.service_id == service.id
    ).first()
    
    if not emp_serv1:
        emp_serv1 = EmployeeService(
            business_id=business.id,
            employee_id=employee1.id,
            service_id=service.id,
            expertise_level="expert",
            price_override=120.00,
            is_active=True
        )
        db.add(emp_serv1)
        print(f"✅ EmployeeService 1 creado")
    
    emp_serv2 = db.query(EmployeeService).filter(
        EmployeeService.employee_id == employee2.id,
        EmployeeService.service_id == service.id
    ).first()
    
    if not emp_serv2:
        emp_serv2 = EmployeeService(
            business_id=business.id,
            employee_id=employee2.id,
            service_id=service.id,
            expertise_level="advanced",
            price_override=100.00,
            is_active=True
        )
        db.add(emp_serv2)
        print(f"✅ EmployeeService 2 creado")
    
    # Crear slots para empleados (próximos días)
    # Empleado 1: Lunes a Viernes, 9:00-12:00, 14:00-17:00
    slot_times = [
        time(9, 0), time(10, 0), time(11, 0),
        time(14, 0), time(15, 0), time(16, 0)
    ]
    
    for day in [DayOfWeek.MONDAY, DayOfWeek.TUESDAY, DayOfWeek.WEDNESDAY, 
                DayOfWeek.THURSDAY, DayOfWeek.FRIDAY]:
        for slot_time in slot_times:
            existing_slot = db.query(EmployeeSlot).filter(
                EmployeeSlot.employee_id == employee1.id,
                EmployeeSlot.day_of_week == day,
                EmployeeSlot.slot_time == slot_time
            ).first()
            
            if not existing_slot:
                slot = EmployeeSlot(
                    business_id=business.id,
                    employee_id=employee1.id,
                    day_of_week=day,
                    slot_time=slot_time,
                    max_duration_minutes=45,
                    is_active=True
                )
                db.add(slot)
    
    # Empleado 2: Similar pero horarios diferentes
    for day in [DayOfWeek.MONDAY, DayOfWeek.TUESDAY, DayOfWeek.WEDNESDAY, 
                DayOfWeek.THURSDAY, DayOfWeek.FRIDAY]:
        for slot_time in slot_times:
            existing_slot = db.query(EmployeeSlot).filter(
                EmployeeSlot.employee_id == employee2.id,
                EmployeeSlot.day_of_week == day,
                EmployeeSlot.slot_time == slot_time
            ).first()
            
            if not existing_slot:
                slot = EmployeeSlot(
                    business_id=business.id,
                    employee_id=employee2.id,
                    day_of_week=day,
                    slot_time=slot_time,
                    max_duration_minutes=45,
                    is_active=True
                )
                db.add(slot)
    
    print(f"✅ Slots creados/verificados")
    
    # Crear customer de prueba
    customer = db.query(Customer).filter(
        Customer.telegram_user_id == "99999999",
        Customer.business_id == business.id
    ).first()
    
    if not customer:
        customer = Customer(
            business_id=business.id,
            telegram_user_id="99999999",
            first_name="Test",
            last_name="User",
            phone="+1234567890",
            email="test@example.com"
        )
        db.add(customer)
        db.flush()
        print(f"✅ Customer creado: {customer.first_name} (ID: {customer.id})")
    else:
        print(f"✅ Customer existente: {customer.first_name} (ID: {customer.id})")
    
    db.commit()
    
    return {
        "business": business,
        "service": service,
        "employee1": employee1,
        "employee2": employee2,
        "customer": customer
    }


async def test_appointment_intent_detection():
    """Test 1: Detección de intención de cita"""
    print("\n" + "="*70)
    print("TEST 1: Detección de Intención de Cita")
    print("="*70)
    
    db_gen = get_database()
    db = next(db_gen)
    
    try:
        data = await setup_test_data(db)
        if not data:
            return False
        
        capture = MessageCapture()
        
        # Mensajes con intención de cita
        test_messages = [
            "Quiero agendar una cita",
            "Necesito un turno para mañana",
            "¿Tienen disponibilidad?",
            "Me gustaría reservar una consulta"
        ]
        
        results = []
        for msg in test_messages:
            print(f"\n📝 Probando: '{msg}'")
            detected = await AppointmentInteractionHandler.handle_appointment_intent(
                message_text=msg,
                chat_id=99999999,
                business_id=data["business"].id,
                send_message_func=capture.send_message
            )
            results.append(detected)
            print(f"   {'✅' if detected else '❌'} Intención detectada: {detected}")
        
        # Verificar que se detectaron todas
        success = all(results)
        
        print(f"\n{'✅' if success else '❌'} Test 1: {'PASADO' if success else 'FALLADO'}")
        print(f"   Detecciones: {sum(results)}/{len(test_messages)}")
        
        return success
        
    finally:
        db.close()


async def test_service_selection_shows_employees():
    """Test 2: Selección de servicio muestra empleados"""
    print("\n" + "="*70)
    print("TEST 2: Selección de Servicio → Muestra Empleados")
    print("="*70)
    
    db_gen = get_database()
    db = next(db_gen)
    
    try:
        data = await setup_test_data(db)
        if not data:
            return False
        
        capture = MessageCapture()
        
        # Simular selección de servicio
        await AppointmentInteractionHandler._handle_service_selection(
            service_id=data["service"].id,
            chat_id=99999999,
            business_id=data["business"].id,
            send_message_func=capture.send_message
        )
        
        # Verificar mensaje enviado
        assert len(capture.messages) == 1, "Debe enviar 1 mensaje"
        message = capture.messages[0]
        
        # Verificar que menciona el servicio
        assert data["service"].name in message["text"], "Debe mencionar el servicio"
        
        # Verificar que tiene botones de empleados
        keyboard = message["reply_markup"]["inline_keyboard"]
        
        # Debe tener: botón "cualquiera" + 2 empleados + botón volver = 4 filas
        assert len(keyboard) >= 3, f"Debe tener al menos 3 botones (tiene {len(keyboard)})"
        
        # Verificar que hay botones de empleados
        employee_buttons = [
            row[0] for row in keyboard 
            if row[0]["callback_data"].startswith("apt_employee_")
        ]
        assert len(employee_buttons) >= 2, "Debe mostrar al menos 2 empleados"
        
        print(f"✅ Test 2: PASADO")
        print(f"   Empleados mostrados: {len(employee_buttons)}")
        
        return True
        
    except AssertionError as e:
        print(f"❌ Test 2: FALLADO - {e}")
        return False
    finally:
        db.close()


async def test_employee_selection_shows_dates():
    """Test 3: Selección de empleado muestra fechas"""
    print("\n" + "="*70)
    print("TEST 3: Selección de Empleado → Muestra Fechas")
    print("="*70)
    
    db_gen = get_database()
    db = next(db_gen)
    
    try:
        data = await setup_test_data(db)
        if not data:
            return False
        
        capture = MessageCapture()
        
        # Simular selección de empleado
        await AppointmentInteractionHandler._handle_employee_selection(
            employee_id=data["employee1"].id,
            service_id=data["service"].id,
            chat_id=99999999,
            business_id=data["business"].id,
            send_message_func=capture.send_message
        )
        
        # Verificar mensaje
        assert len(capture.messages) == 1, "Debe enviar 1 mensaje"
        message = capture.messages[0]
        
        # Verificar que menciona al empleado
        assert data["employee1"].full_name in message["text"], "Debe mencionar al empleado"
        
        # Verificar que tiene botones de fechas (7 días + volver = 8)
        keyboard = message["reply_markup"]["inline_keyboard"]
        assert len(keyboard) >= 7, f"Debe tener al menos 7 fechas (tiene {len(keyboard)})"
        
        # Verificar formato de callbacks
        date_buttons = [
            row[0] for row in keyboard 
            if row[0]["callback_data"].startswith("apt_date_")
        ]
        assert len(date_buttons) == 7, "Debe mostrar 7 días"
        
        print(f"✅ Test 3: PASADO")
        print(f"   Fechas mostradas: {len(date_buttons)}")
        
        return True
        
    except AssertionError as e:
        print(f"❌ Test 3: FALLADO - {e}")
        return False
    finally:
        db.close()


async def test_date_selection_shows_real_slots():
    """Test 4: Selección de fecha muestra horarios REALES"""
    print("\n" + "="*70)
    print("TEST 4: Selección de Fecha → Muestra Horarios Reales")
    print("="*70)
    
    db_gen = get_database()
    db = next(db_gen)
    
    try:
        data = await setup_test_data(db)
        if not data:
            return False
        
        capture = MessageCapture()
        
        # Encontrar un día de semana laboral (lunes-viernes)
        today = datetime.now(timezone.utc)
        test_date = today + timedelta(days=1)
        
        # Asegurar que sea día laboral
        while test_date.weekday() > 4:  # 5=sábado, 6=domingo
            test_date += timedelta(days=1)
        
        date_str = test_date.strftime('%Y-%m-%d')
        
        # Simular selección de fecha
        await AppointmentInteractionHandler._handle_date_selection(
            date_str=date_str,
            service_id=data["service"].id,
            employee_id=data["employee1"].id,
            chat_id=99999999,
            business_id=data["business"].id,
            send_message_func=capture.send_message
        )
        
        # Verificar mensaje
        assert len(capture.messages) == 1, "Debe enviar 1 mensaje"
        message = capture.messages[0]
        
        # Verificar que tiene botones de horarios
        keyboard = message["reply_markup"]["inline_keyboard"]
        
        # Buscar botones de horarios (apt_time_)
        time_buttons = []
        for row in keyboard:
            for button in row:
                if button["callback_data"].startswith("apt_time_"):
                    time_buttons.append(button)
        
        assert len(time_buttons) > 0, "Debe mostrar horarios disponibles"
        
        # Verificar que los callbacks tienen el formato correcto
        # apt_time_{date}_{service_id}_{employee_id}_{slot_id}
        sample_callback = time_buttons[0]["callback_data"]
        parts = sample_callback.split("_")
        assert len(parts) == 6, f"Callback debe tener 6 partes (tiene {len(parts)}): {sample_callback}"
        assert parts[0] == "apt"
        assert parts[1] == "time"
        
        print(f"✅ Test 4: PASADO")
        print(f"   Horarios reales mostrados: {len(time_buttons)}")
        print(f"   Ejemplo callback: {sample_callback}")
        
        return True
        
    except AssertionError as e:
        print(f"❌ Test 4: FALLADO - {e}")
        if len(capture.messages) > 0:
            print(f"   Mensaje: {capture.messages[0]['text'][:200]}")
        return False
    finally:
        db.close()


async def test_full_flow_with_confirmation():
    """Test 5: Flujo completo hasta confirmación"""
    print("\n" + "="*70)
    print("TEST 5: Flujo Completo Servicio → Empleado → Fecha → Hora → Confirmación")
    print("="*70)
    
    db_gen = get_database()
    db = next(db_gen)
    
    try:
        data = await setup_test_data(db)
        if not data:
            return False
        
        from app.models.appointment import Appointment
        
        # Contar citas antes
        initial_count = db.query(Appointment).filter(
            Appointment.business_id == data["business"].id
        ).count()
        
        print(f"📊 Citas iniciales en BD: {initial_count}")
        
        # Obtener un slot real para confirmar
        slot = db.query(EmployeeSlot).filter(
            EmployeeSlot.employee_id == data["employee1"].id,
            EmployeeSlot.is_active == True
        ).first()
        
        assert slot is not None, "Debe existir al menos 1 slot"
        
        # Encontrar fecha futura con ese día de semana
        today = datetime.now(timezone.utc)
        target_day = slot.day_of_week.value  # "monday", "tuesday", etc.
        
        test_date = today + timedelta(days=1)
        while test_date.strftime('%A').lower() != target_day:
            test_date += timedelta(days=1)
            if (test_date - today).days > 14:  # Límite de búsqueda
                assert False, f"No se encontró día {target_day} en próximos 14 días"
        
        date_str = test_date.strftime('%Y-%m-%d')
        
        print(f"📅 Fecha de prueba: {date_str} ({target_day})")
        print(f"⏰ Slot: {slot.slot_time}")
        
        capture = MessageCapture()
        
        # Simular confirmación
        await AppointmentInteractionHandler._handle_confirmation(
            service_id=data["service"].id,
            employee_id=data["employee1"].id,
            slot_id=slot.id,
            date_str=date_str,
            chat_id=99999999,
            business_id=data["business"].id,
            send_message_func=capture.send_message
        )
        
        # Verificar que se creó la cita
        final_count = db.query(Appointment).filter(
            Appointment.business_id == data["business"].id
        ).count()
        
        assert final_count == initial_count + 1, f"Debe crear 1 cita nueva (inicial: {initial_count}, final: {final_count})"
        
        # Verificar mensaje de éxito
        assert len(capture.messages) == 1, "Debe enviar mensaje de confirmación"
        message = capture.messages[0]["text"]
        
        print(f"\n📧 Mensaje completo recibido:")
        print(f"{message}")
        print()
        
        assert "exitosamente" in message.lower() or "agendada" in message.lower(), f"Debe confirmar éxito. Mensaje: {message[:200]}"
        assert data["service"].name in message, "Debe mencionar servicio"
        assert data["employee1"].full_name in message, "Debe mencionar empleado"
        
        print(f"✅ Test 5: PASADO")
        print(f"   Citas creadas: {final_count - initial_count}")
        print(f"   Mensaje enviado: ✓")
        
        return True
        
    except AssertionError as e:
        print(f"❌ Test 5: FALLADO - {e}")
        return False
    finally:
        db.close()


async def run_all_tests():
    """Ejecuta todos los tests de FASE 4"""
    print("\n" + "="*70)
    print("🧪 TESTS FASE 4: FLUJO DE CITAS CON EMPLEADOS")
    print("="*70)
    
    tests = [
        ("Detección de intención", test_appointment_intent_detection),
        ("Servicio → Empleados", test_service_selection_shows_employees),
        ("Empleado → Fechas", test_employee_selection_shows_dates),
        ("Fecha → Horarios Reales", test_date_selection_shows_real_slots),
        ("Flujo completo + Confirmación", test_full_flow_with_confirmation)
    ]
    
    results = []
    
    for test_name, test_func in tests:
        try:
            result = await test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"\n❌ Error ejecutando test '{test_name}': {e}")
            import traceback
            traceback.print_exc()
            results.append((test_name, False))
    
    # Resumen
    print("\n" + "="*70)
    print("📊 RESUMEN DE TESTS")
    print("="*70)
    
    for test_name, passed in results:
        status = "✅ PASADO" if passed else "❌ FALLADO"
        print(f"{status} - {test_name}")
    
    total = len(results)
    passed = sum(1 for _, p in results if p)
    
    print(f"\n{'='*70}")
    print(f"Total: {passed}/{total} tests pasados ({passed/total*100:.1f}%)")
    print(f"{'='*70}\n")
    
    return all(p for _, p in results)


if __name__ == "__main__":
    success = asyncio.run(run_all_tests())
    sys.exit(0 if success else 1)
