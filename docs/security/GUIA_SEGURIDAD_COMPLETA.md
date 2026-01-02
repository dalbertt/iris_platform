# 🔒 Guía Completa de Seguridad VPS - Telegram SaaS Platform

## 📊 Análisis de los Logs Actuales

### 🔍 Qué está pasando en tu VPS:

#### 1. **IP 172.18.0.1 - NO ES EL ATACANTE**
- Esta es la **red interna de Docker** (Docker bridge gateway)
- Es Nginx reenviando peticiones al contenedor FastAPI
- **La IP real del atacante NO aparece en los logs de FastAPI** porque Nginx está en el medio

```
172.18.0.1 (Nginx) → FastAPI Container
         ↑
    Real Attacker IP (no visible en estos logs)
```

#### 2. **Peticiones BCSCOL/CSCOE - Escaneo de Vulnerabilidades**

```
/%2BCSCOL%2B/Java.jar       → URL decoded: /+CSCOL+/Java.jar
/%2BCSCOE%2B/logon_forms.js → URL decoded: /+CSCOE+/logon_forms.js
/%2BCSCOL%2B/a1.jar         → URL decoded: /+CSCOL+/a1.jar
/%2BCSCOE%2B/transfer.js    → URL decoded: /+CSCOE+/transfer.js
```

**¿Qué son?**
- Rutas específicas de **Cisco AnyConnect VPN**
- Bots automatizados buscan servidores VPN vulnerables 24/7
- Son parte de campañas masivas (escanean millones de IPs diariamente)

**¿Es peligroso?**
- ✅ **NO en tu caso** - tu servidor responde 404 (no tienes Cisco VPN)
- ✅ El atacante solo sabe que NO eres un servidor Cisco
- ⚠️ Pero sí saben que tu servidor existe y responde

#### 3. **Peticiones a `/` y `/webapp/dashboard`**

```
GET / HTTP/1.1" 302 Found
GET /webapp/dashboard HTTP/1.1" 302 Found
GET /api/v1/auth/login?next=http://31.97.138.88/webapp/dashboard HTTP/1.0" 200 OK
```

**Análisis:**
- ✅ **BUENO:** El sistema redirige a login (302) - autenticación funciona
- ⚠️ **MALO:** La URL muestra tu **IP real del VPS** (`31.97.138.88`)
- ⚠️ Esto permite a atacantes:
  - Hacer DDoS directo a tu IP (bypass Cloudflare)
  - Intentar exploits sin pasar por protecciones de Cloudflare
  - Escanear puertos directamente

---

## 🛡️ Plan de Seguridad Completo

### 🔴 URGENTE - Hazlo HOY

#### 1. Restringir SSH Solo a Tu IP

**¿Por qué es importante?**
- El puerto 22 (SSH) es el más atacado (bots intentan fuerza bruta 24/7)
- Si limitas a tu IP, solo TÚ puedes conectarte por SSH
- **Esto NO evita los escaneos HTTP**, pero protege contra acceso no autorizado al servidor

**Pasos:**

```bash
# 1. Conectar por SSH
ssh usuario@31.97.138.88

# 2. Averiguar tu IP pública
curl ifconfig.me
# Anota esta IP, por ejemplo: 190.25.30.45

# 3. Configurar UFW (firewall)
# IMPORTANTE: Hacer esto en orden para no bloquearte

# Ver reglas actuales
sudo ufw status numbered

# Permitir tu IP para SSH
sudo ufw allow from 190.25.30.45 to any port 22 proto tcp comment 'SSH Mi IP'

# SOLO si ya existe regla general de SSH, borrarla
sudo ufw delete allow 22/tcp

# Recargar firewall
sudo ufw reload

# Verificar que quedó bien
sudo ufw status numbered
```

**Resultado esperado:**
```
Status: active

     To                         Action      From
     --                         ------      ----
[ 1] 22/tcp                     ALLOW IN    190.25.30.45    # SSH Mi IP
[ 2] 80/tcp                     ALLOW IN    Anywhere
[ 3] 443/tcp                    ALLOW IN    Anywhere
```

**⚠️ CRÍTICO:**
- Si tu ISP te da **IP dinámica** (cambia cada vez que reinicias el router), perderás acceso SSH cuando cambie
- **Solución:** Guarda acceso a la **Consola de Hostinger** (no requiere SSH)
  - Panel Hostinger → Tu VPS → "Console" o "Terminal"
  - Desde ahí puedes actualizar la IP permitida

**Alternativa si tienes IP dinámica:**
- Usar un servicio de Dynamic DNS (DynDNS, No-IP, etc.)
- Permitir un rango de IPs de tu ISP en lugar de una sola

---

