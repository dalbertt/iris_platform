"""
Esquemas Pydantic para Chat WebApp
Validación de datos para endpoints del chat web
"""

from datetime import datetime
from typing import Any, Dict, Optional, List
from pydantic import BaseModel, Field, validator
from enum import Enum


class MessageRole(str, Enum):
    """Roles de mensajes en la conversación"""
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class ChatMessageRequest(BaseModel):
    """Esquema para enviar mensaje desde el chat web"""
    business_id: int = Field(..., description="ID del negocio", gt=0)
    session_id: str = Field(..., description="ID de sesión único del usuario", min_length=10, max_length=100)
    message: str = Field(..., description="Mensaje del usuario", min_length=1, max_length=2000)
    
    @validator('message')
    def validate_message_not_empty(cls, v):
        """Validar que el mensaje no sea solo espacios en blanco"""
        if not v or not v.strip():
            raise ValueError('El mensaje no puede estar vacío')
        return v.strip()


class ChatMessage(BaseModel):
    """Mensaje individual en el historial"""
    role: MessageRole = Field(..., description="Rol del mensaje (user/assistant)")
    content: str = Field(..., description="Contenido del mensaje")
    timestamp: datetime = Field(..., description="Timestamp del mensaje")
    message_id: Optional[str] = Field(None, description="ID único del mensaje")


class ChatMessageResponse(BaseModel):
    """Respuesta del chatbot a un mensaje"""
    response: str = Field(..., description="Respuesta del asistente")
    timestamp: datetime = Field(..., description="Timestamp de la respuesta")
    message_id: str = Field(..., description="ID único del mensaje")
    conversation_ended: bool = Field(default=False, description="Indica si la conversación ha terminado")
    messages: Optional[List[Dict[str, Any]]] = Field(None, description="Lista estructurada de mensajes (para renderizado tipado en el frontend)")


class ChatHistoryResponse(BaseModel):
    """Historial completo de conversación"""
    session_id: str = Field(..., description="ID de la sesión")
    business_id: int = Field(..., description="ID del negocio")
    messages: List[ChatMessage] = Field(default=[], description="Lista de mensajes")
    total_messages: int = Field(..., description="Total de mensajes en la conversación")
    created_at: Optional[datetime] = Field(None, description="Inicio de la conversación")
    last_activity: Optional[datetime] = Field(None, description="Última actividad")


class ChatSessionInfo(BaseModel):
    """Información básica de la sesión de chat"""
    session_id: str = Field(..., description="ID de la sesión")
    business_id: int = Field(..., description="ID del negocio")
    business_name: str = Field(..., description="Nombre del negocio")
    business_logo: Optional[str] = Field(None, description="URL del logo del negocio")
    welcome_message: str = Field(..., description="Mensaje de bienvenida")
    created_at: datetime = Field(..., description="Timestamp de creación de la sesión")
