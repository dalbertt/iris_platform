import os
import tempfile
import httpx
import aiofiles
from typing import Optional, Tuple
from openai import AsyncOpenAI
from ..config import settings
import logging

_logger = logging.getLogger(__name__)

class AudioService:
    def __init__(self):
        self.openai_client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.max_duration = int(os.getenv("MAX_AUDIO_DURATION_SECONDS", "120"))
        self.max_file_size = int(os.getenv("MAX_AUDIO_FILE_SIZE_MB", "25")) * 1024 * 1024
        self.temp_dir = os.getenv("TEMP_AUDIO_DIR", "./temp_audio")
        
        # Crear directorio temporal si no existe
        os.makedirs(self.temp_dir, exist_ok=True)
    
    async def download_telegram_file(self, file_id: str, telegram_api_url: str) -> Optional[str]:
        """Descarga archivo de audio desde Telegram y retorna ruta local"""
        try:
            # 1. Obtener información del archivo
            async with httpx.AsyncClient() as client:
                file_info_url = f"{telegram_api_url}/getFile"
                file_response = await client.post(file_info_url, json={"file_id": file_id})
                file_response.raise_for_status()
                file_data = file_response.json()
                
                if not file_data.get("ok"):
                    _logger.error(f"Error obteniendo info del archivo: {file_data}")
                    return None
                
                file_path = file_data["result"]["file_path"]
                file_size = file_data["result"]["file_size"]
                
                # Validar tamaño
                if file_size > self.max_file_size:
                    _logger.warning(f"Archivo muy grande: {file_size} bytes")
                    return None
            
            # 2. Descargar archivo
            download_url = f"https://api.telegram.org/file/bot{telegram_api_url.split('bot')[1]}/{file_path}"
            
            # Crear nombre de archivo temporal único
            file_extension = os.path.splitext(file_path)[1] or ".oga"
            temp_file_path = os.path.join(self.temp_dir, f"{file_id}{file_extension}")
            
            async with httpx.AsyncClient() as client:
                download_response = await client.get(download_url)
                download_response.raise_for_status()
                
                async with aiofiles.open(temp_file_path, "wb") as f:
                    await f.write(download_response.content)
            
            _logger.info(f"Archivo descargado: {temp_file_path}")
            return temp_file_path
            
        except Exception as e:
            _logger.error(f"Error descargando archivo de Telegram: {e}")
            return None
    
    async def transcribe_with_whisper(self, audio_file_path: str, language: str = "es") -> Optional[str]:
        """Transcribe audio usando OpenAI Whisper API"""
        try:
            with open(audio_file_path, "rb") as audio_file:
                transcription = await self.openai_client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file,
                    language=language,  # Opcional: especificar idioma
                    response_format="text"
                )
                
                transcribed_text = transcription.strip()
                _logger.info(f"Transcripción completada: '{transcribed_text[:100]}...'")
                return transcribed_text
                
        except Exception as e:
            _logger.error(f"Error en transcripción Whisper: {e}")
            return None
    
    async def cleanup_temp_files(self, file_path: str):
        """Elimina archivo temporal después de procesamiento"""
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                _logger.info(f"Archivo temporal eliminado: {file_path}")
        except Exception as e:
            _logger.error(f"Error eliminando archivo temporal: {e}")
    
    def validate_audio_duration(self, duration: int) -> bool:
        """Valida si la duración del audio está dentro de límites"""
        return duration <= self.max_duration
    
    async def process_telegram_audio(self, audio_info: dict, telegram_api_url: str, 
                                   audio_type: str = "voice") -> Tuple[Optional[str], Optional[str]]:
        """
        Procesa audio desde Telegram (voice o audio message)
        Retorna: (transcribed_text, error_message)
        """
        try:
            file_id = audio_info["file_id"]
            duration = audio_info.get("duration", 0)
            file_size = audio_info.get("file_size", 0)
            
            # Validaciones
            if not self.validate_audio_duration(duration):
                return None, f"⚠️ Audio muy largo ({duration}s). Máximo {self.max_duration}s permitidos."
            
            if file_size > self.max_file_size:
                max_mb = self.max_file_size / (1024 * 1024)
                return None, f"⚠️ Archivo muy grande ({file_size/(1024*1024):.1f}MB). Máximo {max_mb}MB permitidos."
            
            # Descargar archivo
            temp_file_path = await self.download_telegram_file(file_id, telegram_api_url)
            if not temp_file_path:
                return None, "❌ Error descargando el archivo de audio."
            
            # Transcribir
            transcribed_text = await self.transcribe_with_whisper(temp_file_path)
            
            # Limpiar archivo temporal
            await self.cleanup_temp_files(temp_file_path)
            
            if not transcribed_text:
                return None, "❌ No pude procesar el audio. Intenta enviar un mensaje de texto."
            
            return transcribed_text, None
            
        except Exception as e:
            _logger.error(f"Error procesando audio de Telegram: {e}")
            return None, "❌ Error interno procesando el audio."

# Instancia global del servicio
audio_service = AudioService()