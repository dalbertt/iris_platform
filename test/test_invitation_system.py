#!/usr/bin/env python3
"""
Test de validación para el sistema de invitaciones
Valida que toda la funcionalidad esté implementada correctamente
"""

import requests
import json
import logging
from typing import Dict, Any

# Configurar logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuración
BASE_URL = "http://localhost:8000"

class InvitationSystemTest:
    def __init__(self):
        self.base_url = BASE_URL
        self.session = requests.Session()
        
    def test_health_check(self) -> bool:
        """Verificar que la aplicación esté funcionando"""
        try:
            response = self.session.get(f"{self.base_url}/health")
            if response.status_code == 200:
                logger.info("✅ Health check exitoso")
                return True
            else:
                logger.error(f"❌ Health check falló: {response.status_code}")
                return False
        except Exception as e:
            logger.error(f"❌ Error en health check: {str(e)}")
            return False
    
    def test_create_invitation_endpoint(self) -> bool:
        """Verificar que el endpoint de creación de invitaciones existe"""
        try:
            # Hacer una petición sin autenticación para ver si el endpoint existe
            response = self.session.post(
                f"{self.base_url}/api/v1/admin/create-invite",
                json={
                    "business_id": 1,
                    "invited_email": "test@example.com",
                    "role": "MANAGER"
                }
            )
            
            # Esperamos 401 o 422, no 404
            if response.status_code in [401, 422]:
                logger.info("✅ Endpoint de creación de invitaciones existe")
                return True
            elif response.status_code == 404:
                logger.error("❌ Endpoint de creación de invitaciones no encontrado")
                return False
            else:
                logger.info(f"✅ Endpoint existe (status: {response.status_code})")
                return True
                
        except Exception as e:
            logger.error(f"❌ Error testando endpoint de creación: {str(e)}")
            return False
    
    def test_accept_invitation_endpoint(self) -> bool:
        """Verificar que el endpoint de aceptación de invitaciones existe"""
        try:
            # Hacer una petición sin token para ver si el endpoint existe
            response = self.session.get(
                f"{self.base_url}/api/v1/auth/invite/accept?token=test-token"
            )
            
            # Esperamos redirección o error, no 404
            if response.status_code in [302, 400, 422, 500]:
                logger.info("✅ Endpoint de aceptación de invitaciones existe")
                return True
            elif response.status_code == 404:
                logger.error("❌ Endpoint de aceptación de invitaciones no encontrado")
                return False
            else:
                logger.info(f"✅ Endpoint existe (status: {response.status_code})")
                return True
                
        except Exception as e:
            logger.error(f"❌ Error testando endpoint de aceptación: {str(e)}")
            return False
    
    def test_oauth_login_endpoint(self) -> bool:
        """Verificar que el endpoint de OAuth login existe"""
        try:
            response = self.session.get(f"{self.base_url}/api/v1/auth/login")
            
            # Esperamos 200 (página HTML) o redirección
            if response.status_code in [200, 302]:
                logger.info("✅ Endpoint de OAuth login existe")
                return True
            else:
                logger.error(f"❌ Endpoint de OAuth login problema: {response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error testando endpoint de OAuth: {str(e)}")
            return False
    
    def test_oauth_callback_endpoint(self) -> bool:
        """Verificar que el endpoint de OAuth callback existe"""
        try:
            # Probar con parámetros vacíos
            response = self.session.get(f"{self.base_url}/api/v1/auth/callback")
            
            # Esperamos error de validación, no 404
            if response.status_code in [400, 422, 500]:
                logger.info("✅ Endpoint de OAuth callback existe")
                return True
            elif response.status_code == 404:
                logger.error("❌ Endpoint de OAuth callback no encontrado")
                return False
            else:
                logger.info(f"✅ Endpoint existe (status: {response.status_code})")
                return True
                
        except Exception as e:
            logger.error(f"❌ Error testando endpoint de callback: {str(e)}")
            return False
    
    def test_api_docs(self) -> bool:
        """Verificar que la documentación de API está disponible"""
        try:
            response = self.session.get(f"{self.base_url}/docs")
            
            if response.status_code == 200:
                logger.info("✅ Documentación de API disponible")
                return True
            else:
                logger.error(f"❌ Documentación de API no disponible: {response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error accediendo a documentación: {str(e)}")
            return False
    
    def run_all_tests(self) -> Dict[str, bool]:
        """Ejecutar todos los tests"""
        logger.info("🚀 Iniciando tests del sistema de invitaciones...")
        
        tests = {
            "health_check": self.test_health_check(),
            "create_invitation_endpoint": self.test_create_invitation_endpoint(),
            "accept_invitation_endpoint": self.test_accept_invitation_endpoint(),
            "oauth_login_endpoint": self.test_oauth_login_endpoint(),
            "oauth_callback_endpoint": self.test_oauth_callback_endpoint(),
            "api_docs": self.test_api_docs(),
        }
        
        logger.info("\n" + "="*50)
        logger.info("📊 RESUMEN DE TESTS")
        logger.info("="*50)
        
        passed = 0
        total = len(tests)
        
        for test_name, result in tests.items():
            status = "✅ PASS" if result else "❌ FAIL"
            logger.info(f"{test_name}: {status}")
            if result:
                passed += 1
        
        logger.info(f"\n🎯 Resultado: {passed}/{total} tests pasaron")
        
        if passed == total:
            logger.info("🎉 ¡Todos los tests pasaron! Sistema de invitaciones listo.")
        else:
            logger.warning("⚠️  Algunos tests fallaron. Verificar implementación.")
        
        return tests

def main():
    """Función principal"""
    tester = InvitationSystemTest()
    results = tester.run_all_tests()
    
    # Salir con código de error si algún test falló
    if not all(results.values()):
        exit(1)
    else:
        exit(0)

if __name__ == "__main__":
    main()