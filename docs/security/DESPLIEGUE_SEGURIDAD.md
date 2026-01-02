# 🚀 Guía de Despliegue - Mejoras de Seguridad Nginx

> **⚠️ IMPORTANTE:** Si estás viendo escaneos sospechosos en tus logs (BCSCOL, CSCOE, etc.), lee primero [GUIA_SEGURIDAD_COMPLETA.md](GUIA_SEGURIDAD_COMPLETA.md) que explica:
> - Qué son esos escaneos y por qué aparecen
> - Por qué ves la IP 172.18.0.1 (es Docker, no el atacante)
> - Cómo protegerte con Cloudflare IP whitelist y Fail2Ban
> - Cómo restringir SSH solo a tu IP

## 📋 Resumen

Esta guía te ayudará a aplicar las mejoras de seguridad en tu VPS de Hostinger de forma segura y con posibilidad de rollback.

**Cambios que haremos:**
1. ✅ Nginx: Agregar headers de seguridad + rate limiting
2. ✅ FastAPI: Remover middleware redundante de security headers
3. ❌ Firewall UFW: NO tocaremos (por seguridad)

**Tiempo estimado:** 10-15 minutos

> **💡 TIP:** Esta guía es para la configuración BÁSICA. Para protección avanzada contra escaneos y ataques, usa la configuración con Cloudflare IP whitelist (ver guía completa arriba).

---

## ⚠️ ANTES DE EMPEZAR

### 1. Hacer Backup de Nginx

```bash
# Conectar por SSH
ssh usuario@tu-vps-ip

# Backup de la configuración actual
sudo cp /etc/nginx/sites-available/iris.lab406.com /etc/nginx/sites-available/iris.lab406.com.backup
```

### 2. Verificar que tienes acceso a consola Hostinger

En caso de que algo salga mal:
1. Panel Hostinger → VPS → Tu VPS
2. Buscar "Console" o "Terminal"
3. Ahí podrás acceder aunque Nginx falle

---

## 📦 Paso 1: Actualizar FastAPI (Sin Riesgo)

### En tu máquina local (Windows):

```powershell
# Ya están hechos los cambios en main.py
# Solo necesitas commit y push

git add app/main.py
git commit -m "refactor: mover security headers a Nginx"
git push origin main
```

### En el VPS:

```bash
# Conectar por SSH
ssh usuario@tu-vps-ip

# Ir al directorio del proyecto
cd /ruta/a/telegram_saas_platform

# Pull de los cambios
git pull origin main

# Reiniciar solo el contenedor de FastAPI
docker-compose restart app

# Verificar que sigue funcionando
curl http://localhost:8000/health
# Debería responder: {"status":"healthy",...}
```

✅ **Checkpoint 1:** FastAPI sigue funcionando sin cambios externos visibles.

---

## 🔧 Paso 2: Actualizar Nginx (Con Cuidado)

### 2.1 Copiar nueva configuración

```bash
# Aún en el VPS por SSH

# Verificar que tienes el archivo nuevo
cat nginx/iris.lab406.com.conf

# Si lo ves bien, copiarlo a Nginx
sudo cp nginx/iris.lab406.com.conf /etc/nginx/sites-available/iris.lab406.com
```

### 2.2 Probar configuración (IMPORTANTE)

```bash
# Este comando verifica sintaxis SIN aplicar cambios
sudo nginx -t
```

**Resultados posibles:**

✅ **Si dice "syntax is ok":**
```
nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
nginx: configuration file /etc/nginx/nginx.conf test is successful
```
→ **CONTINÚA al paso 2.3**

❌ **Si dice "error":**
```
nginx: [emerg] unknown directive "..." in /etc/nginx/...
```
→ **NO CONTINÚES - Lee la sección de Troubleshooting abajo**

### 2.3 Aplicar cambios

```bash
# Solo ejecuta esto si nginx -t fue exitoso
sudo systemctl reload nginx

# Verificar estado
sudo systemctl status nginx
# Debería decir "active (running)"
```

### 2.4 Verificar sitio

```bash
# Desde el VPS
curl -I https://iris.lab406.com/health

# Deberías ver los nuevos headers:
# X-Frame-Options: DENY
# X-Content-Type-Options: nosniff
# X-XSS-Protection: 1; mode=block
# ...
```

**Desde tu Windows (PowerShell):**

```powershell
curl.exe -I https://iris.lab406.com/health
```

✅ **Checkpoint 2:** Sitio funciona y muestra headers de seguridad.

---

## 🧪 Paso 3: Probar Rate Limiting

El rate limiting está configurado para **10 requests/segundo por IP**.

### Test básico:

```powershell
# Desde tu Windows, hacer 15 requests rápidas
for ($i=1; $i -le 15; $i++) { 
    curl.exe https://iris.lab406.com/health
    Write-Host "Request $i"
}
```

**Resultado esperado:**
- Primeras 10-20 requests: ✅ Responden normal (200 OK)
- Después: ❌ Algunas responderán con **429 Too Many Requests**

Esto es BUENO - significa que el rate limiting funciona.

**NOTA:** Como estás detrás de Cloudflare, puede que no veas el 429 porque Cloudflare tiene su propia caché.

---

## 🔄 Rollback - Si Algo Sale Mal

### Si Nginx no inicia o el sitio cae:

