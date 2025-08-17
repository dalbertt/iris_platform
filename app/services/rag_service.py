from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_core.documents import Document
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma

from ..database import get_database
from ..models.product import Product, ProductStatus

from typing import List
import logging
import os

logging.basicConfig(level=logging.INFO)
_logger = logging.getLogger(__name__)

class RAGService:
    def __init__(self):
        openai_key = os.getenv("OPENAI_API_KEY")
        if openai_key:
            self.embeddings = OpenAIEmbeddings(
                openai_api_key=openai_key,
                model="text-embedding-3-small",
                chunk_size=1000,
                max_retries=2
                )
            self.llm = ChatOpenAI(
                temperature=0.7, openai_api_key=openai_key,
                model="gpt-3.5-turbo",
                max_tokens=150,
                timeout=30,
                max_retries=2
                )
        else:
            self.embeddings = None
            self.llm = None

        self.vector_stores = {} # Cache de vector stores por business_id

    def _create_product_document(self, product: Product) -> str:
        """Convierte un producto de SQL a texto para embeddings"""
        doc_text = f"""
        Producto: {product.name}
        Precio: ${product.price}
        Descripción: {product.description or 'Sin descripción'}
        SKU: {product.sku or 'N/A'}
        Estado: {product.status.value}
        """

        # Agregar atributos dinámicos
        if product.attributes:
            doc_text += "\nAtributos:\n"
            for key, value in product.attributes.items():
                doc_text += f"- {key}: {value}\n"

        # Agregar tags y keywords
        if product.tags:
            doc_text += f"Etiquetas: {', '.join(product.tags)}\n"
        
        if product.keywords:
            doc_text += f"Palabras clave: {', '.join(product.keywords)}\n"
            
        return doc_text.strip()
    
    def load_business_products_to_vector_db(self, business_id: int, force_reload: bool = False):
        """Carga productos de un negocio desde SQL a ChromaDB"""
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

        # Si ya está cargado y no es recarga forzada, retornar
        if vector_store_key in self.vector_stores and not force_reload:
            return self.vector_stores[vector_store_key]
        
        _logger.info(f"Cargando productos del negocio {business_id} a ChromaDB...")
        
        db = next(get_database())
        try:
            products = db.query(Product).filter(Product.business_id == business_id, Product.status == ProductStatus.ACTIVE).all()

            if not products:
                _logger.warning(f"No se encontraron productos para el negocio {business_id}.")
                return None
            
            # Convertir productos a documentos
            documents = []
            for product in products:
                doc_text = self._create_product_document(product)
                document = Document(
                    page_content=doc_text,
                    metadata={
                        "product_id": product.id,
                        "business_id": business_id,
                        "name": product.name,
                        "price": float(product.price),
                        "sku": product.sku
                    }
                )
                documents.append(document)

            # Crear chunks si es necesario
            text_splitter = RecursiveCharacterTextSplitter(
                chunk_size=1000, 
                chunk_overlap=100,
            )
            split_documents = text_splitter.split_documents(documents) 

            # Crear vector store en ChromaDB (local)
            persist_directory = f"./chroma_db/business_{business_id}"
            vector_store = Chroma.from_documents(
                documents=split_documents,
                embedding=self.embeddings,
                persist_directory=persist_directory
            )

            # Cache del vector store
            self.vector_stores[vector_store_key] = vector_store

            _logger.info(f"Cargados {len(documents)} productos a ChromaDB para negocio {business_id}")
            return vector_store
        except Exception as e:
            _logger.error(f"Error al cargar productos del negocio {business_id}: {e}")
            return None
        finally:
            db.close()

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
            relevant_docs = vector_store.similarity_search(query, k=k)
            _logger.info(f"Recuperados {len(relevant_docs)} documentos para query: '{query}'")
            return relevant_docs
        
        except Exception as e:
            _logger.error(f"Error en búsqueda vectorial: {e}")
            return []

    def get_vector_store(self, business_id: int):
            """Obtiene o crea el vector store para un negocio"""
            vector_store_key = f"business_{business_id}"
            
            if vector_store_key not in self.vector_stores:
                return self.load_business_products_to_vector_db(business_id)
            
            return self.vector_stores[vector_store_key]
    
# Instancia global del servicio RAG
rag_service = RAGService()

async def query_rag_pipeline(query: str, business_id: int) -> str:
    """
    Orquesta el pipeline RAG completo: Recuperar, Aumentar, Generar.
    """
    # 1. Recuperación (Retrieve)
    relevant_documents = await rag_service.retrieve_from_vector_db(query, business_id)

    # 2. Generacion de respuesta
    if rag_service.llm and relevant_documents:
        # Usar OpenAI real si está disponible
        context = [doc.page_content for doc in relevant_documents]

        prompt = f"""
        Eres un asistente de ventas amigable y servicial.
        Basado EXCLUSIVAMENTE en la siguiente información, responde la pregunta del cliente.
        No inventes información que no esté aquí.
        Al momento de responder no compartas información interna del negocio.

        Contexto:
        {context}

        Pregunta del Cliente: "{query}"

        Respuesta:
        """

        try:
            response = rag_service.llm.invoke(prompt)
            return response.content.strip()
        except Exception as e:
            _logger.error(f"Error en generación de respuesta: {e}")
            return await _generate_fallback_response(query, relevant_documents)
    else:
        return await _generate_fallback_response(query, relevant_documents)

async def _generate_fallback_response(query: str, context_docs: List[Document]) -> str:
    """Respuesta de fallback cuando no hay LLM disponible"""
    if not context_docs:
        return "Lo siento, no encontré información sobre eso en nuestro catálogo."