#### 2. Bloquear Acceso Directo a IP del VPS con Cloudflare

**El problema:**
- Tu IP real (`31.97.138.88`) está expuesta en logs
- Atacantes pueden conectar directamente sin pasar por Cloudflare

**La solución:**
- Configurar Nginx para **SOLO aceptar tráfico desde IPs de Cloudflare**
- Cualquier conexión directa a tu IP será rechazada

**Implementación:**

```bash
# En tu VPS por SSH

# 1. Hacer backup de configuración actual
sudo cp /etc/nginx/sites-available/iris.lab406.com /etc/nginx/sites-available/iris.lab406.com.backup

# 2. Ver IPs actuales de Cloudflare (actualizadas)
curl https://www.cloudflare.com/ips-v4

# 3. Copiar nueva configuración (la que creamos: iris.lab406.com.conf.cloudflare)
# Primero sube el archivo al VPS usando SFTP o git pull

cd /ruta/a/telegram_saas_platform
git pull origin main

sudo cp nginx/iris.lab406.com.conf.cloudflare /etc/nginx/sites-available/iris.lab406.com

# 4. Probar configuración (IMPORTANTE)
sudo nginx -t

# 5. Si dice "syntax is ok", aplicar
sudo systemctl reload nginx

# 6. Verificar que el sitio sigue funcionando
curl -I https://iris.lab406.com/health
```

**Qué hace esto:**
- Bloquea todas las IPs excepto las de Cloudflare
- Obtiene la IP real del cliente desde header `CF-Connecting-IP`
- Rate limiting ahora funciona por IP real del atacante, no por IP de Cloudflare

**Probar que funciona:**

```bash
# En tu VPS, intentar acceder directamente a la IP local (debería funcionar)
curl http://localhost:8000/health

# Desde tu Windows, intentar acceder DIRECTAMENTE a la IP del VPS (debería fallar)
curl http://31.97.138.88
# Debería dar error de conexión o timeout

# Acceder a través del dominio (debería funcionar)
curl https://iris.lab406.com/health
```

---

### 🟠 IMPORTANTE - Hazlo esta semana

#### 3. Instalar Fail2Ban (Banear IPs maliciosas automáticamente)

**¿Qué hace?**
- Monitorea logs de Nginx
- Si detecta comportamiento sospechoso (muchos 404, escaneos, etc.), **bannea la IP por 24 horas**

**Instalación:**

```bash
# En tu VPS
sudo apt update
sudo apt install fail2ban -y

# Crear configuración personalizada
sudo nano /etc/fail2ban/jail.local
```

**Contenido de jail.local:**

```ini
[DEFAULT]
# Banear por 24 horas
bantime = 86400
findtime = 600
maxretry = 5

# Email de notificaciones (opcional)
# destemail = tu@email.com
# action = %(action_mw)s

[nginx-http-auth]
enabled = true

[nginx-noscript]
enabled = true
port = http,https
filter = nginx-noscript
logpath = /var/log/nginx/*-access.log
maxretry = 6

[nginx-badbots]
enabled = true
port = http,https
filter = nginx-badbots
logpath = /var/log/nginx/*-access.log
maxretry = 2

[nginx-noproxy]
enabled = true
port = http,https
filter = nginx-noproxy
logpath = /var/log/nginx/*-access.log
maxretry = 2

[nginx-nohome]
enabled = true
port = http,https
filter = nginx-nohome
logpath = /var/log/nginx/*-access.log
maxretry = 2

# Nuevo filtro para escaneos BCSCOL
[nginx-bcscol]
enabled = true
port = http,https
filter = nginx-bcscol
logpath = /var/log/nginx/*-access.log
maxretry = 1
```

**Crear filtro personalizado para BCSCOL:**

```bash
sudo nano /etc/fail2ban/filter.d/nginx-bcscol.conf
```

```ini
[Definition]
failregex = ^<HOST> .* "(GET|POST|HEAD).*(%2BCSCOL%2B|%2BCSCOE%2B|BCSCOL|CSCOE).*" .*$
ignoreregex =
```

**Iniciar Fail2Ban:**

```bash
sudo systemctl enable fail2ban
sudo systemctl start fail2ban

# Ver status
sudo fail2ban-client status

# Ver IPs baneadas para Nginx
sudo fail2ban-client status nginx-bcscol
```

---

#### 4. Mejorar Logging para Ver IPs Reales

**Problema:**
- En logs de FastAPI ves `172.18.0.1` (Docker)
- Necesitas ver la IP real del atacante

**Solución:**

Editar FastAPI para leer headers de Cloudflare:

