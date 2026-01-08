# 🧪 Testing Manual - Chat WebApp Fase 1 MVP

## ✅ Pre-requisitos

Antes de comenzar el testing, asegúrate de tener:

1. **Servicios corriendo**:
   ```bash
   docker-compose up --build
   ```

2. **Variables de entorno configuradas** (`.env`):
   - `OPENAI_API_KEY` configurada
   - `DATABASE_URL` correcta
   - `REDIS_HOST` y `REDIS_PORT` correctos

3. **Base de datos con al menos un negocio de prueba**

---

## 📋 Plan de Testing

### PASO 1: Verificar que el servidor inicia sin errores

```bash
# Revisar logs del contenedor
docker-compose logs -f app

# Buscar errores al importar webapp_chat
# Debe aparecer: "✓ Router webapp_chat registrado correctamente"
```

**Resultado esperado**: El servidor debe iniciar sin errores de import.

---

### PASO 2: Crear/verificar negocio de prueba

**Opción A - Usar Swagger UI**: http://localhost:8000/docs

1. Ir a `POST /api/v1/businesses/`
2. Crear un negocio nuevo:
   ```json
   {
     "name": "Negocio de Prueba Chat",
     "description": "Testing del chat webapp",
     "business_type": "service",
     "email": "test@chat.com",
     "chatbot_enabled": true,
     "welcome_message": "¡Hola! Soy tu asistente virtual. ¿En qué puedo ayudarte?"
   }
   ```
3. **Anotar el `id` del negocio creado** (ej: `1`)

**Opción B - Usar negocio existente**: Verifica que tenga `chatbot_enabled: true`

---

### PASO 3: Abrir el chat en el navegador

**URL**: http://localhost:8000/chat/{business_id}

