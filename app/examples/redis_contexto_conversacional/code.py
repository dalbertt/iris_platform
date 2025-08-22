# Para un MVP con clientes reales, recomiendo la opción #2: Memoria en Redis/Cache por las siguientes razones:

# ¿Por qué Redis para MVP?
# Ventajas críticas para MVP:
# Rapidez: Sub-milisegundo de latencia vs ~50-100ms de SQL
# Simplicidad: Solo agregar Redis, no cambiar estructura DB
# TTL automático: Se limpia solo, no necesitas gestión manual
# Escalabilidad: Funciona desde 10 hasta 10,000+ usuarios
# Costo-beneficio: Máximo impacto con mínima complejidad
# ***************************************************************************
# Perfecto para clientes reales porque:
# No compromete la experiencia: Respuestas instantáneas
# Robusto: Redis es muy estable en producción
# Fácil de debuggear: Puedes ver conversaciones con Redis CLI
# Backup natural: Si Redis falla, simplemente pierde contexto (no datos críticos)
# ***************************************************************************

# Solo necesitas agregar esto a tu código actual:
import redis
import json
from datetime import timedelta

# Cliente Redis global
redis_client = redis.Redis(host='localhost', port=6379, decode_responses=True)

# En handle_update(), antes del RAG pipeline:
conversation_key = f"conversation:{chat_id}:{bot_instance.business_id}"

# Obtener contexto
conversation_history = redis_client.get(conversation_key)
context = json.loads(conversation_history) if conversation_history else []

# Agregar mensaje actual
context.append({"role": "user", "content": user_message, "timestamp": time.time()})

# Mantener solo últimos 10 mensajes
context = context[-10:]

# Generar respuesta con contexto
conversation_context = "\n".join([f"{msg['role']}: {msg['content']}" for msg in context])
bot_response = await query_rag_pipeline(user_message, bot_instance.business_id, conversation_context)

# Guardar respuesta y actualizar cache
context.append({"role": "bot", "content": bot_response, "timestamp": time.time()})
redis_client.setex(conversation_key, timedelta(hours=24), json.dumps(context))

# Docker (recomendado para MVP)
# docker run -d --name redis -p 6379:6379 redis:alpine

# O instalación local
# Windows: descargar desde https://redis.io/download
# Ubuntu: sudo apt install redis-server