```python
# app/main.py

from fastapi import Request

@app.middleware("http")
async def log_real_ip(request: Request, call_next):
    # Obtener IP real desde Cloudflare o Nginx
    real_ip = (
        request.headers.get("CF-Connecting-IP") or  # Cloudflare
        request.headers.get("X-Real-IP") or         # Nginx
        request.headers.get("X-Forwarded-For", "").split(",")[0] or
        request.client.host
    )
    
    # Agregar al state del request
    request.state.real_ip = real_ip
    
    # Continuar con la request
    response = await call_next(request)
    
    return response
```

**Usar en logs:**

```python
@app.get("/")
async def root(request: Request):
    real_ip = getattr(request.state, "real_ip", "unknown")
    _logger.info(f"Acceso desde IP real: {real_ip}")
    return {"message": "Hello"}
```

---

### 🟡 RECOMENDADO - Próximos pasos

#### 5. Monitoreo y Alertas

**Opciones:**

**A. UptimeRobot (Gratis)**
- Monitorea tu sitio cada 5 minutos
- Te alerta por email si cae
- Setup: https://uptimerobot.com

**B. Grafana + Prometheus (Avanzado)**
- Métricas en tiempo real
- Dashboards personalizados
- Requiere más recursos en el VPS

**C. Cloudflare Analytics (Gratis con Cloudflare)**
- Ver ataques bloqueados
- IPs baneadas
- Tráfico por país

---

#### 6. Actualizar el Parámetro `next` para No Exponer IP

**Problema:**
```
/api/v1/auth/login?next=http://31.97.138.88/webapp/dashboard
```

**Solución:**

Buscar en el código dónde se genera este redirect y usar URL relativa:

```python
# Malo
redirect_url = f"http://{request.client.host}/webapp/dashboard"

# Bueno
redirect_url = "/webapp/dashboard"  # URL relativa
```

¿Dónde está esto? Probablemente en:
- `app/api/endpoints/auth.py` o similar
- Middleware de autenticación

Necesitarías buscar `next=` en el código para encontrarlo.

---

## 📊 Resumen de Prioridades

| Tarea | Urgencia | Dificultad | Tiempo | Impacto |
|-------|----------|------------|--------|---------|
| **SSH solo tu IP** | 🔴 Urgente | Fácil | 5 min | Alto |
| **Cloudflare IP whitelist** | 🔴 Urgente | Media | 10 min | Muy Alto |
| **Fail2Ban** | 🟠 Importante | Media | 20 min | Alto |
| **Logging IP real** | 🟡 Recomendado | Fácil | 10 min | Medio |
| **Monitoreo** | 🟡 Recomendado | Fácil | 15 min | Medio |
| **Fix URL next** | 🟡 Recomendado | Media | Variable | Bajo |

---

## 🔍 Cómo Verificar que Está Funcionando

### Después de Cloudflare IP Whitelist:

```bash
# 1. Intentar acceder directamente a IP del VPS (debe fallar)
curl http://31.97.138.88
# Esperado: Connection refused o timeout

# 2. Acceder por dominio (debe funcionar)
curl https://iris.lab406.com/health
# Esperado: {"status":"healthy",...}

# 3. Ver logs de Nginx - buscar IPs baneadas
sudo tail -f /var/log/nginx/iris-lab406-error.log | grep "forbidden"
```

### Después de Fail2Ban:

```bash
# Ver estadísticas
sudo fail2ban-client status nginx-bcscol

# Ver IPs baneadas
sudo fail2ban-client get nginx-bcscol banned

# Desbanear una IP manualmente (para testing)
sudo fail2ban-client set nginx-bcscol unbanip 123.45.67.89
```

### Logs con IPs Reales:

```bash
# Logs de FastAPI deberían mostrar IPs reales en lugar de 172.18.0.1
docker-compose logs app | grep "INFO.*172.18.0.1"  # Antes (muchos)
docker-compose logs app | grep "Acceso desde IP real"  # Después (con IPs reales)
```

---

## 🚨 Qué Esperar en los Logs (Normal vs. Anormal)

### ✅ NORMAL - Tráfico Legítimo:

```
INFO: 172.18.0.1 - "GET /health HTTP/1.1" 200 OK
INFO: 172.18.0.1 - "GET /webapp/dashboard HTTP/1.1" 302 Found
INFO: 172.18.0.1 - "POST /api/v1/auth/login HTTP/1.1" 200 OK
```

### ⚠️ SOSPECHOSO - Escaneos:

```
INFO: 172.18.0.1 - "GET /%2BCSCOL%2B/Java.jar HTTP/1.1" 404 Not Found
INFO: 172.18.0.1 - "GET /admin HTTP/1.1" 404 Not Found
INFO: 172.18.0.1 - "GET /phpmyadmin HTTP/1.1" 404 Not Found
INFO: 172.18.0.1 - "GET /.env HTTP/1.1" 404 Not Found
INFO: 172.18.0.1 - "GET /wp-admin HTTP/1.1" 404 Not Found
```

