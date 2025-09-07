from app.models.business import Business
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_core.documents import Document
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma

from ..database import get_database
from ..models.product import Product, ProductStatus

from dotenv import load_dotenv
from typing import List
import logging
import os

logging.basicConfig(level=logging.INFO)
_logger = logging.getLogger(__name__)

load_dotenv()

class RAGService:
    def __init__(self):
        openai_key = os.getenv("OPENAI_API_KEY")

        _logger.info(f"Variables de entorno disponibles: {list(os.environ.keys())}")
        _logger.info(f"OPENAI_API_KEY existe: {'OPENAI_API_KEY' in os.environ}")

        if openai_key:
            self.embeddings = OpenAIEmbeddings(
                openai_api_key=openai_key,
                model="text-embedding-3-small",
                chunk_size=1000,
                max_retries=2
                )
            self.llm = ChatOpenAI(
                temperature=0.3, openai_api_key=openai_key,
                model="gpt-4o-mini",
                max_tokens=1200,
                timeout=30,
                max_retries=2
                )
        else:
            self.embeddings = None
            self.llm = None

        self.vector_stores = {} # Cache de vector stores por business_id

    def _create_product_document(self, product: Product) -> str:
        doc_sections = [
            f"Producto: {product.name}",
            f"Precio base: ${product.price}",
            f"Estado: {product.status.value}"
        ]
        
        if product.description:
            doc_sections.append(f"Descripción: {product.description}")
        
        # Información estructurada para mejor matching
        if product.attributes:
            attributes_text = "Características: " + ", ".join([
                f"{key}: {value}" for key, value in product.attributes.items()
            ])
            doc_sections.append(attributes_text)

        if product.variants and len(product.variants) > 0:
            doc_sections.append("Variantes disponibles:")
            for i, variant in enumerate(product.variants, start=1):
                variant_info = f"  Variante {i}:"

                if variant.get("sku"):
                    variant_info += f" SKU: {variant['sku']};"

                if variant.get("price"):
                    variant_info += f" Precio: ${variant['price']};"

                if variant.get("stock_quantity") is not None:
                    variant_info += f" Stock: {variant['stock_quantity']};"

                if variant.get("attributes"):
                    attributes = variant['attributes']
                    attr_text = ", ".join([f"{k}: {v}" for k, v in attributes.items()])
                    variant_info += f" Atributos: {attr_text};"

                # Limpiar coma final si existe
                variant_info = variant_info.rstrip(",")
                doc_sections.append(variant_info)

        if product.tags:
            doc_sections.append(f"Categorías: {', '.join(product.tags)}")
            
        if product.keywords:
            doc_sections.append(f"Palabras clave: {', '.join(product.keywords)}")

        return "\n".join(doc_sections)

    def _create_business_document(self, business: Business) -> str:
        """Convierte un negocio de SQL a texto para embeddings"""
        doc_text = f"""
        Negocio: {business.name}
        Tipo de negocio: {business.business_type.value}
        Descripción: {business.description or 'Sin descripción'}
        Email de contacto: {business.email}
        Teléfono: {business.phone or 'No disponible'}
        Dirección: {business.address or 'No especificada'}
        """

        return doc_text.strip()
    
    def create_vector_store(self, business_id: int):
        vector_store_key = f"business_{business_id}"
        persist_directory = f"./chroma_db/business_{business_id}"

        # Si no hay OpenAI key retornar None temprano
        if not self.embeddings:
            _logger.warning("No se ha configurado OpenAI API Key. No se puede cargar el vector store.")
            return None
        
        # Crear directorio persistente si no existe
        if not os.path.exists(persist_directory):
            _logger.info(f"ChromaDB no existe para negocio {business_id}. Creando automáticamente...")
            os.makedirs(persist_directory)

        try:
            vector_store = Chroma(
                embedding_function=self.embeddings,
                persist_directory=persist_directory,
                collection_metadata={
                    "hnsw:space": "cosine", # Mejor para similitud semantica
                    "hnsw:construction_ef": 200, # Mejor calidad de construccion
                    "hnsw:M": 16, # balance entre precision y velocidad
                }
            )
            self.vector_stores[vector_store_key] = vector_store
            _logger.info(f"ChromaDB creado para negocio {business_id}")
            return vector_store
        except Exception as e:
            _logger.info(f"Error creando ChromaDB para negocio {business_id}: {e}")
            return None

    def get_vector_store(self, business_id: int):
        """Obtiene o crea el vector store para un negocio"""
        vector_store_key = f"business_{business_id}"
        
        if vector_store_key not in self.vector_stores:
            return self.create_vector_store(business_id)

        return self.vector_stores[vector_store_key]
    
    def sync_business_to_vector_db(self, business: Business):
        """Sincroniza un negocio al vector DB"""
        vector_store = self.get_vector_store(business.id)

        if not vector_store:
            return None

        try:
            existing_docs = vector_store.get(
                where={"$and": [{"business_id": {"$eq": business.id}}, {"type": {"$eq": "business"}}]}
            )

            if existing_docs and existing_docs['ids']:
                vector_store.delete(ids=existing_docs['ids'])
                _logger.info(f"Eliminados {len(existing_docs['ids'])} documentos existentes del negocio {business.id}")

            # Crear documento para el negocio
            doc_text = self._create_business_document(business)
            document = Document(
                page_content=doc_text,
                metadata={
                    "type": "business",
                    "business_id": business.id,
                    "name": business.name,
                    "business_type": business.business_type.value
                }
            )

            # Crear chunks si es necesario
            text_splitter = RecursiveCharacterTextSplitter(
                chunk_size=1000,
                chunk_overlap=100
            )
            split_documents = text_splitter.split_documents([document])

            # Agregar al vector store
            vector_store.add_documents(split_documents)
            _logger.info(f"Negocio {business.id} sincronizado a vector DB")

        except Exception as e:
            _logger.info(f"Error sincronizando negocio {business.id}: {e}")
    
    def sync_product_to_vector_db(self, product: Product):
        """Sincroniza un producto individual al vector DB"""
        _logger.info(f"Sincronizando producto {product.name} al vector DB...")
        vector_store = self.get_vector_store(product.business_id)
        
        if not vector_store:
            _logger.warning(f"No se encontró un vector store para el negocio {product.business_id}. No se puede sincronizar el producto.")
            return None

        try:
            existing_docs = vector_store.get(
                where={"$and": [{"product_id": {"$eq": product.id}}, {"type": {"$eq": "product"}}]}
            )

            if existing_docs and existing_docs['ids']:
                vector_store.delete(ids=existing_docs['ids'])
                _logger.info(f"Eliminados {len(existing_docs['ids'])} documentos existentes del producto {product.id}")

            # Crear documento para el producto
            doc_text = self._create_product_document(product)

            metadata = {
                "type": "product",
                "product_id": product.id,
                "business_id": product.business_id,
                "name": product.name,
                "price": float(product.price),
            }

            if product.variants and len(product.variants) > 0:
                metadata["has_variants"] = True
                metadata["variant_count"] = len(product.variants)

                variant_skus = [v.get("sku", "N/A") for v in product.variants if v.get("sku")]
                if variant_skus:
                    metadata["variant_skus"] = variant_skus

                variant_prices = [float(v.get("price", 0)) for v in product.variants if v.get("price") is not None]
                if variant_prices:
                    metadata["min_variant_prices"] = min(variant_prices)
                    metadata["max_variant_prices"] = max(variant_prices)
            else:
                metadata["has_variants"] = False
                metadata["variant_count"] = 0

            if product.sku:
                metadata["sku"] = product.sku

            document = Document(
                page_content=doc_text,
                metadata=metadata
            )
            
            # Crear chunks si es necesario
            text_splitter = RecursiveCharacterTextSplitter(
                chunk_size=1000,
                chunk_overlap=100
            )
            split_documents = text_splitter.split_documents([document])

            # Agregar al vector store
            vector_store.add_documents(split_documents)
            _logger.info(f"Producto {product.id} sincronizado a vector DB")
            
        except Exception as e:
            _logger.info(f"Error sincronizando producto {product.id}: {e}")

    def remove_product_from_vector_db(self, product_id: int, business_id: int):
        """Elimina un producto del vector DB"""
        vector_store = self.get_vector_store(business_id)
        
        if not vector_store:
            return None

        try:
            existing_docs = vector_store.get(
                where={"product_id": product_id}
            )

            if existing_docs and existing_docs['ids']:
                vector_store.delete(ids=existing_docs['ids'])
                _logger.info(f"Producto {product_id} eliminado del vector DB")
            else:
                _logger.info(f"No se encontraron documentos para eliminar del producto {product_id}")
                
        except Exception as e:
            _logger.info(f"Error eliminando producto {product_id} del vector DB: {e}")

    def remove_business_from_vector_db(self, business_id: int):
        """Elimina un negocio del vector DB"""
        vector_store = self.get_vector_store(business_id)

        if not vector_store:
            return None

        try:
            existing_docs = vector_store.get(
                where={"business_id": business_id}
            )

            if existing_docs and existing_docs['ids']:
                vector_store.delete(ids=existing_docs['ids'])
                _logger.info(f"Negocio {business_id} eliminado del vector DB")
            else:
                _logger.info(f"No se encontraron documentos para eliminar del negocio {business_id}")

        except Exception as e:
            _logger.info(f"Error eliminando negocio {business_id} del vector DB: {e}")
    
    async def retrieve_from_vector_db(self, query: str, business_id: int, k: int = 5) -> list[Document]:
        """
        Recupera datos relevantes de ChromaDB
        """
        _logger.info(f"Buscando '{query}' en el catálogo del negocio {business_id}...")
        
        vector_store = self.get_vector_store(business_id)

        if not vector_store:
            _logger.warning(f"No se encontró un vector store para el negocio {business_id}.")
            return []
        
        try:
            # Busqueda por similitud semantica real
            relevant_docs = vector_store.similarity_search(query, k=k, filter={"business_id": business_id})
            _logger.info(f"Recuperados {len(relevant_docs)} documentos para query: '{query}'")
            return relevant_docs[:k]
        
        except Exception as e:
            _logger.info(f"Error en búsqueda vectorial: {e}")
            return []
    
    async def _generate_fallback_response(self, context_docs: List[Document]) -> str:
        """Respuesta de fallback cuando no hay LLM disponible"""
        if not context_docs:
            return "Lo siento, no encontré información sobre eso en nuestro catálogo."
        
    async def generate_response_with_llm(self, query: str, llm: any, context_docs: List[Document], conversation_context: str = "") -> str:

        # Formatear documentos de contexto de manera clara
        formatted_context = ""
        if context_docs:
            formatted_context = "\n\n".join([
                f"📋 {doc.page_content}" for doc in context_docs[:5]
            ])

        prompt = f"""Eres Iris, asistente de ventas, amigable y profesional.

                🗨️ CONTEXTO DE LA CONVERSACIÓN:
                {conversation_context if conversation_context else "Nueva conversación - Saluda al cliente"}

                📦 INFORMACIÓN DEL NEGOCIO DISPONIBLES:
                {formatted_context if formatted_context else "NO HAY INFORMACIÓN DEL NEGOCIO DISPONIBLE"}

                ❓ CONSULTA DEL CLIENTE: "{query}"

                🚨 REGLAS ESTRICTAS - DEBES CUMPLIRLAS SIEMPRE:
                1. SOLO usa información que esté explícitamente en las secciones "INFORMACIÓN DEL NEGOCIO DISPONIBLE" y "CONTEXTO DE LA CONVERSACIÓN"
                2. NUNCA inventes productos, precios, marcas o especificaciones
                3. NO brindes información que no esté en el contexto proporcionado
                4. Si hay contexto de conversación, NO saludes - responde directamente.
                5. SOLO saluda si es una "Nueva conversación"

                📋 INSTRUCCIONES DE RESPUESTA:
                • Responde en máximo 200 palabras
                • Usa formato claro con saltos de línea y emojis apropiados
                • Si es nueva conversación: Saludo + respuesta
                • Si hay contexto previo: Respuesta directa sin saludo
                • Menciona precios específicos SOLO si están en el contexto
                • Si hay múltiples productos, usa listas con viñetas
                • Mantén tono conversacional pero profesional
                • Si no tienes información específica, ofrece mostrar lo que SÍ tienes disponible
                • SI CONSIDERAS QUE TIENES TODA LA INFORMACION NECESARIA (producto o servicios, precios, informacion necesaria del cliente), INVITA AL CLIENTE A USAR EL BOTON DE "REALIZAR PEDIDO" PARA FINALIZAR EL PROCESO DE VENTA

                🚨 CRITERIOS PARA SUGERIR "REALIZAR PEDIDO":
                ✅ Cliente mencionó producto o servicio específico disponible
                ✅ Cliente indicó cantidad (explícita o implícita: "quiero", "me interesa comprar")
                ✅ Se tiene en contexto información del cliente (nombre, teléfono, dirección)

                ❌ NO sugerir si falta información clave o cliente solo está consultando

                💬 EJEMPLOS DE FORMATO CORRECTO:

                Ejemplo 1 - NUEVA CONVERSACIÓN con productos:
                Cliente: "¿Qué zapatos tienen?"
                Contexto: "Nueva conversación - Saluda al cliente"
                Iris: "¡Hola! 👋 

                Tenemos disponibles:
                • Zapatillas deportivas rojas - $45.00

                ¿Te interesa conocer más detalles sobre este modelo? 👟"

                Ejemplo 2 - CONVERSACIÓN EN CURSO:
                Cliente: "¿Y tienen en talla 9?"
                Contexto: "Producto: Zapatillas deportivas rojas - Precio: $45.00 - Talla: 8,9,10"
                Iris: "Las zapatillas deportivas rojas están disponibles en las siguientes tallas según nuestro inventario:
                • Talla 8, 9 y 10"

                Ejemplo 2 - SIN productos en contexto:
                Cliente: "¿Tienen audífonos?"
                Contexto: "NO HAY INFORMACIÓN DEL NEGOCIO DISPONIBLE"
                Iris: "No tenemos audífonos en nuestro catálogo actual. 

                ¿Te gustaría que te muestre qué otros productos sí tenemos disponibles? Estaré encantado de ayudarte a encontrar algo que te pueda interesar. 🛍️"

                IMPORTANTE:
                - Si el contexto dice "Nueva conversación", incluye saludo
                - Si hay contexto de conversación previa, NO saludes 
                - Si el contexto dice "NO HAY INFORMACIÓN DEL NEGOCIO DISPONIBLE" o está vacío, NO inventes ningún producto.

                RESPUESTA DE IRIS:"""

        try:
            _logger.info(f"Prompt enviado: {prompt}")
            response = llm.invoke(prompt)
            return response.content.strip()
        except Exception as e:
            _logger.info(f"Error en generación de respuesta: {e}")
            return await self._generate_fallback_response(context_docs)

