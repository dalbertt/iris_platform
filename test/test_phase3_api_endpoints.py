"""
Test FASE 3: API REST Endpoints
Valida todos los endpoints CRUD para Employee, EmployeeService, EmployeeSlot
"""

import sys
import os
sys.path.append('/app')

import requests
from datetime import datetime, date, time
import json
import logging
import random

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BASE_URL = "http://localhost:8000/api/v1"

# Timestamp único para evitar colisiones
UNIQUE_ID = int(datetime.now().timestamp())

# IDs para testing (se crearán dinámicamente)
test_data = {
    "business_id": 1,  # Asumimos que existe
    "service_id": None,
    "employee_id": None,
    "employee_service_id": None,
    "slot_id": None
}


def test_create_employee():
    """Test: POST /employees/ - Crear empleado"""
    logger.info("\n✅ Test 1: Crear empleado")
    
    payload = {
        "business_id": test_data["business_id"],
        "first_name": "Test",
        "last_name": f"Employee API {UNIQUE_ID}",
        "email": f"test.api.{UNIQUE_ID}@example.com",
        "phone": f"+569{random.randint(10000000, 99999999)}",
        "role": "lashist",
        "specialization": "Especialista en extensiones",
        "buffer_time_minutes": 10
    }
    
    response = requests.post(f"{BASE_URL}/employees/", json=payload)
    
    logger.info(f"   Status Code: {response.status_code}")
    
    if response.status_code == 201:
        data = response.json()
        test_data["employee_id"] = data["id"]
        logger.info(f"   ✅ Empleado creado: {data['first_name']} {data['last_name']} (ID: {data['id']})")
        logger.info(f"   ✅ Full name: {data['full_name']}")
        logger.info(f"   ✅ Status: {data['status']}")
        return True
    else:
        logger.error(f"   ❌ Error: {response.text}")
        return False


