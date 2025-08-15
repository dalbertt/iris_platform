import logging
import os
from typing import List, Dict
from sqlalchemy.orm import Session
from langchain.embeddings import OpenAIEmbeddings
from langchain.vectorstores import Chroma
from langchain.llms import OpenAI
from langchain.chains import RetrievalQA
from langchain.docstore.document import Document
from langchain.text_splitter import RecursiveCharacterTextSplitter

from ..database import get_database
from ..models.product import Product

_logger = logging.getLogger(__name__)

class RAGService:
    def __init__(self):
        self.embeddings = OpenAIEmbeddings(openai_api_key=os.getenv("OPENAI_API_KEY"))
        self.llm = OpenAI(temperature=0.7, openai_api_key=os.getenv("OPENAI_API_KEY"))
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
        
        # Agregar tags y keywords para mejor búsqueda
        if product.tags:
            doc_text += f"Categorías: {', '.join(product.tags)}\n"
        
        if product.keywords:
            doc_text += f"Palabras clave: {', '.join(product.keywords)}\n"
            
        return doc_text.strip()

    def load_business_products_to_vector_db(self, business_id: int, force_reload: bool = False):
        """Carga productos de un negocio desde SQL a ChromaDB"""
        vector_store_key = f"business_{business_id}"
        
        # Si ya está cargado y no es recarga forzada, retornar
        if vector_store_key in self.vector_stores and not force_reload:
            return self.vector_stores[vector_store_key]
        
        _logger.info(f"Cargando productos del negocio {business_id} a vector DB...")
        
        # 1. Obtener productos desde SQL
        db = next(get_database())
        try:
            products = db.query(Product).filter(
                Product.business_id == business_id,
                Product.status == 'ACTIVE'
            ).all()
            
            if not products:
                _logger.warning(f"No se encontraron productos activos para negocio {business_id}")
                return None
            
            # 2. Convertir productos a documentos de texto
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
            
            # 3. Crear chunks si los documentos son muy largos
            text_splitter = RecursiveCharacterTextSplitter(
                chunk_size=1000,
                chunk_overlap=100
            )
            split_documents = text_splitter.split_documents(documents)
            
            # 4. Crear vector store en ChromaDB
            persist_directory = f"./chroma_db/business_{business_id}"
            vector_store = Chroma.from_documents(
                documents=split_documents,
                embedding=self.embeddings,
                persist_directory=persist_directory
            )
            
            # 5. Cache del vector store
            self.vector_stores[vector_store_key] = vector_store
            
            _logger.info(f"Cargados {len(documents)} productos a vector DB para negocio {business_id}")
            return vector_store
            
        except Exception as e:
            _logger.error(f"Error cargando productos a vector DB: {e}")
            return None
        finally:
            db.close()

    def get_vector_store(self, business_id: int):
        """Obtiene o crea el vector store para un negocio"""
        vector_store_key = f"business_{business_id}"
        
        if vector_store_key not in self.vector_stores:
            return self.load_business_products_to_vector_db(business_id)
        
        return self.vector_stores[vector_store_key]

    async def retrieve_from_vector_db(self, query: str, business_id: int, k: int = 5) -> List[Document]:
        """Recupera documentos relevantes de ChromaDB"""
        vector_store = self.get_vector_store(business_id)
        
        if not vector_store:
            _logger.warning(f"No hay vector store para negocio {business_id}")
            return []
        
        try:
            # Búsqueda por similitud semántica
            relevant_docs = vector_store.similarity_search(query, k=k)
            _logger.info(f"Recuperados {len(relevant_docs)} documentos para query: '{query}'")
            return relevant_docs
            
        except Exception as e:
            _logger.error(f"Error en búsqueda vectorial: {e}")
            return []

    async def generate_response_with_llm(self, query: str, context_docs: List[Document]) -> str:
        """Genera respuesta usando LLM con contexto"""
        if not context_docs:
            return "Lo siento, no pude encontrar información sobre lo que buscas en nuestro catálogo. ¿Puedo ayudarte con otra cosa?"

        # Construir contexto desde documentos recuperados
        context = "\n\n".join([doc.page_content for doc in context_docs])
        
        prompt = f"""
        Eres un asistente de ventas experto y amigable. Tu trabajo es ayudar a los clientes a encontrar productos.
        
        Instrucciones:
        - Responde ÚNICAMENTE basado en la información del catálogo proporcionada
        - Si no encuentras información específica, dilo claramente
        - Sé conversacional y útil
        - Incluye precios cuando sea relevante
        - Sugiere productos alternativos si es apropiado

        CATÁLOGO DISPONIBLE:
        {context}

        PREGUNTA DEL CLIENTE: {query}

        RESPUESTA:
        """
        
        try:
            response = self.llm(prompt)
            return response.strip()
        except Exception as e:
            _logger.error(f"Error generando respuesta con LLM: {e}")
            return "Lo siento, tengo problemas técnicos. ¿Puedes intentar de nuevo?"

    def sync_product_to_vector_db(self, product: Product):
        """Sincroniza un producto individual al vector DB"""
        vector_store = self.get_vector_store(product.business_id)
        
        if not vector_store:
            # Si no existe vector store, crear uno nuevo
            self.load_business_products_to_vector_db(product.business_id, force_reload=True)
            return
        
        try:
            # Crear documento para el producto
            doc_text = self._create_product_document(product)
            document = Document(
                page_content=doc_text,
                metadata={
                    "product_id": product.id,
                    "business_id": product.business_id,
                    "name": product.name,
                    "price": float(product.price),
                    "sku": product.sku
                }
            )
            
            # Agregar al vector store
            vector_store.add_documents([document])
            _logger.info(f"Producto {product.id} sincronizado a vector DB")
            
        except Exception as e:
            _logger.error(f"Error sincronizando producto {product.id}: {e}")


# Instancia global del servicio RAG
rag_service = RAGService()

async def query_rag_pipeline(query: str, business_id: int) -> str:
    """Pipeline RAG completo: Recuperar → Aumentar → Generar"""
    # 1. Recuperación desde vector DB
    relevant_documents = await rag_service.retrieve_from_vector_db(query, business_id)
    
    # 2. Generación con contexto aumentado
    final_response = await rag_service.generate_response_with_llm(query, relevant_documents)
    
    return final_response

def initialize_vector_db_for_business(business_id: int):
    """Inicializa vector DB para un negocio (llamar al startup)"""
    rag_service.load_business_products_to_vector_db(business_id)

def sync_product_to_rag(product: Product):
    """Sincroniza producto individual al RAG (llamar al crear/actualizar)"""
    rag_service.sync_product_to_vector_db(product)