**Patrones de ataque comunes:**
- Muchos 404 seguidos de la misma IP
- Rutas conocidas de frameworks (WordPress, phpMyAdmin, Cisco, etc.)
- Intentos de acceder a archivos de configuración (`.env`, `.git`, etc.)

### 🔴 ATAQUE ACTIVO - DDoS o Exploit:

```
INFO: 172.18.0.1 - "GET /api/v1/products HTTP/1.1" 200 OK
INFO: 172.18.0.1 - "GET /api/v1/products HTTP/1.1" 200 OK
INFO: 172.18.0.1 - "GET /api/v1/products HTTP/1.1" 200 OK
... (100+ veces por segundo)
```

O:

```
INFO: 172.18.0.1 - "POST /api/v1/auth/login HTTP/1.1" 401 Unauthorized
... (muchos intentos con diferentes credenciales)
```

---

## 💡 Respuestas a Tus Preguntas

### 1. ¿Es válido solo permitir mi IP para SSH?

**SÍ, es EXCELENTE práctica.**

✅ **Ventajas:**
- Bloqueas el 99.9% de ataques de fuerza bruta a SSH
- Solo tú puedes acceder al servidor
- Es la recomendación #1 de seguridad para VPS

⚠️ **Desventajas:**
- Si tu IP cambia (ISP dinámico), pierdes acceso
- No puedes conectarte desde otros lugares (trabajo, cafetería, etc.)

**Soluciones:**
- Tener acceso a la Consola de Hostinger (no usa SSH)
- Usar VPN fija (ej: NordVPN, ProtonVPN) que siempre tenga la misma IP
- Permitir rango de IPs de tu ISP en lugar de una sola

### 2. ¿Esto previene los escaneos HTTP?

**NO.**

- Restringir SSH solo afecta al **puerto 22**
- Los escaneos BCSCOL vienen por **puerto 80/443** (HTTP/HTTPS)
- Para esos necesitas:
  - ✅ Cloudflare IP whitelist (bloquea acceso directo)
  - ✅ Fail2Ban (bannea IPs que escanean)
  - ✅ Rate limiting en Nginx (ya lo tienes)

### 3. ¿Los logs actuales indican que están entrando?

**NO están entrando.**

✅ Lo que vemos:
- Escaneos automatizados (bots)
- Responden 404 (no encuentran nada)
- Sistema redirige a login correctamente

⚠️ Lo preocupante:
- Tu IP real está expuesta
- No hay ban automático de IPs maliciosas
- No ves las IPs reales de los atacantes en logs de FastAPI

---

## 🎯 Plan de Acción Inmediato

### Hoy (30 minutos):

1. ✅ **Commit y push** de la nueva configuración Nginx con Cloudflare
2. ✅ **Aplicar** en el VPS (backup → test → reload)
3. ✅ **Restringir SSH** a tu IP
4. ✅ **Verificar** que el sitio sigue funcionando

### Esta semana (1 hora):

5. ✅ **Instalar Fail2Ban** con filtros personalizados
6. ✅ **Mejorar logging** para ver IPs reales
7. ✅ **Configurar UptimeRobot** para monitoreo

### Próximo mes (cuando tengas tiempo):

8. ✅ **Auditoría de código** para encontrar dónde se expone IP en `next`
9. ✅ **Revisar logs semanalmente** para detectar patrones
10. ✅ **Documentar** respuestas a incidentes

---

## 📚 Recursos Adicionales

- **Cloudflare IPs actualizadas:** https://www.cloudflare.com/ips/
- **Fail2Ban filters:** https://github.com/fail2ban/fail2ban
- **OWASP Top 10:** https://owasp.org/www-project-top-ten/
- **Nginx Security:** https://www.nginx.com/blog/mitigating-ddos-attacks-with-nginx-and-nginx-plus/

---

## ✅ Checklist Final

Marca cuando completes cada paso:

- [ ] SSH restringido solo a mi IP
- [ ] Backup de configuración Nginx guardado
- [ ] Nginx con whitelist de Cloudflare aplicado
- [ ] Sitio verificado funcionando
- [ ] Fail2Ban instalado y activo
- [ ] Logging de IPs reales implementado
- [ ] UptimeRobot configurado
- [ ] Logs revisados diariamente por 1 semana
- [ ] Documentación de seguridad guardada

---

**¿Necesitas ayuda con algún paso específico?** Avísame y te guío con comandos exactos para tu caso.