Reemplaza `{business_id}` con el ID del negocio (ej: http://localhost:8000/chat/1)

**Validaciones visuales**:
- ✅ Debe cargar la interfaz completa
- ✅ Header con nombre del negocio
- ✅ Mensaje de bienvenida visible
- ✅ Input de texto habilitado
- ✅ Botón de envío deshabilitado (hasta escribir)
- ✅ Diseño responsive (probar en mobile con DevTools)

---

### PASO 4: Verificar consola del navegador

Abre DevTools (F12) → Console

**Mensajes esperados**:
```
[Chat] Inicializando aplicación...
[Chat] Nueva sesión creada: sess_1736294784000_xyz123
[Chat] Aplicación inicializada correctamente
[Chat] Session ID: sess_1736294784000_xyz123
[Chat] Business ID: 1
```

**Verificar LocalStorage**:
```javascript
// En la consola del navegador:
localStorage.getItem('chat_session_1')
// Debe retornar algo como: "sess_1736294784000_xyz123"
```

---

### PASO 5: Enviar primer mensaje

**Prueba 1 - Mensaje simple**:
1. Escribir en el input: `Hola`
2. Presionar Enter o click en botón de envío

**Verificaciones**:
- ✅ Mensaje del usuario aparece inmediatamente (burbuja verde a la derecha)
- ✅ Input se limpia automáticamente
- ✅ Aparece indicador de "Escribiendo..." (3 puntos animados)
- ✅ Después de ~1 segundo, aparece respuesta del bot (burbuja blanca a la izquierda)
- ✅ Auto-scroll al último mensaje

**Verificar en consola del navegador**:
```
[Chat] Session ID: sess_...
POST /api/v1/chat/send 200 OK
```

**Verificar en logs del servidor**:
```bash
docker-compose logs -f app | grep WebChat
```

Debe mostrar:
```
[WebChat] Mensaje recibido de sesión sess_...
[WebChat] Intención detectada: saludo
[WebChat] Documentos recuperados: X
[WebChat] Respuesta enviada a sesión sess_...
```

---

### PASO 6: Probar conversación completa

**Mensajes de prueba secuenciales**:

1. `¿Qué servicios ofrecen?`
   - Debe consultar RAG y responder con servicios del negocio

2. `¿Cuáles son sus horarios?`
   - Debe responder con horarios si están configurados

3. `Quiero agendar una cita`
   - Debe detectar intención de agendamiento (si tienes servicios configurados)

4. **Mensaje largo** (copiar y pegar):
   ```
   Hola, estoy interesado en conocer más sobre sus servicios.
   Me gustaría saber si tienen disponibilidad para la próxima semana.
   También quisiera información sobre precios.
   ```
   - Debe procesar correctamente mensaje multi-línea

---

### PASO 7: Probar características del UI

**Auto-resize del textarea**:
1. Escribir mensaje largo sin enviar
2. Presionar Enter (con Shift) varias veces
3. Verificar que el textarea crece hasta max 100px

**Enter vs Shift+Enter**:
- Enter solo = envía mensaje
- Shift+Enter = salto de línea

**Botón de información**:
1. Click en ícono `ℹ️` en el header
2. Debe abrir modal con información del negocio
3. Click fuera del modal o en X para cerrar

**Scroll automático**:
1. Enviar 10+ mensajes
2. Verificar que siempre hace scroll al último mensaje

---

### PASO 8: Probar persistencia de sesión

1. Enviar 3-4 mensajes
2. **Recargar la página** (F5)
3. Verificar que:
   - ✅ Session ID se mantiene igual
   - ✅ Historial de mensajes se recupera
   - ✅ Puede continuar la conversación

**Verificar en consola**:
```
[Chat] Sesión recuperada: sess_1736294784000_xyz123
[Chat] Cargando historial previo: X mensajes
```

---

### PASO 9: Probar rate limiting

1. Enviar 10 mensajes rápidamente (uno tras otro)
2. Al llegar al límite (mensaje 11), debe mostrar error:
   ```
   "Demasiados mensajes. Por favor espera un momento."
   ```
3. Esperar 60 segundos y volver a enviar
4. Debe funcionar normalmente

---

### PASO 10: Probar manejo de errores

**Simular servidor caído**:
1. Detener el backend: `docker-compose stop app`
2. Intentar enviar mensaje
3. Debe mostrar error: "Error al enviar el mensaje. Intenta de nuevo."
4. Debe intentar 3 reintentos automáticamente
5. Reiniciar backend: `docker-compose start app`

**Negocio inexistente**:
- Ir a http://localhost:8000/chat/99999
- Debe mostrar página de error 404

**Chatbot deshabilitado**:
1. Deshabilitar chatbot del negocio (vía API o DB)
2. Intentar acceder al chat
3. Debe mostrar página de error: "Chat no disponible"

---

### PASO 11: Probar responsive mobile

**DevTools (F12) → Toggle Device Toolbar**:

1. **iPhone SE (375px)**:
   - Verificar que todo se ve correctamente
   - Input y botones son clickeables
   - Burbujas no se salen del viewport

2. **iPhone 12 Pro (390px)**:
   - Layout correcto

3. **iPad Air (820px)**:
   - Debe aparecer centrado con max-width 600px
   - Bordes redondeados visible

4. **Desktop (1920px)**:
   - Chat centrado, no ocupa todo el ancho

**Verificar orientaciones**:
- Portrait y Landscape deben funcionar bien

---

## 🐛 Checklist de Validación Final

### Funcionalidad
- [x] Chat carga sin errores
- [x] Sesión se crea y persiste
- [x] Mensajes se envían correctamente
- [x] Respuestas del bot aparecen
- [x] RAG retrieval funciona (responde con contexto del negocio)
- [ ] Rate limiting funciona: No probado (pendiente mejoras en sistema RAG)
- [x] Manejo de errores funciona
- [x] Historial se recupera al recargar

### UI/UX
- [x] Diseño mobile-first correcto
- [x] Burbujas de chat diferenciadas (verde usuario, blanco bot)
- [x] Timestamps visibles
- [x] Typing indicator funciona
- [x] Auto-scroll al último mensaje
- [x] Textarea auto-resize funciona
- [x] Enter envía, Shift+Enter nueva línea
- [x] Modal de información funciona
- [x] Responsive en todos los tamaños

### Performance
- [x] Tiempo de respuesta < 3 segundos
- [x] Sin lags al escribir
- [x] Animaciones suaves
- [x] No hay memory leaks (verificar en DevTools → Performance)

---

## 🔧 Debugging

### Si el chat no carga:
```bash
# Ver logs detallados
docker-compose logs -f app

# Verificar que el router está registrado
grep "webapp_chat" app/main.py
```

### Si no responde a mensajes:
```bash
# Verificar Redis
docker-compose exec redis redis-cli ping
# Debe retornar: PONG

# Verificar logs de RAG
docker-compose logs -f app | grep -E "WebChat|RAG|OpenAI"
```

### Si hay errores de CORS:
- Verificar que el origen está en `allow_origins` de `main.py`
- Usar la misma URL para abrir el chat (no mezclar localhost con 127.0.0.1)

---

## 📊 Métricas Esperadas (Fase 1 MVP)

- **Tiempo de carga inicial**: < 1 segundo
- **Tiempo de respuesta bot**: 1-3 segundos (depende de OpenAI)
- **Latencia de envío**: < 200ms
- **Rate limit**: 10 mensajes/minuto
- **Tamaño de sesión**: ~20KB (LocalStorage)
- **Persistencia**: 24 horas (Redis TTL)

---

## ✅ Criterios de Éxito

La Fase 1 está completa si:

1. ✅ El chat carga sin errores en móvil y desktop
2. ✅ Usuarios pueden enviar mensajes y recibir respuestas
3. ✅ RAG retrieval funciona (contexto del negocio)
4. ✅ Sesiones persisten al recargar la página
5. ✅ UI es responsive y mobile-friendly
6. ✅ No hay errores críticos en consola
7. ✅ Rate limiting previene spam
8. ✅ Manejo de errores es graceful

---

## 🚀 Próximos Pasos (Fase 2)

Una vez validada la Fase 1:
- Agregar campos de branding al modelo Business
- Personalización de colores por negocio
- Slug amigable para URLs
- Quick replies configurables
- Panel de administración para configurar el chat

---

**Fecha**: {{ today }}
**Versión**: Fase 1 MVP
**Autor**: AI Assistant
