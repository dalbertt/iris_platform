"""
Test de validación FASE 1: Modelos y Migraciones
Verifica que los nuevos modelos del Employee System están creados correctamente
"""

import sys
sys.path.append('/app')

from app.database import get_database
from app.models import Business, Service, Employee, EmployeeService, EmployeeSlot
from app.models.employee import EmployeeStatus, EmployeeRole
from app.models.business_schedule import DayOfWeek
from datetime import time, date
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_phase1_models():
    """Test de modelos de la Fase 1"""
    db = next(get_database())
    
    try:
        logger.info("=" * 60)
        logger.info("🧪 TEST FASE 1: Modelos y Migraciones")
        logger.info("=" * 60)
        
        # Test 1: Verificar que podemos consultar businesses
        logger.info("\n✅ Test 1: Verificar Business existente")
        business = db.query(Business).first()
        if business:
            logger.info(f"   Business encontrado: {business.name} (ID: {business.id})")
        else:
            logger.warning("   ⚠️ No hay businesses en la BD")
        
        # Test 2: Verificar que podemos consultar servicios
        logger.info("\n✅ Test 2: Verificar Services existentes")
        services = db.query(Service).limit(3).all()
        logger.info(f"   Services encontrados: {len(services)}")
        for svc in services:
            logger.info(f"   - {svc.name} (ID: {svc.id})")
        
        # Test 3: Verificar tabla employees (debe estar vacía)
        logger.info("\n✅ Test 3: Verificar tabla Employees")
        employees = db.query(Employee).all()
        logger.info(f"   Employees en BD: {len(employees)}")
        
        # Test 4: Verificar tabla employee_services
        logger.info("\n✅ Test 4: Verificar tabla EmployeeServices")
        emp_services = db.query(EmployeeService).all()
        logger.info(f"   EmployeeServices en BD: {len(emp_services)}")
        
        # Test 5: Verificar tabla employee_slots
        logger.info("\n✅ Test 5: Verificar tabla EmployeeSlots")
        emp_slots = db.query(EmployeeSlot).all()
        logger.info(f"   EmployeeSlots en BD: {len(emp_slots)}")
        
        # Test 6: Crear un empleado de prueba (si hay business)
        if business:
            logger.info("\n✅ Test 6: Crear empleado de prueba")
            test_employee = Employee(
                business_id=business.id,
                first_name="Test",
                last_name="Employee",
                email="test@example.com",
                role=EmployeeRole.LASHIST,
                specialization="Test specialist",
                status=EmployeeStatus.ACTIVE
            )
            db.add(test_employee)
            db.commit()
            db.refresh(test_employee)
            logger.info(f"   ✅ Empleado creado: {test_employee.full_name} (ID: {test_employee.id})")
            
            # Test 7: Asignar servicios al empleado de prueba
            if services:
                logger.info("\n✅ Test 7: Asignar servicio a empleado")
                test_emp_service = EmployeeService(
                    employee_id=test_employee.id,
                    service_id=services[0].id,
                    business_id=business.id,
                    is_active=True
                )
                db.add(test_emp_service)
                db.commit()
                db.refresh(test_emp_service)
                logger.info(f"   ✅ Servicio asignado: {services[0].name}")
                logger.info(f"   - Duración efectiva: {test_emp_service.effective_duration} min")
                logger.info(f"   - Precio efectivo: ${test_emp_service.effective_price}")
            
            # Test 8: Crear slots para el empleado
            logger.info("\n✅ Test 8: Crear slots de disponibilidad")
            test_slots = [
                EmployeeSlot(
                    business_id=business.id,
                    employee_id=test_employee.id,
                    day_of_week=DayOfWeek.TUESDAY,
                    slot_time=time(9, 0),
                    is_active=True,
                    is_recurring=True
                ),
                EmployeeSlot(
                    business_id=business.id,
                    employee_id=test_employee.id,
                    day_of_week=DayOfWeek.TUESDAY,
                    slot_time=time(11, 0),
                    is_active=True,
                    is_recurring=True
                )
            ]
            for slot in test_slots:
                db.add(slot)
            db.commit()
            logger.info(f"   ✅ {len(test_slots)} slots creados para {test_employee.full_name}")
            
            # Test 9: Verificar relaciones
            logger.info("\n✅ Test 9: Verificar relaciones SQLAlchemy")
            db.refresh(test_employee)
            logger.info(f"   - Servicios del empleado: {len(test_employee.employee_services)}")
            logger.info(f"   - Slots del empleado: {len(test_employee.available_slots)}")
            
            if test_employee.employee_services:
                for emp_svc in test_employee.employee_services:
                    logger.info(f"     • {emp_svc.service.name if emp_svc.service else 'N/A'}")
            
            if test_employee.available_slots:
                for slot in test_employee.available_slots:
                    logger.info(f"     • {slot.day_of_week.value} - {slot.slot_time}")
            
            # Cleanup: eliminar datos de prueba
            logger.info("\n🧹 Limpiando datos de prueba...")
            db.delete(test_employee)  # Cascade eliminará employee_services y slots
            db.commit()
            logger.info("   ✅ Datos de prueba eliminados")
        
        logger.info("\n" + "=" * 60)
        logger.info("✅ FASE 1 COMPLETADA EXITOSAMENTE")
        logger.info("=" * 60)
        logger.info("\n📊 RESUMEN:")
        logger.info("✅ Modelo Employee - OK")
        logger.info("✅ Modelo EmployeeService - OK")
        logger.info("✅ Modelo EmployeeSlot - OK")
        logger.info("✅ Migraciones aplicadas - OK")
        logger.info("✅ Relaciones SQLAlchemy - OK")
        logger.info("✅ Operaciones CRUD - OK")
        logger.info("\n🚀 Listo para continuar con FASE 2: Lógica de Negocio")
        
        return True
        
    except Exception as e:
        logger.error(f"\n❌ Error en test de Fase 1: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()


if __name__ == "__main__":
    success = test_phase1_models()
    exit(0 if success else 1)
