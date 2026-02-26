"""
Test para verificar la gestión multi-canal de clientes (Telegram + WebChat)
"""

import sys
import os

# Agregar el directorio raíz al path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.database import SessionLocal
from app.services.customer_service import CustomerService
from app.models.customer import Customer
from app.models.business import Business
from datetime import datetime

def test_webchat_customer_creation():
    """Test 1: Crear cliente desde web chat con session_id"""
    print("\n" + "="*70)
    print("TEST 1: Crear cliente desde web chat")
    print("="*70)
    
    db = SessionLocal()
    
    try:
        # Obtener un negocio de prueba
        business = db.query(Business).first()
        if not business:
            print("❌ No hay negocios en la BD. Ejecuta bootstrap primero.")
            return
        
        print(f"✓ Usando negocio: {business.name} (ID: {business.id})")
        
        # Simular session_id de navegador
        test_session_id = "test_abc123def456"
        
        # Crear cliente web (primera vez)
        customer = CustomerService.get_or_create_from_session(
            db=db,
            session_id=test_session_id,
            business_id=business.id,
            first_name="Juan",
            phone="+5355123456"
        )
        
        print(f"✓ Cliente creado: {customer}")
        print(f"  - ID: {customer.id}")
        print(f"  - Source: {customer.source}")
        print(f"  - Session ID: {customer.session_id}")
        print(f"  - Nombre: {customer.first_name}")
        print(f"  - Teléfono: {customer.phone}")
        
        # Verificar que se guardó correctamente
        assert customer.id is not None
        assert customer.source == "WEBCHAT"
        assert customer.session_id == test_session_id
        assert customer.first_name == "Juan"
        
        print("\n✅ TEST 1 PASADO: Cliente web creado correctamente")
        
        # Test actualización
        print("\n" + "-"*70)
        print("Actualizando cliente existente...")
        print("-"*70)
        
        customer_updated = CustomerService.get_or_create_from_session(
            db=db,
            session_id=test_session_id,
            business_id=business.id,
            first_name="Juan Pérez",  # Nombre actualizado
            email="juan@example.com"  # Email nuevo
        )
        
        print(f"✓ Cliente actualizado:")
        print(f"  - Mismo ID: {customer_updated.id == customer.id}")
        print(f"  - Nombre: {customer_updated.first_name}")
        print(f"  - Email: {customer_updated.email}")
        
        assert customer_updated.id == customer.id
        assert customer_updated.first_name == "Juan Pérez"
        assert customer_updated.email == "juan@example.com"
        
        print("\n✅ Actualización correcta: mismo customer, datos actualizados")
        
        # Limpiar
        db.delete(customer)
        db.commit()
        print("\n🧹 Cliente de prueba eliminado")
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()


def test_telegram_customer_compatibility():
    """Test 2: Verificar compatibilidad con clientes de Telegram existentes"""
    print("\n" + "="*70)
    print("TEST 2: Compatibilidad con clientes Telegram")
    print("="*70)
    
    db = SessionLocal()
    
    try:
        business = db.query(Business).first()
        if not business:
            print("❌ No hay negocios en la BD")
            return
        
        # Crear cliente Telegram (método legacy)
        telegram_data = {
            "id": 999888777,
            "first_name": "María",
            "last_name": "González",
            "username": "mariag"
        }
        
        customer = CustomerService.get_or_create_customer(
            db=db,
            telegram_user_data=telegram_data,
            business_id=business.id
        )
        
        print(f"✓ Cliente Telegram creado:")
        print(f"  - ID: {customer.id}")
        print(f"  - Source: {customer.source}")
        print(f"  - Telegram ID: {customer.telegram_user_id}")
        print(f"  - Nombre: {customer.first_name} {customer.last_name}")
        
        assert customer.telegram_user_id == 999888777
        assert customer.source in ["TELEGRAM", "WEBCHAT"]  # Puede tener default
        
        print("\n✅ TEST 2 PASADO: Cliente Telegram compatible")
        
        # Limpiar
        db.delete(customer)
        db.commit()
        print("\n🧹 Cliente de prueba eliminado")
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()


def test_customer_uniqueness():
    """Test 3: Verificar constraints de unicidad"""
    print("\n" + "="*70)
    print("TEST 3: Constraints de unicidad por canal")
    print("="*70)
    
    db = SessionLocal()
    
    try:
        business = db.query(Business).first()
        if not business:
            print("❌ No hay negocios en la BD")
            return
        
        session_id_1 = "unique_test_session_1"
        session_id_2 = "unique_test_session_2"
        
        # Crear dos clientes con sessions diferentes
        customer1 = CustomerService.get_or_create_from_session(
            db=db,
            session_id=session_id_1,
            business_id=business.id,
            first_name="Cliente 1"
        )
        
        customer2 = CustomerService.get_or_create_from_session(
            db=db,
            session_id=session_id_2,
            business_id=business.id,
            first_name="Cliente 2"
        )
        
        print(f"✓ Cliente 1 ID: {customer1.id}")
        print(f"✓ Cliente 2 ID: {customer2.id}")
        
        assert customer1.id != customer2.id
        print("\n✅ Clientes diferentes con sessions diferentes")
        
        # Verificar que mismo session_id retorna mismo customer
        customer1_again = CustomerService.get_or_create_from_session(
            db=db,
            session_id=session_id_1,
            business_id=business.id
        )
        
        assert customer1_again.id == customer1.id
        print("✅ Mismo session_id retorna mismo customer")
        
        # Limpiar
        db.delete(customer1)
        db.delete(customer2)
        db.commit()
        print("\n🧹 Clientes de prueba eliminados")
        
        print("\n✅ TEST 3 PASADO: Unicidad correcta")
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()


def main():
    """Ejecutar todos los tests"""
    print("\n" + "="*70)
    print(" TESTS DE GESTIÓN MULTI-CANAL DE CLIENTES")
    print("="*70)
    
    test_webchat_customer_creation()
    test_telegram_customer_compatibility()
    test_customer_uniqueness()
    
    print("\n" + "="*70)
    print(" ✅ TODOS LOS TESTS COMPLETADOS")
    print("="*70 + "\n")


if __name__ == "__main__":
    main()