```bash
# Conectar por SSH (o consola Hostinger)

# Restaurar backup
sudo cp /etc/nginx/sites-available/iris.lab406.com.backup /etc/nginx/sites-available/iris.lab406.com

# Probar configuración
sudo nginx -t

# Recargar Nginx
sudo systemctl reload nginx

# Verificar
curl -I https://iris.lab406.com/health
```

### Si FastAPI tiene problemas:

```bash
# En el VPS
cd /ruta/a/telegram_saas_platform

# Ver logs
docker-compose logs app

# Si hay error, hacer rollback del código
git log --oneline  # Ver commits
git revert HEAD    # Revertir último commit
docker-compose restart app
```

---

## 🐛 Troubleshooting

### Error: "unknown directive 'limit_req_zone'"

**Causa:** Tu versión de Nginx no tiene módulo limit_req.

**Solución temporal:** Editar el archivo y comentar las líneas de rate limiting:

```bash
sudo nano /etc/nginx/sites-available/iris.lab406.com

# Buscar y comentar estas líneas (agregar # al inicio):
# limit_req_zone ...
# limit_req zone=api_limit ...
```

Guardar (Ctrl+O) y salir (Ctrl+X), luego:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

### Error: "could not build server_names_hash"

**Causa:** Buffer de nombres muy pequeño.

**Solución:** Agregar a `/etc/nginx/nginx.conf`:

```bash
sudo nano /etc/nginx/nginx.conf

# Dentro del bloque http { ... }, agregar:
server_names_hash_bucket_size 64;
```

### Sitio responde 502 Bad Gateway

**Causa:** FastAPI no está corriendo o Nginx no puede conectar.

**Solución:**

```bash
# Verificar que FastAPI está corriendo
docker-compose ps

# Debería mostrar el contenedor "app" como "Up"

# Si no está corriendo
docker-compose up -d app

# Ver logs por si hay error
docker-compose logs app
```

### Headers no aparecen

**Posibles causas:**

1. **Cloudflare los está removiendo/modificando**
   - Verificar desde el VPS: `curl -I http://localhost:8000/health`
   - Si ahí SÍ aparecen → es cosa de Cloudflare (normal)

2. **Nginx no se recargó correctamente**
   ```bash
   sudo systemctl restart nginx  # Restart completo, no reload
   ```

---

## ✅ Verificación Final

### Checklist de validación:

- [ ] Sitio carga correctamente en navegador
- [ ] Login con Google OAuth funciona
- [ ] Bots de Telegram responden
- [ ] Headers de seguridad presentes (verificar con curl)
- [ ] Rate limiting funciona (test con múltiples requests)
- [ ] Logs de Nginx no muestran errores

### Comando de verificación completa:

```bash
# En el VPS
echo "=== Test de salud del sitio ==="
curl https://iris.lab406.com/health

echo -e "\n=== Headers de seguridad ==="
curl -I https://iris.lab406.com/health | grep -E "X-Frame|X-Content|X-XSS"

echo -e "\n=== Estado de servicios ==="
docker-compose ps

echo -e "\n=== Logs recientes de Nginx ==="
sudo tail -20 /var/log/nginx/iris-lab406-error.log

echo -e "\n✅ Si todo se ve bien, el despliegue fue exitoso"
```

---

## 📊 Monitoreo Post-Despliegue

### Ver rate limiting en acción:

```bash
# Logs de Nginx (rate limiting aparece aquí)
sudo tail -f /var/log/nginx/iris-lab406-error.log

# Buscar líneas como:
# limiting requests, excess: 5.000 by zone "api_limit"
```

### Ver IPs que están siendo limitadas:

```bash
sudo grep "limiting requests" /var/log/nginx/iris-lab406-error.log | tail -20
```

---

## 🎯 Qué Esperar Después

### Tráfico normal:
- ✅ Todo funciona igual que antes
- ✅ Headers de seguridad protegen contra ataques comunes
- ✅ Rate limiting transparente para usuarios normales

### Bots maliciosos:
- ✅ Verás menos escaneos exitosos (headers los desalientan)
- ✅ Intentos de abuso serán bloqueados con 429
- ✅ Logs mostrarán IPs bloqueadas

### Cloudflare:
- ✅ Sigue protegiendo contra DDoS
- ✅ Headers de Nginx se suman a protección Cloudflare
- ✅ Rate limiting de Nginx es backup si alguien encuentra tu IP real

---

## 💡 Próximos Pasos (Opcional - Futuro)

Una vez que todo esté estable por 1-2 semanas:

1. **Firewall UFW + Cloudflare IPs**
   - Bloquear acceso directo a tu IP VPS
   - Solo permitir tráfico desde Cloudflare

2. **Fail2Ban**
   - Banear IPs que intenten ataques repetidos
   - Analizar logs y bloquear automáticamente

3. **Monitoreo con UptimeRobot**
   - Alertas si el sitio cae
   - Verificación de health check cada 5 minutos

---

## 📞 Soporte

Si algo sale mal:

1. **No te asustes** - tienes backups y rollback
2. **Usa consola Hostinger** si pierdes SSH
3. **Revisa logs:** `docker-compose logs app` y `sudo tail /var/log/nginx/error.log`
4. **Restaura backup** si es necesario (procedimiento arriba)

---

**¡Buena suerte con el despliegue!** 🚀
