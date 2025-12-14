# 🛡️ Guía de Seguridad Básica - Telegram SaaS Platform

## 📋 Resumen

Esta guía documenta las medidas de seguridad **básicas** implementadas en el proyecto. Son el primer nivel de protección que todo VPS debe tener.

---

## 🔍 Contexto: Los Logs "Raros"

### ¿Qué son esos intentos de acceso a `.jar` y `.js`?

Logs como estos son completamente normales:
```
INFO: 172.18.0.1:35278 - "GET /%2BCSCOL%2B/Java.jar HTTP/1.1" 404 Not Found
INFO: 172.18.0.1:35280 - "GET /%2BCSCOE%2B/logon_forms.js HTTP/1.1" 404 Not Found
```

**Explicación:**
- Son **bots automatizados** que escanean millones de IPs diariamente
- Buscan vulnerabilidades conocidas en software específico (Cisco VPN, Java, PHP, etc.)
- **No son ataques dirigidos a tu proyecto** - son escaneos masivos
- Tu aplicación respondió **404** = ✅ Rechazó correctamente la petición

**Analogía:** Es como alguien probando llaves al azar en puertas de un edificio. Tu puerta estaba cerrada y no pasó nada.

---

## ✅ Medidas Implementadas

### 1. Security Headers (Nginx - Nivel Proxy Reverso)

**Archivo:** `nginx/iris.lab406.com.conf`

**¿Qué hace?**
Agrega headers HTTP de seguridad a todas las respuestas a nivel de Nginx (proxy reverso):

- `X-Content-Type-Options: nosniff` → Previene MIME sniffing
- `X-Frame-Options: DENY` → Previene clickjacking (cargar tu sitio en iframes)
- `X-XSS-Protection: 1; mode=block` → Protección XSS básica
- `Content-Security-Policy` → Controla qué scripts/estilos pueden ejecutarse
- `Referrer-Policy` → Controla información de referencia enviada

**¿Por qué en Nginx y no en FastAPI?**
- ✅ Más eficiente (se agregan antes de llegar a Python)
- ✅ Aplica a TODOS los recursos (incluso archivos estáticos)
- ✅ Reduce carga en FastAPI
- ✅ Evita duplicación con headers de Cloudflare

**¿Requiere cambios adicionales?**
- ✅ Requiere actualizar archivo de Nginx en VPS
- ✅ FastAPI ya NO tiene middleware de security headers (removido)
- ❌ NO requiere reconstruir Docker

**¿Cómo probarlo?**
```bash
# Desde cualquier máquina
curl -I https://iris.lab406.com/health

# Deberías ver los headers de seguridad en la respuesta:
# X-Frame-Options: DENY
# X-Content-Type-Options: nosniff
# X-XSS-Protection: 1; mode=block
# Content-Security-Policy: ...
```

### 1.5 Rate Limiting (Nginx)

**También en:** `nginx/iris.lab406.com.conf`

**¿Qué hace?**
Limita la cantidad de peticiones que una IP puede hacer:
- **10 requests por segundo** por IP
- **Burst de 20** (permite picos temporales)
- Responde con `429 Too Many Requests` si se excede

**¿Por qué es importante?**
- ✅ Protege contra abuso/ataques de fuerza bruta
- ✅ Evita que un bot consuma todos los recursos
- ✅ Usuarios normales nunca lo notan (10 req/seg es mucho)

**NOTA:** Cloudflare también tiene rate limiting, esto es una capa adicional.

---

### 2. Firewall UFW (VPS Level)

**Archivo:** `scripts/setup_firewall.sh`

**¿Qué hace?**
Configura el firewall a nivel del sistema operativo para:
- **Bloquear** todo el tráfico entrante por defecto
- **Permitir solo** los puertos necesarios: 22 (SSH), 80 (HTTP), 443 (HTTPS)
- **Rate limiting** en todos los puertos abiertos (máx. 6 conexiones en 30 segundos)

**¿Qué protege?**
- ✅ Escaneo de puertos (solo 3 puertos visibles en lugar de 65,535)
- ✅ Acceso a servicios internos (PostgreSQL, Redis quedan ocultos)
- ✅ Ataques de fuerza bruta (rate limiting)

**¿Cómo aplicarlo?**

⚠️ **ADVERTENCIA:** Este script modifica el firewall del servidor. Asegúrate de:
1. Tener acceso SSH al VPS
2. Verificar que tu SSH usa el puerto 22 (si no, modifica el script)
3. Tener acceso físico/consola en caso de emergencia

```bash
# 1. Conectar por SSH a tu VPS
ssh user@tu-vps-ip

# 2. Ir al directorio del proyecto
cd /ruta/a/telegram_saas_platform

# 3. Ejecutar el script como root
sudo bash scripts/setup_firewall.sh

# 4. Verificar estado
sudo ufw status verbose
```

**Resultado esperado:**
```
Status: active

To                         Action      From
--                         ------      ----
22/tcp                     LIMIT       Anywhere
80/tcp                     LIMIT       Anywhere
443/tcp                    LIMIT       Anywhere
```

---

## 🚀 Cómo Aplicar los Cambios

**⚠️ IMPORTANTE:** Ahora que tienes Nginx + Cloudflare, los cambios van a nivel de Nginx, NO FastAPI.

**Lee la guía completa:** [`docs/DESPLIEGUE_SEGURIDAD.md`](DESPLIEGUE_SEGURIDAD.md)

### Resumen Rápido:

**Paso 1:** Commit y push de cambios en FastAPI (bajo riesgo)
```bash
git add app/main.py nginx/
git commit -m "feat: mover security headers a Nginx + rate limiting"
git push origin main
```

