# Script de validación para el módulo de Configuración de Negocio
# Verifica que todos los componentes estén correctamente implementados

import os
import sys

# Colores para output
GREEN = '\033[92m'
RED = '\033[91m'
BLUE = '\033[94m'
RESET = '\033[0m'

def check_file_exists(filepath, description):
    """Verifica si un archivo existe"""
    if os.path.exists(filepath):
        print(f"{GREEN}✓{RESET} {description}: {filepath}")
        return True
    else:
        print(f"{RED}✗{RESET} {description}: {filepath}")
        return False

def check_string_in_file(filepath, search_string, description):
    """Verifica si un string existe en un archivo"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
            if search_string in content:
                print(f"{GREEN}✓{RESET} {description}")
                return True
            else:
                print(f"{RED}✗{RESET} {description}")
                return False
    except Exception as e:
        print(f"{RED}✗{RESET} Error leyendo {filepath}: {e}")
        return False

print(f"\n{BLUE}{'='*60}{RESET}")
print(f"{BLUE}Validación del Módulo de Configuración de Negocio{RESET}")
print(f"{BLUE}{'='*60}{RESET}\n")

# Contador de tests
passed = 0
total = 0

# Test 1: Verificar que existe el directorio business
total += 1
if check_file_exists("app/templates/business", "Directorio de templates business"):
    passed += 1

# Test 2: Verificar que existe el template settings.html
total += 1
if check_file_exists("app/templates/business/settings.html", "Template settings.html"):
    passed += 1

# Test 3: Verificar que el template tiene los 4 tabs
total += 1
if check_string_in_file(
    "app/templates/business/settings.html",
    'data-tab="basic"',
    "Tab de Información Básica implementado"
):
    passed += 1

total += 1
if check_string_in_file(
    "app/templates/business/settings.html",
    'data-tab="telegram"',
    "Tab de Telegram implementado"
):
    passed += 1

total += 1
if check_string_in_file(
    "app/templates/business/settings.html",
    'data-tab="chatbot"',
    "Tab de Chatbot implementado"
):
    passed += 1

total += 1
if check_string_in_file(
    "app/templates/business/settings.html",
    'data-tab="notifications"',
    "Tab de Notificaciones implementado"
):
    passed += 1

# Test 4: Verificar endpoint en webapp.py
total += 1
if check_string_in_file(
    "app/api/endpoints/webapp.py",
    "/webapp/business/settings/{business_id}",
    "Endpoint de configuración implementado"
):
    passed += 1

# Test 5: Verificar que usa autenticación
total += 1
if check_string_in_file(
    "app/api/endpoints/webapp.py",
    "BusinessAccessDep.admin_access_with_redirect()",
    "Autenticación y autorización implementada"
):
    passed += 1

# Test 6: Verificar que el enlace en index.html fue actualizado
total += 1
if check_string_in_file(
    "app/templates/webapp/index.html",
    "/webapp/business/settings/{{ business_id }}",
    "Enlace en index.html actualizado correctamente"
):
    passed += 1

# Test 7: Verificar que NO existe el enlace antiguo
total += 1
with open("app/templates/webapp/index.html", 'r', encoding='utf-8') as f:
    content = f.read()
    if "/api/v1/telegram/manage" not in content:
        print(f"{GREEN}✓{RESET} Enlace antiguo de Telegram removido")
        passed += 1
    else:
        print(f"{RED}✗{RESET} Enlace antiguo de Telegram aún existe")

# Test 8: Verificar schemas actualizados
total += 1
if check_string_in_file(
    "app/schemas/business.py",
    "sales_notification_enabled",
    "Schema BusinessUpdate tiene sales_notification_enabled"
):
    passed += 1

total += 1
if check_string_in_file(
    "app/schemas/business.py",
    "sales_notification_channel",
    "Schema BusinessUpdate tiene sales_notification_channel"
):
    passed += 1

total += 1
if check_string_in_file(
    "app/schemas/business.py",
    "auto_order_detection",
    "Schema BusinessUpdate tiene auto_order_detection"
):
    passed += 1

# Test 9: Verificar JavaScript de formularios
total += 1
if check_string_in_file(
    "app/templates/business/settings.html",
    "submitForm",
    "Función de submit de formularios implementada"
):
    passed += 1

total += 1
if check_string_in_file(
    "app/templates/business/settings.html",
    "showAlert",
    "Sistema de alertas implementado"
):
    passed += 1

# Resumen
print(f"\n{BLUE}{'='*60}{RESET}")
print(f"{BLUE}Resumen de Validación{RESET}")
print(f"{BLUE}{'='*60}{RESET}\n")

percentage = (passed / total) * 100
if percentage == 100:
    print(f"{GREEN}✅ TODOS LOS TESTS PASARON: {passed}/{total} ({percentage:.0f}%){RESET}\n")
elif percentage >= 80:
    print(f"{BLUE}⚠️  MAYORÍA DE TESTS PASARON: {passed}/{total} ({percentage:.0f}%){RESET}\n")
else:
    print(f"{RED}❌ VARIOS TESTS FALLARON: {passed}/{total} ({percentage:.0f}%){RESET}\n")

# Instrucciones adicionales
print(f"{BLUE}Próximos pasos:{RESET}")
print("1. Iniciar el servidor: docker-compose up")
print("2. Ir a la webapp: http://localhost:8000/webapp")
print("3. Seleccionar un negocio")
print(f"4. Click en {GREEN}'⚙️ Configuración del Negocio'{RESET}")
print("5. Probar cada tab y guardar cambios")
print("\n")

sys.exit(0 if percentage == 100 else 1)
