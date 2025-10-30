#!/usr/bin/env python3
"""
Test simple para el endpoint de bootstrap platform admin
Usar solo para testing de desarrollo
"""

import requests
import json
import os

# Configuración
API_URL = os.getenv("API_URL", "http://localhost:8000")
BOOTSTRAP_KEY = os.getenv("BOOTSTRAP_SECRET_KEY", "test_key_development_only")

def test_bootstrap_platform_admin():
    """Test del endpoint bootstrap platform admin"""
    
    url = f"{API_URL}/api/v1/auth/bootstrap/platform-admin"
    
    headers = {
        "X-Bootstrap-Key": BOOTSTRAP_KEY,
        "Content-Type": "application/json"
    }
    
    data = {
        "admin_email": "danielalbertotamayo@gmail.com",
        "admin_name": "Daniel Tamayo",
        "business_name": "Negocio de Prueba",
        "business_type": "SERVICE"
    }
    
    print("🚀 Testing bootstrap platform admin endpoint...")
    print(f"URL: {url}")
    print(f"Data: {json.dumps(data, indent=2)}")
    
    try:
        response = requests.post(url, headers=headers, json=data, timeout=10)
        
        print(f"\n📊 Response Status: {response.status_code}")
        print(f"📋 Response Headers: {dict(response.headers)}")
        
        if response.headers.get('content-type', '').startswith('application/json'):
            result = response.json()
            print(f"📄 Response Body:")
            print(json.dumps(result, indent=2, ensure_ascii=False))
            
            if response.status_code == 200 and result.get('success'):
                print("\n✅ Bootstrap exitoso!")
                print("📝 Próximos pasos:")
                for step in result.get('next_steps', []):
                    print(f"   {step}")
            else:
                print(f"\n❌ Bootstrap falló: {result.get('detail', 'Error desconocido')}")
        else:
            print(f"📄 Response Body (text): {response.text}")
            
    except requests.exceptions.ConnectionError:
        print("❌ Error: No se puede conectar al servidor")
        print("   Asegúrate de que la aplicación esté corriendo en", API_URL)
    except requests.exceptions.Timeout:
        print("❌ Error: Timeout de conexión")
    except Exception as e:
        print(f"❌ Error inesperado: {str(e)}")

def test_bootstrap_errors():
    """Test de casos de error"""
    
    url = f"{API_URL}/api/v1/auth/bootstrap/platform-admin"
    
    print("\n🧪 Testing error cases...")
    
    # Test 1: Sin clave de bootstrap
    print("\n1. Testing without bootstrap key...")
    try:
        response = requests.post(url, json={"admin_email": "test@test.com"})
        print(f"   Status: {response.status_code} - {response.json().get('detail', '')}")
    except:
        print("   Error en request")
    
    # Test 2: Clave incorrecta
    print("\n2. Testing with wrong bootstrap key...")
    try:
        headers = {"X-Bootstrap-Key": "wrong_key", "Content-Type": "application/json"}
        response = requests.post(url, headers=headers, json={"admin_email": "test@test.com"})
        print(f"   Status: {response.status_code} - {response.json().get('detail', '')}")
    except:
        print("   Error en request")
    
    # Test 3: Email inválido
    print("\n3. Testing with invalid email...")
    try:
        headers = {"X-Bootstrap-Key": BOOTSTRAP_KEY, "Content-Type": "application/json"}
        data = {"admin_email": "invalid-email", "admin_name": "Test", "business_name": "Test"}
        response = requests.post(url, headers=headers, json=data)
        print(f"   Status: {response.status_code} - {response.json().get('detail', '')}")
    except:
        print("   Error en request")

if __name__ == "__main__":
    print("🔧 Bootstrap Platform Admin Tester")
    print("=" * 50)
    
    print(f"🌐 API URL: {API_URL}")
    print(f"🔑 Bootstrap Key: {BOOTSTRAP_KEY[:8]}..." if BOOTSTRAP_KEY else "🔑 Bootstrap Key: NOT SET")
    
    if not BOOTSTRAP_KEY or BOOTSTRAP_KEY == "test_key_development_only":
        print("\n⚠️  ADVERTENCIA: Usando clave de desarrollo")
        print("   Para producción, usar: export BOOTSTRAP_SECRET_KEY='tu_clave_secreta'")
    
    print("\n" + "=" * 50)
    
    # Variables de entorno requeridas
    print("\n📋 Variables de entorno requeridas:")
    print("   ALLOW_BOOTSTRAP=true")
    print(f"   BOOTSTRAP_SECRET_KEY={BOOTSTRAP_KEY}")
    
    print("\n" + "=" * 50)
    
    # Test principal
    test_bootstrap_platform_admin()
    
    # Test de errores
    test_bootstrap_errors()
    
    print("\n🏁 Tests completados")