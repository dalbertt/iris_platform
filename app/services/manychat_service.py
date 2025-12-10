"""
Servicio para interactuar con Manychat Send API
Permite enviar mensajes a usuarios de Instagram vía Manychat sin restricciones de timeout

Documentación: https://api.manychat.com/swagger#/Sending
"""

import httpx
import logging
import asyncio
from typing import Optional, Dict, List
from sqlalchemy.orm import Session
from app.models.business import Business

_logger = logging.getLogger(__name__)


class ManychatService:
    """
    Servicio para interactuar con Manychat Send API
    
    Permite enviar mensajes de texto, múltiples mensajes con delay,
    y mensajes con quick replies (botones de respuesta rápida)
    """
    
    BASE_URL = "https://api.manychat.com/fb"
    
    def __init__(self):
        # Cliente HTTP se crea por request para usar async context
        pass
    
    async def send_text_message(
        self,
        subscriber_id: str,
        message: str,
        business_id: int,
        db: Session
    ) -> bool:
        """
        Envía mensaje de texto a usuario en Instagram vía Manychat
        
        Args:
            subscriber_id: ID del usuario en Manychat (viene en webhook como user_id)
            message: Texto a enviar (sin Markdown, Instagram no lo soporta)
            business_id: ID del negocio
            db: Sesión de base de datos
            
        Returns:
            True si se envió correctamente, False si falló
        """
        try:
            # Obtener business y validar API token
            business = db.query(Business).filter(Business.id == business_id).first()
            
            if not business:
                _logger.error(f"[Manychat] Business {business_id} no encontrado")
                return False
            
            if not business.manychat_api_token:
                _logger.error(f"[Manychat] Business '{business.name}' no tiene API token configurado")
                return False
            
            # Preparar payload según documentación de Manychat
            # Incluir message_tag para permitir envío después de 24h
            payload = {
                "subscriber_id": subscriber_id,
                "data": {
                    "version": "v2",
                    "content": {
                        "messages": [
                            {
                                "type": "text",
                                "text": message
                            }
                        ]
                    }
                },
                "message_tag": "ACCOUNT_UPDATE"  # Requerido si >24h sin interacción
            }
            
            # Enviar a Manychat Send API
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.BASE_URL}/sending/sendContent",
                    headers={
                        "Authorization": f"Bearer {business.manychat_api_token}",
                        "Content-Type": "application/json"
                    },
                    json=payload,
                    timeout=10.0
                )
                
                # Log de respuesta
                _logger.info(
                    f"[Manychat] Send API response: "
                    f"status={response.status_code}, "
                    f"subscriber={subscriber_id[:10]}..."
                )
                
                if response.status_code == 200:
                    _logger.info(f"[Manychat] ✅ Mensaje enviado exitosamente a {subscriber_id}")
                    return True
                else:
                    _logger.error(
                        f"[Manychat] ❌ Error enviando mensaje: "
                        f"status={response.status_code}, "
                        f"response={response.text}"
                    )
                    return False
        
        except httpx.TimeoutException:
            _logger.error(f"[Manychat] ⏱️ Timeout enviando a API de Manychat")
            return False
        
        except Exception as e:
            _logger.error(f"[Manychat] ❌ Error inesperado: {e}", exc_info=True)
            return False
    
    async def send_multiple_messages(
        self,
        subscriber_id: str,
        messages: List[str],
        business_id: int,
        db: Session,
        delay_between_messages: float = 0.5
    ) -> bool:
        """
        Envía múltiples mensajes con delay entre ellos (simular typing)
        
        Args:
            subscriber_id: ID del usuario
            messages: Lista de mensajes a enviar
            business_id: ID del negocio
            db: Sesión de base de datos
            delay_between_messages: Segundos de espera entre mensajes
            
        Returns:
            True si TODOS se enviaron correctamente
        """
        if not messages:
            _logger.warning("[Manychat] Lista de mensajes vacía")
            return False
        
        success_count = 0
        
        for idx, message in enumerate(messages):
            # Enviar mensaje
            success = await self.send_text_message(
                subscriber_id=subscriber_id,
                message=message,
                business_id=business_id,
                db=db
            )
            
            if success:
                success_count += 1
            else:
                _logger.warning(f"[Manychat] Falló envío de mensaje {idx + 1}/{len(messages)}")
            
            # Delay entre mensajes (excepto el último)
            if idx < len(messages) - 1:
                await asyncio.sleep(delay_between_messages)
        
        _logger.info(f"[Manychat] Enviados {success_count}/{len(messages)} mensajes")
        return success_count == len(messages)
    
    async def send_with_quick_replies(
        self,
        subscriber_id: str,
        message: str,
        quick_replies: List[Dict[str, str]],
        business_id: int,
        db: Session
    ) -> bool:
        """
        Envía mensaje con botones de respuesta rápida
        
        Args:
            subscriber_id: ID del usuario
            message: Texto del mensaje
            quick_replies: Lista de botones, ej: [{"title": "Sí", "payload": "YES"}]
            business_id: ID del negocio
            db: Sesión de base de datos
            
        Returns:
            True si se envió correctamente
        """
        try:
            business = db.query(Business).filter(Business.id == business_id).first()
            
            if not business or not business.manychat_api_token:
                return False
            
            # Formato de quick replies según Manychat API
            formatted_replies = []
            for reply in quick_replies:
                formatted_replies.append({
                    "type": "node",
                    "caption": reply.get("title", ""),
                    "target": reply.get("payload", "")  # Puede ser node ID o texto
                })
            
            payload = {
                "subscriber_id": subscriber_id,
                "data": {
                    "version": "v2",
                    "content": {
                        "messages": [
                            {
                                "type": "text",
                                "text": message,
                                "quick_replies": formatted_replies
                            }
                        ]
                    }
                },
                "message_tag": "ACCOUNT_UPDATE"  # Requerido si >24h sin interacción
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.BASE_URL}/sending/sendContent",
                    headers={
                        "Authorization": f"Bearer {business.manychat_api_token}",
                        "Content-Type": "application/json"
                    },
                    json=payload,
                    timeout=10.0
                )
                
                if response.status_code == 200:
                    _logger.info(f"[Manychat] ✅ Quick replies enviados exitosamente")
                    return True
                else:
                    _logger.error(f"[Manychat] ❌ Error enviando quick replies: {response.text}")
                    return False
        
        except Exception as e:
            _logger.error(f"[Manychat] Error enviando quick replies: {e}")
            return False


# Instancia global
manychat_service = ManychatService()
