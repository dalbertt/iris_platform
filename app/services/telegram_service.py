# /telegram_saas/app/services/telegram_service.py
# Este servicio se encarga de toda la comunicación con la API de Bot de Telegram.

import httpx
import asyncio
import os
from dotenv import load_dotenv
from app.services.rag_service import query_rag_pipeline

# Carga las variables de entorno (especialmente el token del bot)
load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

if not TELEGRAM_BOT_TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN no está configurado.")

TELEGRAM_API_URL = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"

# Una cola asíncrona para manejar los límites de tasa de envío de mensajes.
# Todas las respuestas del bot se encolan aquí antes de ser enviadas.
message_queue = asyncio.Queue()

async def send_message(chat_id: int, text: str):
    """
    Añade un mensaje a la cola de envío.
    No llama directamente a la API para evitar problemas de rate limiting.
    """
    await message_queue.put({"chat_id": chat_id, "text": text})

async def process_message_queue():
    """
    Worker que consume mensajes de la cola y los envía a Telegram
    a una velocidad controlada para respetar los límites de la API.
    """
    while True:
        try:
            message = await message_queue.get()
            chat_id = message["chat_id"]
            text = message["text"]

            async with httpx.AsyncClient() as client:
                # Preparamos la URL y los datos para el método sendMessage
                url = f"{TELEGRAM_API_URL}/sendMessage"
                payload = {"chat_id": chat_id, "text": text, "parse_mode": "Markdown"}
                
                # Realizamos la petición POST
                response = await client.post(url, json=payload)
                response.raise_for_status() # Lanza una excepción si hay un error HTTP

                print(f"Mensaje enviado a {chat_id}: {text}")

            # Pausa para respetar el límite de tasa de Telegram (ej. 1 mensaje por segundo)
            await asyncio.sleep(1)
            message_queue.task_done()

        except httpx.HTTPStatusError as e:
            # Manejo de errores, especialmente el 429 Too Many Requests
            if e.response.status_code == 429:
                retry_after = int(e.response.headers.get("Retry-After", 5))
                print(f"Rate limit alcanzado. Reintentando en {retry_after} segundos.")
                await asyncio.sleep(retry_after)
                # Volvemos a poner el mensaje en la cola para reintentarlo
                await message_queue.put(message)
            else:
                print(f"Error al enviar mensaje: {e}")
        except Exception as e:
            print(f"Error inesperado en el procesador de cola: {e}")


async def handle_update(update: dict):
    """
    Procesa una única actualización (un mensaje) de Telegram.
    """
    if "message" in update and "text" in update["message"]:
        chat_id = update["message"]["chat"]["id"]
        user_message = update["message"]["text"]
        business_id = 1 # Placeholder: Deberías obtener esto de tu DB según el chat_id

        print(f"Mensaje recibido de {chat_id}: {user_message}")

        # Aquí es donde la magia ocurre: llamas a tu pipeline RAG.
        # El pipeline buscará en el catálogo de productos y generará una respuesta.
        try:
            # Simulamos una llamada al servicio RAG
            bot_response = await query_rag_pipeline(user_message, business_id)
            await send_message(chat_id, bot_response)
        except Exception as e:
            print(f"Error al procesar con RAG: {e}")
            await send_message(chat_id, "Lo siento, he tenido un problema para procesar tu solicitud.")


async def start_long_polling():
    """
    Implementa el método de Long Polling para obtener actualizaciones de Telegram.
    Este método es ideal para desarrollo y el MVP.
    """
    print("Iniciando Long Polling...")
    # Iniciamos el worker de la cola de mensajes en segundo plano
    asyncio.create_task(process_message_queue())
    
    update_offset = 0
    async with httpx.AsyncClient(timeout=40) as client:
        while True:
            try:
                url = f"{TELEGRAM_API_URL}/getUpdates"
                # Usamos un timeout largo y un offset para recibir solo mensajes nuevos.
                params = {"offset": update_offset, "timeout": 30}
                response = await client.get(url, params=params)
                response.raise_for_status()
                updates = response.json().get("result", [])

                if updates:
                    for update in updates:
                        await handle_update(update)
                    # Actualizamos el offset para no procesar los mismos mensajes de nuevo.
                    update_offset = updates[-1]["update_id"] + 1

            except httpx.ReadTimeout:
                # Esto es normal en long polling, simplemente continuamos.
                continue
            except Exception as e:
                print(f"Error en el bucle de long polling: {e}")
                # Esperamos un poco antes de reintentar en caso de error de red.
                await asyncio.sleep(5)
