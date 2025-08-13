# /telegram_saas/app/services/rag_service.py
# Contiene la lógica del pipeline de Generación Aumentada por Recuperación (RAG).
# Esta es una simulación y debe ser reemplazada con tu implementación real de LangChain.
import logging

logging.basicConfig(level=logging.INFO)
_logger = logging.getLogger(__name__)

# --- SIMULACIÓN DE BASE DE DATOS Y RAG ---
# En un sistema real, esto usaría LangChain, ChromaDB/Pinecone y un LLM como GPT u otro.

# Simulación de un catálogo de productos en memoria
mock_product_catalog = {
    1: [ # business_id = 1
        "Camisa de algodón para hombre. Color: azul. Talla: M. Manga corta. Ideal para el verano. Precio: $25.00",
        "Pantalón de mezclilla para mujer. Color: negro. Talla: 38. Corte ajustado. Precio: $45.00",
        "Zapatillas deportivas unisex. Color: blanco. Talla: 42. Suela de goma. Perfectas para correr. Precio: $80.00",
        "Gorra de béisbol con logo. Color: rojo. Ajustable. Material: Poliéster. Precio: $15.00"
    ],
    2: [ # business_id = 2
        "Camisa de algodón para hombre. Color: azul. Talla: M. Manga corta. Ideal para el verano. Precio: $25.00",
        "Pantalón de mezclilla para mujer. Color: negro. Talla: 38. Corte ajustado. Precio: $45.00",
        "Zapatillas deportivas unisex. Color: blanco. Talla: 42. Suela de goma. Perfectas para correr. Precio: $80.00",
        "Gorra de béisbol con logo. Color: rojo. Ajustable. Material: Poliéster. Precio: $15.00"
    ]
}

async def retrieve_from_vector_db(query: str, business_id: int) -> list[str]:
    """
    Simula la recuperación de documentos relevantes de una base de datos vectorial.
    Busca palabras clave simples en el catálogo simulado.
    """
    print(f"Buscando '{query}' en el catálogo del negocio {business_id}...")
    _logger.info(f"Buscando '{query}' en el catálogo del negocio {business_id}...")
    if business_id not in mock_product_catalog:
        return []
    
    # Lógica de búsqueda muy simple para la simulación
    relevant_docs = [
        doc for doc in mock_product_catalog[business_id] 
        if any(word.lower() in doc.lower() for word in query.split())
    ]
    print(f"Documentos recuperados: {relevant_docs}")
    return relevant_docs

async def generate_response_with_llm(query: str, context_docs: list[str]) -> str:
    """
    Simula la generación de una respuesta por parte de un LLM, usando el contexto.
    """
    if not context_docs:
        return "Lo siento, no pude encontrar información sobre lo que buscas en nuestro catálogo. ¿Puedo ayudarte con otra cosa?"

    # Simulación de la construcción de un prompt para el LLM
    context = "\n".join(f"- {doc}" for doc in context_docs)
    prompt = f"""
    Eres un asistente de ventas amigable y servicial.
    Basado EXCLUSIVAMENTE en la siguiente información de nuestro catálogo, responde la pregunta del cliente.
    No inventes información que no esté aquí.

    Contexto del Catálogo:
    {context}

    Pregunta del Cliente: "{query}"

    Respuesta:
    """
    print(f"--- PROMPT SIMULADO PARA EL LLM ---\n{prompt}\n---------------------------------")
    
    # Lógica de generación de respuesta muy simple para la simulación
    # En un caso real, aquí se haría la llamada a la API de OpenAI, Anthropic, etc.
    if "camisa" in query.lower():
        return "¡Claro! Tenemos una camisa de algodón para hombre color azul a $25.00. Es de manga corta, ideal para el verano. ¿Te gustaría saber algo más sobre ella?"
    elif "precio" in query.lower() and "zapatillas" in query.lower():
        return "Las zapatillas deportivas cuestan $80.00. Son unisex y perfectas para correr."
    else:
        # Respuesta genérica basada en el primer documento encontrado
        return f"Encontré esto que podría interesarte: {context_docs[0]}. ¿Te sirve esta información?"


async def query_rag_pipeline(query: str, business_id: int) -> str:
    """
    Orquesta el pipeline RAG completo: Recuperar, Aumentar, Generar.
    """
    # 1. Recuperación (Retrieve)
    relevant_documents = await retrieve_from_vector_db(query, business_id)

    # 2. Aumentación (Augment) y Generación (Generate)
    final_response = await generate_response_with_llm(query, relevant_documents)
    
    return final_response
