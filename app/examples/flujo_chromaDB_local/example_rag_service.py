import logging
import os
from typing import List, Dict
from sqlalchemy.orm import Session
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_openai import OpenAI
from langchain_core.documents import Document
from langchain.text_splitter import RecursiveCharacterTextSplitter

from ..database import get_database
from ..models.product import Product

_logger = logging.getLogger(__name__)

class RAGService:
    def __init__(self):
        # Solo inicializar si tienes OPENAI_API_KEY
        openai_key = os.getenv("OPENAI_API_KEY")
        if openai_key:
            self.embeddings = OpenAIEmbeddings(openai_api_key=openai_key)
            self.llm = OpenAI(temperature=0.7, openai_api_key=openai_key)
        else:
            _logger.warning("OPENAI_API_KEY no encontrada. Funcionando en modo simulación.")
            self.embeddings = None
            self.llm = None
            
        self.vector_stores = {}  # Cache de vector stores por business_id
        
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
            doc_text += f"Categorías: {', '.join(product.tags)}\n"
        
        if product.keywords:
            doc_text += f"Palabras clave: {', '.join(product.keywords)}\n"
            
        return doc_text.strip()

    def load_business_products_to_vector_db(self, business_id: int, force_reload: bool = False):
        """Carga productos de un negocio desde SQL a ChromaDB"""
        vector_store_key = f"business_{business_id}"
        
        # Si no hay OpenAI key, usar simulación
        if not self.embeddings:
            _logger.info(f"Modo simulación para negocio {business_id}")
            return None
        
        # Si ya está cargado y no es recarga forzada, retornar
        if vector_store_key in self.vector_stores and not force_reload:
            return self.vector_stores[vector_store_key]
        
        _logger.info(f"Cargando productos del negocio {business_id} a ChromaDB...")
        
        db = next(get_database())
        try:
            products = db.query(Product).filter(
                Product.business_id == business_id,
                Product.status == 'ACTIVE'
            ).all()
            
            if not products:
                _logger.warning(f"No se encontraron productos activos para negocio {business_id}")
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
                chunk_overlap=100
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
            _logger.error(f"Error cargando productos a ChromaDB: {e}")
            return None
        finally:
            db.close()

    async def retrieve_from_vector_db(self, query: str, business_id: int, k: int = 5) -> List[Document]:
        """Recupera documentos relevantes de ChromaDB o simulación"""
        
        # Modo simulación si no hay embeddings
        if not self.embeddings:
            return await self._simulate_retrieval(query, business_id)
        
        vector_store = self.get_vector_store(business_id)
        
        if not vector_store:
            _logger.warning(f"No hay vector store para negocio {business_id}")
            return []
        
        try:
            # Búsqueda por similitud semántica real
            relevant_docs = vector_store.similarity_search(query, k=k)
            _logger.info(f"Recuperados {len(relevant_docs)} documentos para query: '{query}'")
            return relevant_docs
            
        except Exception as e:
            _logger.error(f"Error en búsqueda vectorial: {e}")
            return []

    async def _simulate_retrieval(self, query: str, business_id: int) -> List[Document]:
        """Simulación de búsqueda cuando no hay OpenAI"""
        _logger.info(f"Simulando búsqueda para: '{query}' en negocio {business_id}")
        
        # Tu lógica de simulación actual
        mock_catalog = {
            1: [
                "Camisa de algodón para hombre. Color: azul. Talla: M. Precio: $25.00",
                "Pantalón de mezclilla para mujer. Color: negro. Precio: $45.00",
                "Zapatillas deportivas unisex. Color: blanco. Precio: $80.00"
            ]
        }
        
        if business_id not in mock_catalog:
            return []
            
        relevant_docs = [
            doc for doc in mock_catalog[business_id] 
            if any(word.lower() in doc.lower() for word in query.split())
        ]
        
        # Convertir a Document objects
        documents = [
            Document(page_content=doc, metadata={"business_id": business_id})
            for doc in relevant_docs
        ]
        
        return documents

    def get_vector_store(self, business_id: int):
        """Obtiene o crea el vector store para un negocio"""
        vector_store_key = f"business_{business_id}"
        
        if vector_store_key not in self.vector_stores:
            return self.load_business_products_to_vector_db(business_id)
        
        return self.vector_stores[vector_store_key]

# Instancia global del servicio RAG
rag_service = RAGService()

async def query_rag_pipeline(query: str, business_id: int) -> str:
    """Pipeline RAG completo: funciona con o sin OpenAI"""
    # 1. Recuperación (real o simulada)
    relevant_documents = await rag_service.retrieve_from_vector_db(query, business_id)
    
    # 2. Generación de respuesta
    if rag_service.llm and relevant_documents:
        # Usar OpenAI real si está disponible
        context = "\n\n".join([doc.page_content for doc in relevant_documents])
        
        prompt = f"""
        Eres un asistente de ventas experto. Responde basándote únicamente en:
        
        CATÁLOGO:
        {context}
        
        PREGUNTA: {query}
        
        RESPUESTA:
        """
        
        try:
            response = rag_service.llm(prompt)
            return response.strip()
        except Exception as e:
            _logger.error(f"Error con OpenAI: {e}")
            return await _generate_fallback_response(query, relevant_documents)
    else:
        # Fallback a simulación
        return await _generate_fallback_response(query, relevant_documents)

async def _generate_fallback_response(query: str, context_docs: List[Document]) -> str:
    """Respuesta de fallback cuando no hay LLM disponible"""
    if not context_docs:
        return "Lo siento, no encontré información sobre eso en nuestro catálogo."

    # Tu lógica de simulación actual
    if "camisa" in query.lower():
        return "¡Claro! Tenemos una camisa de algodón para hombre color azul a $25.00. ¿Te interesa?"
    elif "precio" in query.lower() and "zapatillas" in query.lower():
        return "Las zapatillas deportivas cuestan $80.00. Son perfectas para correr."
    else:
        return f"Encontré esto: {context_docs[0].page_content}. ¿Te sirve?"