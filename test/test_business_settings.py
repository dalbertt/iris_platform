"""
Script de prueba para el módulo de Configuración de Negocio
Verifica que el endpoint PUT /api/v1/businesses/{id} funciona correctamente
"""

import requests
import json

BASE_URL = "http://localhost:8000"
BUSINESS_ID = 1

def test_update_basic_info():
    """Prueba actualización de información básica"""
    print("\n🧪 Test 1: Actualización de información básica")
    
    url = f"{BASE_URL}/api/v1/businesses/{BUSINESS_ID}"
    data = {
        "name": "Mi Negocio Actualizado",
        "description": "Descripción actualizada desde la webapp",
        "phone": "+1234567890"
    }
    
    response = requests.put(url, json=data)
    print(f"Status: {response.status_code}")
    
    if response.status_code == 200:
        result = response.json()
        print(f"✅ Actualización exitosa: {result['name']}")
        return True
    else:
        print(f"❌ Error: {response.text}")
        return False

def test_update_telegram_config():
    """Prueba actualización de configuración de Telegram"""
    print("\n🧪 Test 2: Actualización de configuración de Telegram")
    
    url = f"{BASE_URL}/api/v1/businesses/{BUSINESS_ID}"
    data = {
        "telegram_bot_username": "@mi_bot_actualizado"
    }
    
    response = requests.put(url, json=data)
    print(f"Status: {response.status_code}")
    
    if response.status_code == 200:
        result = response.json()
        print(f"✅ Actualización exitosa: {result.get('telegram_bot_username', 'N/A')}")
        return True
    else:
        print(f"❌ Error: {response.text}")
        return False

def test_update_chatbot_config():
    """Prueba actualización de configuración de chatbot"""
    print("\n🧪 Test 3: Actualización de configuración de chatbot")
    
    url = f"{BASE_URL}/api/v1/businesses/{BUSINESS_ID}"
    data = {
        "chatbot_enabled": True,
        "welcome_message": "¡Hola! Bienvenido a nuestro servicio. ¿Cómo puedo ayudarte?",
        "manychat_enabled": True
    }
    
    response = requests.put(url, json=data)
    print(f"Status: {response.status_code}")
    
    if response.status_code == 200:
        result = response.json()
        print(f"✅ Chatbot habilitado: {result.get('chatbot_enabled', False)}")
        print(f"✅ Manychat habilitado: {result.get('manychat_enabled', False)}")
        return True
    else:
        print(f"❌ Error: {response.text}")
        return False

def test_update_notifications():
    """Prueba actualización de notificaciones"""
    print("\n🧪 Test 4: Actualización de notificaciones")
    
    url = f"{BASE_URL}/api/v1/businesses/{BUSINESS_ID}"
    data = {
        "sales_notification_enabled": True,
        "sales_notification_chat_id": "123456789",
        "auto_order_detection": True
    }
    
    response = requests.put(url, json=data)
    print(f"Status: {response.status_code}")
    
    if response.status_code == 200:
        result = response.json()
        print(f"✅ Notificaciones habilitadas: {result.get('sales_notification_enabled', False)}")
        print(f"✅ Chat ID: {result.get('sales_notification_chat_id', 'N/A')}")
        return True
    else:
        print(f"❌ Error: {response.text}")
        return False

def test_get_business():
    """Prueba obtener información del negocio"""
    print("\n🧪 Test 5: Obtener información del negocio")
    
    url = f"{BASE_URL}/api/v1/businesses/{BUSINESS_ID}"
    
    response = requests.get(url)
    print(f"Status: {response.status_code}")
    
    if response.status_code == 200:
        result = response.json()
        print(f"✅ Negocio obtenido: {result['name']}")
        print(f"   - Email: {result.get('email', 'N/A')}")
        print(f"   - Chatbot: {'✅' if result.get('chatbot_enabled') else '❌'}")
        print(f"   - Telegram Bot: {result.get('telegram_bot_username', 'N/A')}")
        return True
    else:
        print(f"❌ Error: {response.text}")
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("🚀 Pruebas del Módulo de Configuración de Negocio")
    print("=" * 60)
    
    tests = [
        test_get_business,
        test_update_basic_info,
        test_update_telegram_config,
        test_update_chatbot_config,
        test_update_notifications,
        test_get_business  # Verificar cambios finales
    ]
    
    results = []
    for test in tests:
        try:
            result = test()
            results.append(result)
        except Exception as e:
            print(f"❌ Error en test: {e}")
            results.append(False)
    
    print("\n" + "=" * 60)
    print(f"📊 Resultados: {sum(results)}/{len(results)} tests exitosos")
    print("=" * 60)
    
    if all(results):
        print("✅ ¡Todos los tests pasaron!")
    else:
        print("⚠️ Algunos tests fallaron. Revisa los logs arriba.")