**Paso 2:** En el VPS, actualizar FastAPI
```bash
ssh usuario@tu-vps-ip
cd /ruta/a/telegram_saas_platform
git pull origin main
docker-compose restart app
```

**Paso 3:** Backup y actualizar Nginx
```bash
# Backup
sudo cp /etc/nginx/sites-available/iris.lab406.com /etc/nginx/sites-available/iris.lab406.com.backup

# Copiar nueva config
sudo cp nginx/iris.lab406.com.conf /etc/nginx/sites-available/iris.lab406.com

# PROBAR ANTES DE APLICAR (CRÍTICO)
sudo nginx -t

# Si dice "test is successful", aplicar:
sudo systemctl reload nginx
```

**Paso 4:** Verificar
```bash
curl -I https://iris.lab406.com/health
bash scripts/verificar_seguridad.sh
```

---

### Paso 2: Firewall UFW (VPS)

En tu VPS (por SSH):

```bash
# 1. Ejecutar el script de firewall
sudo bash scripts/setup_firewall.sh

# 2. Verificar estado
sudo ufw status verbose

# 3. Probar que el sitio sigue accesible
curl https://iris.lab406.com/health
```

---

## 🧪 Cómo Verificar que Funciona

### Test 1: Security Headers

```bash
# Desde cualquier máquina (Linux/Mac/Windows con curl)
curl -I https://iris.lab406.com/health

# Deberías ver estos headers:
# X-Content-Type-Options: nosniff
# X-Frame-Options: DENY
# X-XSS-Protection: 1; mode=block
# Content-Security-Policy: ...
# Server: WebServer
```

### Test 2: Firewall

```bash
# Desde tu máquina local (no el VPS)
# Intentar conectar a puertos que DEBERÍAN estar bloqueados

# PostgreSQL (puerto 5432) - debería fallar
nc -zv tu-vps-ip 5432
# Resultado esperado: Connection refused

# Redis (puerto 6379) - debería fallar
nc -zv tu-vps-ip 6379
# Resultado esperado: Connection refused

# HTTP (puerto 80) - debería funcionar
nc -zv tu-vps-ip 80
# Resultado esperado: Connection succeeded
```

### Test 3: Rate Limiting del Firewall

```bash
# Desde tu máquina local
# Hacer múltiples conexiones SSH rápidas (simular ataque)

for i in {1..10}; do ssh -o ConnectTimeout=1 user@tu-vps-ip "echo test"; done

# Después de 6 intentos, deberías ver:
# ssh: connect to host ... Connection refused
# (el firewall bloqueó temporalmente tu IP)
```

---

## 📊 Impacto en Rendimiento

**Security Headers:**
- Overhead: < 1ms por request
- Impacto: **Negligible**

**Firewall UFW:**
- Overhead: < 0.1ms por conexión
- Impacto: **Negligible**

**Beneficio vs Costo:** 🟢 Muy positivo

---

## 🔄 Siguientes Pasos (Futuro)

Una vez que te sientas cómodo con estas medidas básicas, considera:

1. **Rate Limiting a nivel de aplicación** (limitar peticiones por IP)
   - Requiere instalar `slowapi` package
   - Más control granular que el firewall

2. **Fail2Ban** (banear IPs que intentan ataques repetidos)
   - Requiere script adicional
   - Analiza logs y bloquea IPs automáticamente

3. **Security Monitoring** (registrar intentos de ataque)
   - Middleware para loggear peticiones sospechosas
   - Genera archivo `security_alerts.log` para análisis

4. **HTTPS con Let's Encrypt** (si aún no lo tienes)
   - Certificado SSL gratuito
   - Encripta todo el tráfico

5. **Backup automático de PostgreSQL**
   - Script cron para backups diarios
   - Almacenamiento remoto (S3, etc.)

---

## ❓ FAQ

### ¿Estas medidas protegen contra DDoS?
**NO.** Un ataque DDoS masivo requiere:
- CDN (Cloudflare, AWS CloudFront)
- Load balancer con rate limiting avanzado
- Capacidad de ancho de banda del proveedor VPS

### ¿Debo preocuparme por los escaneos en los logs?
**NO.** Es completamente normal. Los bots escanean TODAS las IPs de internet constantemente. Mientras tu app responda con 404, estás protegido.

### ¿Puedo revertir los cambios si algo sale mal?

**Security Headers:**
```bash
# En app/main.py, comentar esta línea:
# app.add_middleware(SecurityHeadersMiddleware)

# Reiniciar Docker
docker-compose restart app
```

**Firewall:**
```bash
# Desactivar completamente (PELIGROSO - solo temporalmente)
sudo ufw disable

# O eliminar reglas específicas
sudo ufw delete allow 80/tcp
```

### ¿Los contenedores Docker están protegidos?
**SÍ.** El firewall UFW protege el VPS completo, incluyendo:
- Tráfico hacia los contenedores
- Puertos expuestos en `docker-compose.yml`

PostgreSQL y Redis están en la red interna de Docker → No accesibles desde internet.

---

## 📚 Referencias

- [OWASP Secure Headers Project](https://owasp.org/www-project-secure-headers/)
- [UFW Essentials](https://www.digitalocean.com/community/tutorials/ufw-essentials-common-firewall-rules-and-commands)
- [FastAPI Security Best Practices](https://fastapi.tiangolo.com/tutorial/security/)

---

**Última actualización:** Diciembre 2025  
**Autor:** Daniel Tamayo  
**Nivel de seguridad:** Básico (Nivel 1 de 5)
