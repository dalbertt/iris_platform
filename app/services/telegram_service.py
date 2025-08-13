# /telegram_saas/app/services/telegram_service.py
# Este servicio se encarga de toda la comunicación con la API de Bot de Telegram.

import httpx
import asyncio
import os
from dotenv import load_dotenv
from app.services.rag_service import query_rag_pipeline
from dataclasses import dataclass
import logging

_logger = logging.getLogger(__name__)

# Carga las variables de entorno (especialmente el token del bot)
load_dotenv()

# Una cola asíncrona para manejar los límites de tasa de envío de mensajes.
# Todas las respuestas del bot se encolan aquí antes de ser enviadas.
message_queue = asyncio.Queue()

@dataclass
class BotConfig:
    token: str
    business_id: int
    name: str

# Configuracion de multiples Bots
BOT_CONFIGS = [
    BotConfig(
        token=os.getenv("TELEGRAM_BOT_TOKEN_BUSINESS_1"),
        business_id=1,
        name="Nexus"
    ),
    BotConfig(
        token=os.getenv("TELEGRAM_BOT_TOKEN_BUSINESS_2"),
        business_id=2,
        name="DanielPutupu"
    )
]

async def start_bot_polling(bot_config: BotConfig):
    """
    Inicia el proceso de Long Polling para un bot específico.
    """
    print(f"Iniciando Long Polling para {bot_config.name}...")

    telegram_api_url = f"https://api.telegram.org/bot{bot_config.token}"
    update_offset = 0

    async with httpx.AsyncClient(timeout=40) as client:
        while True:
            try:
                url = f"{telegram_api_url}/getUpdates"
                params = {"offset": update_offset, "timeout": 30}
                response = await client.get(url, params=params)
                response.raise_for_status()
                updates = response.json().get("result", [])

                if updates:
                    for update in updates:
                        await handle_update(update, bot_config.business_id, telegram_api_url)
                    update_offset = updates[-1]["update_id"] + 1
            except httpx.ReadTimeout:
                continue
            except httpx.HTTPError as e:
                print(f"Error al obtener actualizaciones: {e}")
                await asyncio.sleep(1)

async def handle_update(update: dict, business_id: int, telegram_api_url: str):
    """
    Procesa una única actualización (un mensaje) de Telegram con el business_id específico.
    """
    if "message" in update and "text" in update["message"]:
        chat_id = update["message"]["chat"]["id"]
        user_message = update["message"]["text"]
        # business_id = 1 # Placeholder: Deberías obtener esto de tu DB según el chat_id

        _logger.info(f"Mensaje para negocio {business_id} recibido de {chat_id}: {user_message}")

        # Aquí es donde la magia ocurre: llamas a tu pipeline RAG.
        # El pipeline buscará en el catálogo de productos y generará una respuesta.
        try:
            # Simulamos una llamada al servicio RAG
            bot_response = await query_rag_pipeline(user_message, business_id)
            await send_message(chat_id, bot_response, telegram_api_url)
        except Exception as e:
            _logger.error(f"Error al procesar con RAG: {e}")
            await send_message(chat_id, "Lo siento, he tenido un problema para procesar tu solicitud.", telegram_api_url)

async def send_message(chat_id: int, text: str, telegram_api_url: str):
    """
    Añade un mensaje a la cola de envío.
    No llama directamente a la API para evitar problemas de rate limiting.
    """
    await message_queue.put({"chat_id": chat_id, "text": text, "telegram_api_url": telegram_api_url})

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
            telegram_api_url = message["telegram_api_url"]

            async with httpx.AsyncClient() as client:
                # Preparamos la URL y los datos para el método sendMessage
                url = f"{telegram_api_url}/sendMessage"
                payload = {"chat_id": chat_id, "text": text, "parse_mode": "Markdown"}
                
                # Realizamos la petición POST
                response = await client.post(url, json=payload)
                response.raise_for_status() # Lanza una excepción si hay un error HTTP

                _logger.info(f"Mensaje enviado a {chat_id}: {text}")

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
                _logger.error(f"Error al enviar mensaje: {e}")
        except Exception as e:
            _logger.error(f"Error inesperado en el procesador de cola: {e}")

async def start_all_bots():
    """
    Inicia todos los bots de Telegram.
    """
    asyncio.create_task(process_message_queue())

    task = [
        asyncio.create_task(start_bot_polling(bot_config))
        for bot_config in BOT_CONFIGS
    ]

    # Esperamos a que todos los bots terminen (nunca en este caso)
    await asyncio.gather(*task)