"""
Test de asignación automática de empleados a citas
Valida que el sistema puede asignar empleados automáticamente cuando no se especifica
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from datetime import datetime, timedelta, timezone
from app.database import SessionLocal
from app.services.appointment_service import AppointmentManagementService
from app.schemas.appointment import AppointmentCreate


def test_auto_assign_employee():
    """
    Test completo de asignación automática de empleado.
    
    Escenario:
    1. Crear cita SIN especificar employee_id
    2. Sistema debe asignar automáticamente el mejor empleado disponible
    3. Validar que la cita se crea correctamente
    """
    
    db = SessionLocal()
    
    try:
        # Datos de prueba (ajusta según tu BD)
        business_id = 1
        service_id = 14  # Asegúrate que este servicio tiene empleados asignados
        user_id = 1
        
        # Fecha/hora futura (mañana a las 9:00) CON TIMEZONE
        tomorrow = datetime.now(timezone.utc) + timedelta(days=3)
        appointment_datetime = tomorrow.replace(hour=9, minute=0, second=0, microsecond=0)
        
        print(f"\n{'='*60}")
        print(f"TEST: Asignación Automática de Empleado")
        print(f"{'='*60}")
        print(f"Negocio: {business_id}")
        print(f"Servicio: {service_id}")
        print(f"Usuario: {user_id}")
        print(f"Fecha/Hora: {appointment_datetime.strftime('%Y-%m-%d %H:%M')}")
        print(f"Employee ID especificado: None (asignación automática)")
        print(f"{'='*60}\n")
        
        # Crear cita SIN employee_id
        appointment_data = AppointmentCreate(
            business_id=business_id,
            service_id=service_id,
            user_id=user_id,
            employee_id=None,  # 🆕 NO especificar empleado
            appointment_datetime=appointment_datetime,
            client_name="Cliente Test Auto-Assign",
            client_phone="+1234567890",
            client_email="test@example.com",
            notes="Prueba de asignación automática"
        )
        
        # Intentar crear la cita
        appointment = AppointmentManagementService.create_appointment(appointment_data, db)
        
        print(f"✅ CITA CREADA EXITOSAMENTE")
        print(f"{'='*60}")
        print(f"ID Cita: {appointment.id}")
        print(f"Empleado Asignado: {appointment.employee.full_name if appointment.employee else 'N/A'}")
        print(f"Employee ID: {appointment.employee_id}")
        print(f"Slot ID: {appointment.employee_slot_id}")
        print(f"Servicio: {appointment.service.name if appointment.service else 'N/A'}")
        print(f"Duración: {appointment.duration_minutes} minutos")
        print(f"Estado: {appointment.status.value}")
        print(f"{'='*60}\n")
        
        # Validaciones
        assert appointment.employee_id is not None, "❌ ERROR: No se asignó empleado"
        assert appointment.employee_slot_id is not None, "❌ ERROR: No se asignó slot"
        assert appointment.employee is not None, "❌ ERROR: Relación de empleado no cargada"
        
        print("✅ Todas las validaciones pasaron")
        print(f"✅ El sistema asignó automáticamente a: {appointment.employee.full_name}")
        
        # Limpiar - eliminar cita de prueba
        db.delete(appointment)
        db.commit()
        print(f"\n🧹 Cita de prueba eliminada")
        
    except ValueError as e:
        print(f"\n❌ ERROR DE VALIDACIÓN: {str(e)}")
        print(f"\nPosibles causas:")
        print(f"  - No hay empleados configurados para el servicio {service_id}")
        print(f"  - No hay slots disponibles para la fecha/hora solicitada")
        print(f"  - Todos los empleados están ocupados en ese horario")
        
    except Exception as e:
        print(f"\n❌ ERROR INESPERADO: {type(e).__name__}: {str(e)}")
        import traceback
        traceback.print_exc()
        
    finally:
        db.close()


if __name__ == "__main__":
    test_auto_assign_employee()