def test_get_employee():
    """Test: GET /employees/{id} - Obtener empleado"""
    logger.info("\n✅ Test 2: Obtener empleado")
    
    employee_id = test_data["employee_id"]
    response = requests.get(f"{BASE_URL}/employees/{employee_id}")
    
    logger.info(f"   Status Code: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        logger.info(f"   ✅ Empleado obtenido: {data['full_name']}")
        logger.info(f"   ✅ Email: {data['email']}")
        logger.info(f"   ✅ Role: {data['role']}")
        return True
    else:
        logger.error(f"   ❌ Error: {response.text}")
        return False


def test_list_employees():
    """Test: GET /employees/ - Listar empleados"""
    logger.info("\n✅ Test 3: Listar empleados")
    
    params = {"business_id": test_data["business_id"]}
    response = requests.get(f"{BASE_URL}/employees/", params=params)
    
    logger.info(f"   Status Code: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        logger.info(f"   ✅ Total de empleados: {data['total']}")
        logger.info(f"   ✅ Empleados en página: {len(data['employees'])}")
        for emp in data['employees']:
            logger.info(f"      - {emp['full_name']} ({emp['role']})")
        return True
    else:
        logger.error(f"   ❌ Error: {response.text}")
        return False


def test_create_employee_service():
    """Test: POST /employee-services/ - Asignar servicio a empleado"""
    logger.info("\n✅ Test 4: Asignar servicio a empleado")
    
    # Primero crear un servicio de prueba
    service_payload = {
        "name": f"Servicio Test API {UNIQUE_ID}",
        "description": "Servicio para testing de endpoints",
        "duration_minutes": 60,
        "price": 50.0,
        "category": "BEAUTY",
        "business_id": test_data["business_id"]
    }
    
    service_response = requests.post(f"{BASE_URL}/services/", json=service_payload)
    
    if service_response.status_code == 201:
        service_data = service_response.json()
        test_data["service_id"] = service_data["id"]
        logger.info(f"   ✅ Servicio creado: {service_data['name']} (ID: {service_data['id']})")
    else:
        logger.error(f"   ❌ Error creando servicio: {service_response.text}")
        return False
    
    # Asignar servicio a empleado
    payload = {
        "employee_id": test_data["employee_id"],
        "service_id": test_data["service_id"],
        "business_id": test_data["business_id"],
        "duration_override": 55,
        "expertise_level": "expert",
        "priority": 10
    }
    
    response = requests.post(f"{BASE_URL}/employee-services/", json=payload)
    
    logger.info(f"   Status Code: {response.status_code}")
    
    if response.status_code == 201:
        data = response.json()
        test_data["employee_service_id"] = data["id"]
        logger.info(f"   ✅ Servicio asignado (ID: {data['id']})")
        logger.info(f"   ✅ Duración efectiva: {data['effective_duration']} min")
        logger.info(f"   ✅ Precio efectivo: ${data['effective_price']}")
        return True
    else:
        logger.error(f"   ❌ Error: {response.text}")
        return False


def test_get_services_by_employee():
    """Test: GET /employee-services/employee/{id}/services"""
    logger.info("\n✅ Test 5: Obtener servicios de un empleado")
    
    params = {"business_id": test_data["business_id"]}
    response = requests.get(
        f"{BASE_URL}/employee-services/employee/{test_data['employee_id']}/services",
        params=params
    )
    
    logger.info(f"   Status Code: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        logger.info(f"   ✅ Servicios del empleado: {len(data)}")
        for svc in data:
            logger.info(f"      - Servicio ID: {svc['service_id']}, Duración: {svc['effective_duration']} min")
        return True
    else:
        logger.error(f"   ❌ Error: {response.text}")
        return False


def test_create_employee_slot():
    """Test: POST /employee-slots/ - Crear slot de disponibilidad"""
    logger.info("\n✅ Test 6: Crear slot de disponibilidad")
    
    payload = {
        "business_id": test_data["business_id"],
        "employee_id": test_data["employee_id"],
        "day_of_week": "monday",
        "slot_time": "09:00:00",
        "is_recurring": True
    }
    
    response = requests.post(f"{BASE_URL}/employee-slots/", json=payload)
    
    logger.info(f"   Status Code: {response.status_code}")
    
    if response.status_code == 201:
        data = response.json()
        test_data["slot_id"] = data["id"]
        logger.info(f"   ✅ Slot creado (ID: {data['id']})")
        logger.info(f"   ✅ Día: {data['day_of_week']}, Hora: {data['slot_time']}")
        logger.info(f"   ✅ Activo: {data['is_active']}")
        return True
    else:
        logger.error(f"   ❌ Error: {response.text}")
        return False


def test_create_bulk_slots():
    """Test: POST /employee-slots/bulk - Crear múltiples slots"""
    logger.info("\n✅ Test 7: Crear slots en lote")
    
    payload = {
        "business_id": test_data["business_id"],
        "employee_id": test_data["employee_id"],
        "slots": [
            {"day_of_week": "monday", "slot_time": "11:00:00"},
            {"day_of_week": "monday", "slot_time": "15:00:00"},
            {"day_of_week": "tuesday", "slot_time": "09:00:00"}
        ]
    }
    
    response = requests.post(f"{BASE_URL}/employee-slots/bulk", json=payload)
    
    logger.info(f"   Status Code: {response.status_code}")
    
    if response.status_code == 201:
        data = response.json()
        logger.info(f"   ✅ Slots creados: {len(data)}")
        for slot in data:
            logger.info(f"      - {slot['day_of_week']} a las {slot['slot_time']}")
        return True
    else:
        logger.error(f"   ❌ Error: {response.text}")
        return False


def test_get_employee_schedule():
    """Test: GET /employee-slots/employee/{id}/schedule"""
    logger.info("\n✅ Test 8: Obtener horario completo de empleado")
    
    params = {"business_id": test_data["business_id"]}
    response = requests.get(
        f"{BASE_URL}/employee-slots/employee/{test_data['employee_id']}/schedule",
        params=params
    )
    
    logger.info(f"   Status Code: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        logger.info(f"   ✅ Total de slots: {len(data)}")
        for slot in data:
            logger.info(f"      - {slot['day_of_week']} a las {slot['slot_time']}")
        return True
    else:
        logger.error(f"   ❌ Error: {response.text}")
        return False


def test_get_availability_by_employee():
    """Test: GET /appointments/availability-by-employee"""
    logger.info("\n✅ Test 9: Consultar disponibilidad por empleado")
    
    # Usar fecha próximo lunes
    from datetime import datetime, timedelta
    today = date.today()
    days_until_monday = (0 - today.weekday()) % 7
    if days_until_monday == 0:
        days_until_monday = 7
    target_date = today + timedelta(days=days_until_monday)
    
    params = {
        "business_id": test_data["business_id"],
        "service_id": test_data["service_id"],
        "date": target_date.isoformat()
    }
    
    response = requests.get(f"{BASE_URL}/appointments/availability-by-employee", params=params)
    
    logger.info(f"   Status Code: {response.status_code}")
    logger.info(f"   Consultando fecha: {target_date}")
    
    if response.status_code == 200:
        data = response.json()
        logger.info(f"   ✅ Servicio: {data['service_name']}")
        logger.info(f"   ✅ Empleados disponibles: {len(data['employees'])}")
        logger.info(f"   ✅ Total slots disponibles: {data['total_available_slots']}")
        
        for emp in data['employees']:
            logger.info(f"      👤 {emp['employee_name']} ({emp['employee_role']})")
            available = len([s for s in emp['available_slots'] if s['is_available']])
            logger.info(f"         Slots: {available}/{len(emp['available_slots'])} disponibles")
        return True
    else:
        logger.error(f"   ❌ Error: {response.text}")
        return False


def cleanup():
    """Limpiar datos de prueba"""
    logger.info("\n🧹 Limpiando datos de prueba...")
    
    # Eliminar slots
    if test_data["slot_id"]:
        requests.delete(f"{BASE_URL}/employee-slots/{test_data['slot_id']}")
    
    # Eliminar asignación
    if test_data["employee_service_id"]:
        requests.delete(f"{BASE_URL}/employee-services/{test_data['employee_service_id']}")
    
    # Eliminar servicio
    if test_data["service_id"]:
        requests.delete(f"{BASE_URL}/services/{test_data['service_id']}")
    
    # Eliminar empleado
    if test_data["employee_id"]:
        requests.delete(f"{BASE_URL}/employees/{test_data['employee_id']}")
    
    logger.info("   ✅ Datos de prueba eliminados")


if __name__ == "__main__":
    logger.info("=" * 60)
    logger.info("🧪 TEST FASE 3: API REST Endpoints")
    logger.info("=" * 60)
    
    try:
        tests = [
            test_create_employee,
            test_get_employee,
            test_list_employees,
            test_create_employee_service,
            test_get_services_by_employee,
            test_create_employee_slot,
            test_create_bulk_slots,
            test_get_employee_schedule,
            test_get_availability_by_employee
        ]
        
        passed = 0
        failed = 0
        
        for test in tests:
            try:
                if test():
                    passed += 1
                else:
                    failed += 1
            except Exception as e:
                logger.error(f"   ❌ Excepción en test: {e}")
                failed += 1
        
        cleanup()
        
        logger.info("\n" + "=" * 60)
        logger.info("✅ FASE 3 COMPLETADA")
        logger.info("=" * 60)
        logger.info(f"\n📊 RESUMEN:")
        logger.info(f"✅ Tests pasados: {passed}/{len(tests)}")
        logger.info(f"❌ Tests fallidos: {failed}/{len(tests)}")
        logger.info(f"📈 Tasa de éxito: {(passed/len(tests)*100):.1f}%")
        
        if failed == 0:
            logger.info("\n🎉 TODOS LOS TESTS PASARON")
            logger.info("\n🚀 Listo para continuar con FASE 4: WebApp UI")
        else:
            logger.warning(f"\n⚠️  {failed} tests fallaron - Revisar errores")
            
    except Exception as e:
        logger.error(f"\n❌ Error en testing: {e}")
        import traceback
        traceback.print_exc()
        cleanup()
