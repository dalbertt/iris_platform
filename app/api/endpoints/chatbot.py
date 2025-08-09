# /telegram_saas/app/api/endpoints/chatbot.py
# Define los endpoints de la API REST. En este caso, un endpoint para pruebas.

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.services.rag_service import query_rag_pipeline

router = APIRouter()

class ChatQuery(BaseModel):
    """Modelo de datos para la entrada del endpoint de chat."""
    query: str
    business_id: int

@router.post("/chat")
async def chat_with_bot(chat_query: ChatQuery):
    """
    Este endpoint permite probar el pipeline RAG directamente a través de una API REST,
    sin necesidad de usar Telegram. Es muy útil para desarrollo y depuración.
    """
    try:
        response = await query_rag_pipeline(chat_query.query, chat_query.business_id)
        return {"response": response}
    except Exception as e:
        # Manejo de errores en caso de que el pipeline falle.
        raise HTTPException(status_code=500, detail=str(e))
