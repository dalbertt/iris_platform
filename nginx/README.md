# Configuración de Nginx

Este directorio contiene las configuraciones de Nginx para el despliegue en producción.

## 📁 Archivos

### `iris.lab406.com.conf`
Configuración principal del sitio en producción.

**Características:**
- ✅ Redirección HTTP → HTTPS
- ✅ SSL con certificado de Cloudflare (autofirmado)
- ✅ Headers de seguridad HTTP
- ✅ Rate limiting (10 req/seg por IP)
- ✅ Proxy reverso a FastAPI (localhost:8000)
- ✅ WebSocket support para tiempo real
- ✅ Buffers optimizados

## 🚀 Cómo Usar

### Primera vez (instalación):

```bash
# En el VPS
sudo cp nginx/iris.lab406.com.conf /etc/nginx/sites-available/iris.lab406.com

# Crear symlink (si no existe)
sudo ln -s /etc/nginx/sites-available/iris.lab406.com /etc/nginx/sites-enabled/

# Probar configuración
sudo nginx -t

# Si es exitoso, aplicar
sudo systemctl reload nginx
```

### Actualizar configuración:

```bash
# Backup primero
sudo cp /etc/nginx/sites-available/iris.lab406.com /etc/nginx/sites-available/iris.lab406.com.backup

# Copiar nueva versión
sudo cp nginx/iris.lab406.com.conf /etc/nginx/sites-available/iris.lab406.com

# Probar
sudo nginx -t

# Aplicar
sudo systemctl reload nginx
```

## 🔧 Modificaciones Comunes

### Cambiar límite de rate limiting:

```nginx
# En iris.lab406.com.conf, busca:
limit_req_zone $binary_remote_addr zone=api_limit:10m rate=10r/s;

# Cambiar "10r/s" a lo que necesites:
# - 5r/s = más estricto
# - 20r/s = más permisivo
```

### Cambiar tamaño máximo de upload:

```nginx
# Busca:
client_max_body_size 50M;

# Cambiar a lo que necesites (ej: 100M)
```

### Agregar dominio adicional:

```nginx
# En la línea server_name:
server_name iris.lab406.com otro-dominio.com;
```

## 📊 Monitoring

### Ver requests limitados:

```bash
sudo grep "limiting requests" /var/log/nginx/iris-lab406-error.log
```

### Ver accesos en tiempo real:

```bash
sudo tail -f /var/log/nginx/iris-lab406-access.log
```

### Ver errores:

```bash
sudo tail -f /var/log/nginx/iris-lab406-error.log
```

## ⚠️ Importante

- **SIEMPRE** ejecuta `sudo nginx -t` antes de `reload`
- **SIEMPRE** haz backup antes de modificar la config
- Los certificados SSL deben existir en `/etc/ssl/cloudflare/`
- FastAPI debe estar corriendo en `localhost:8000`

## 🔗 Referencias

- [Documentación completa de despliegue](../docs/DESPLIEGUE_SEGURIDAD.md)
- [Guía de seguridad básica](../docs/SEGURIDAD_BASICA.md)