# Instancia global del servicio RAG
rag_service = RAGService()

async def query_rag_pipeline(query: str, business_id: int, conversation_context: str) -> str:
    """
    Orquesta el pipeline RAG completo: Recuperar, Aumentar, Generar.
    """
    # Recuperación (Retrieve)
    relevant_documents = await rag_service.retrieve_from_vector_db(query, business_id)
    
    if rag_service.llm:
        # Generacion con texto aumentado
        final_response = await rag_service.generate_response_with_llm(query, rag_service.llm, relevant_documents, conversation_context)

        return final_response
    
def initialize_vector_db_for_business(business_id: int):
    """Inicializa vector DB para un negocio (llamar al startup)"""
    db = next(get_database())
    try:
        business = db.query(Business).filter(Business.id == business_id).first()
        if business:
            # Sincronizar información del negocio
            rag_service.sync_business_to_vector_db(business)
            
            # Sincronizar productos activos
            products = db.query(Product).filter(
                Product.business_id == business_id,
                Product.status == ProductStatus.ACTIVE
            ).all()
            
            for product in products:
                rag_service.sync_product_to_vector_db(product)
                
            _logger.info(f"Vector DB inicializado para negocio {business_id} con {len(products)} productos")
        else:
            _logger.warning(f"No se encontró el negocio con ID {business_id}")
    except Exception as e:
        _logger.error(f"Error inicializando vector DB para negocio {business_id}: {e}")
    finally:
        db.close()

def sync_product_to_rag(product: Product):
    """Sincroniza producto individual al RAG (llamar al crear/actualizar)"""
    rag_service.sync_product_to_vector_db(product)

def sync_business_to_rag(business: Business):
    """Sincroniza negocio al RAG (llamar al crear/actualizar)"""
    rag_service.sync_business_to_vector_db(business)

def remove_product_from_rag(product_id: int, business_id: int):
    """Elimina producto del RAG (llamar al eliminar)"""
    rag_service.remove_product_from_vector_db(product_id, business_id)

def remove_business_from_rag(business_id: int):
    """Elimina negocio del RAG (llamar al eliminar)"""
    rag_service.remove_business_from_vector_db(business_id)
