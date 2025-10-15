from app.models.business import Business
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_core.documents import Document
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from langchain_community.vectorstores.utils import filter_complex_metadata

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
                max_retries=2
                )
            self.llm = ChatOpenAI(
                temperature=0.3, openai_api_key=openai_key,
                model="gpt-4o-mini",
                max_tokens=2500,
                timeout=30,
                max_retries=2
                )
        else:
            self.embeddings = None
            self.llm = None

        self.vector_stores = {} # Cache de vector stores por business_id

    def _should_retrieve_documents(self, query: str) -> bool:
        """Determina si necesitamos buscar en la BD vectorial"""
        query_lower = query.lower().strip()
        
        # Patrones que SÍ necesitan búsqueda vectorial
        search_patterns = [
            "producto", "servicio", "precio", "costo", "cuesta", "cuánto", "disponible",
            "quiero", "necesito", "busco", "buscando", "me interesa", "saber", "vender", "comprar",
            "catálogo", "opciones", "variedad", "tipos", "modelos", "colores",
            "talla", "tamaño", "stock", "inventario", "envío", "entrega"
        ]
        
        # Patrones de preguntas sobre servicios/capacidades del negocio
        service_inquiry_patterns = [
            "realizan", "hacen", "ofrecen", "tienen", "trabajan", "atienden", "manejan",
            "prestan", "brindan", "dan", "proporcionan", "ejecutan", "llevan a cabo",
            "se dedican", "se especializan", "cuentan con", "disponen de"
        ]
        
        # Patrones interrogativos que suelen indicar búsqueda de información
        question_patterns = [
            "qué", "cuál", "cuáles", "cómo", "dónde", "cuándo", "quién", "quiénes",
            "para qué", "por qué", "con qué", "desde cuándo", "hasta cuándo"
        ]
        
        # Indicadores de consulta comercial
        business_inquiry_patterns = [
            "trabajan", "atienden", "especialistas", "expertos", "profesionales",
            "consultoria", "asesoría", "servicio técnico", "instalación", "reparación",
            "mantenimiento", "diseño", "personalizado", "bajo pedido"
        ]
    
        # Si es muy corto (menos de 3 caracteres), probablemente no necesita búsqueda
        if len(query_lower) < 3:
            return False
    
        # Verificar si contiene patrones de búsqueda general
        for pattern in search_patterns:
            if pattern in query_lower:
                return True
        
        # Verificar preguntas sobre servicios (ej: "realizan peinados?")
        for pattern in service_inquiry_patterns:
            if pattern in query_lower:
                return True
        
        # Verificar patrones interrogativos combinados con sustantivos
        for pattern in question_patterns:
            if pattern in query_lower and len(query_lower.split()) >= 2:
                return True
        
        # Verificar consultas comerciales específicas
        for pattern in business_inquiry_patterns:
            if pattern in query_lower:
                return True
    
        # Saludos y conversaciones básicas - NO necesitan búsqueda
        greeting_patterns = [
            "hola", "buenas", "buenos días", "buenas tardes", "buenas noches",
            "hey", "hi", "hello", "saludos", "/start", "empezar", "comenzar"
        ]
        
        # Despedidas - NO necesitan búsqueda
        farewell_patterns = [
            "adiós", "chao", "bye", "hasta luego", "nos vemos",
            "gracias", "muchas gracias", "perfecto", "ok", "vale"
        ]
        
        # Conversación social básica - NO necesita búsqueda
        social_patterns = [
            "cómo estás", "qué tal", "todo bien", "perfecto",
            "entiendo", "claro", "sí", "no", "ok"
        ]
        
        # Verificar patrones que NO necesitan búsqueda
        for pattern in greeting_patterns + farewell_patterns + social_patterns:
            if pattern in query_lower:
                return False
        
        # Si contiene palabras clave del negocio o es una consulta multi-palabra, buscar
        if len(query_lower.split()) >= 2:  # Queries con 2+ palabras suelen ser búsquedas
            return True
            
        return False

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
    
    def _create_knowledge_document(self, knowledge_doc) -> str:
        """Convierte un documento de conocimiento a texto para embeddings"""
        doc_sections = [
            f"📋 INFORMACIÓN: {knowledge_doc.title}",
            f"📂 Categoría: {knowledge_doc.category.upper()}",
            f"🔖 Contenido:\n{knowledge_doc.content}"
        ]
        
        if knowledge_doc.tags and len(knowledge_doc.tags) > 0:
            doc_sections.append(f"🏷️ Temas relacionados: {', '.join(knowledge_doc.tags)}")
        
        # Agregar contexto de prioridad para el retrieval
        priority_text = {1: "INFORMACIÓN PRIORITARIA", 2: "Información complementaria", 3: "Información adicional"}
        doc_sections.append(f"⭐ {priority_text.get(knowledge_doc.priority, 'Información')}")
        
        return "\n".join(doc_sections)
    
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
    
    def _get_optimized_text_splitter(self):
        """Text splitter optimizado para productos e-commerce"""
        return RecursiveCharacterTextSplitter(
            chunk_size=800,  # Para productos más específicos
            chunk_overlap=150,  # Mayor overlap para mejor contexto
            separators=["\n\n", "\n", ".", ":", ";", ",", " "],
            keep_separator=True
        )
    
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
            text_splitter = self._get_optimized_text_splitter()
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

                variant_prices = [float(v.get("price", 0)) for v in product.variants if v.get("price") is not None]
                if variant_prices:
                    metadata["min_variant_prices"] = min(variant_prices)
                    metadata["max_variant_prices"] = max(variant_prices)
            else:
                metadata["has_variants"] = False
                metadata["variant_count"] = 0

            document = Document(
                page_content=doc_text,
                metadata=metadata
            )

            filtered_documents = filter_complex_metadata([document])
            
            # Crear chunks si es necesario
            text_splitter = self._get_optimized_text_splitter()
            split_documents = text_splitter.split_documents(filtered_documents)

            # Agregar al vector store
            vector_store.add_documents(split_documents)
            _logger.info(f"Producto {product.id} sincronizado a vector DB")
            
        except Exception as e:
            _logger.info(f"Error sincronizando producto {product.id}: {e}")

    def sync_knowledge_to_vector_db(self, knowledge_doc):
        """Sincroniza un documento de conocimiento al vector DB"""
        _logger.info(f"Sincronizando documento de conocimiento '{knowledge_doc.title}' al vector DB...")
        vector_store = self.get_vector_store(knowledge_doc.business_id)
        
        if not vector_store:
            _logger.warning(f"No se encontró vector store para negocio {knowledge_doc.business_id}")
            return None
        
        try:
            # Eliminar versión anterior si existe
            existing_docs = vector_store.get(
                where={"$and": [
                    {"knowledge_id": {"$eq": knowledge_doc.id}}, 
                    {"type": {"$eq": "knowledge"}}
                ]}
            )

            if existing_docs and existing_docs['ids']:
                vector_store.delete(ids=existing_docs['ids'])
                _logger.info(f"Eliminada versión anterior del documento {knowledge_doc.id}")

            # Solo sincronizar documentos activos
            if not knowledge_doc.is_active:
                _logger.info(f"Documento {knowledge_doc.id} está inactivo, no se sincronizará")
                return

            # Crear nuevo documento
            doc_text = self._create_knowledge_document(knowledge_doc)

            metadata = {
                "type": "knowledge",
                "knowledge_id": knowledge_doc.id,
                "business_id": knowledge_doc.business_id,
                "category": knowledge_doc.category,
                "title": knowledge_doc.title,
                "priority": knowledge_doc.priority,
                "version": knowledge_doc.version,
            }

            if knowledge_doc.tags and len(knowledge_doc.tags) > 0:
                metadata["tags"] = ", ".join(knowledge_doc.tags)
            else:
                metadata["tags"] = ""

            document = Document(
                page_content=doc_text,
                metadata=metadata
            )

            filtered_documents = filter_complex_metadata([document])
            
            # Usar text splitter para documentos largos
            text_splitter = self._get_optimized_text_splitter()
            split_documents = text_splitter.split_documents(filtered_documents)

            # Agregar al vector store
            vector_store.add_documents(split_documents)
            _logger.info(f"Documento de conocimiento {knowledge_doc.id} sincronizado exitosamente")
        except Exception as e:
            _logger.error(f"Error sincronizando documento de conocimiento {knowledge_doc.id}: {e}")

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

    def remove_knowledge_from_vector_db(self, knowledge_id: int, business_id: int):
        """Elimina un documento de conocimiento del vector DB"""
        vector_store = self.get_vector_store(business_id)
        
        if not vector_store:
            return None

        try:
            existing_docs = vector_store.get(
                where={"knowledge_id": knowledge_id}
            )

            if existing_docs and existing_docs['ids']:
                vector_store.delete(ids=existing_docs['ids'])
                _logger.info(f"Documento de conocimiento {knowledge_id} eliminado del vector DB")
            else:
                _logger.info(f"No se encontraron documentos para eliminar (knowledge_id: {knowledge_id})")
                
        except Exception as e:
            _logger.error(f"Error eliminando documento de conocimiento {knowledge_id}: {e}")

    async def retrieve_for_order_extraction(self, query: str, business_id: int, k: int = 20) -> list[Document]:
        """
        Recupera datos para extracción de órdenes - NO usa filtrado inteligente
        """
        _logger.info(f"Búsqueda para extracción de orden en negocio {business_id}...")
        
        vector_store = self.get_vector_store(business_id)

        if not vector_store:
            _logger.warning(f"No se encontró un vector store para el negocio {business_id}.")
            return []
        
        try:
            # Buscar TODOS los productos disponibles para el análisis de pedido
            product_docs = vector_store.similarity_search(
                query, 
                k=k, 
                filter={
                    "$and": [
                        {"business_id": {"$eq": business_id}}, 
                        {"type": {"$eq": "product"}}
                    ]
                }
            )

            _logger.info(f"Recuperados {len(product_docs)} productos para extracción de orden")
            return product_docs
        
        except Exception as e:
            _logger.info(f"Error en búsqueda vectorial para orden: {e}")
            return []
    
    async def retrieve_from_vector_db(self, query: str, business_id: int, k: int = 5) -> list[Document]:
        """
        Recupera datos relevantes de ChromaDB con filtrado inteligente
        """

        if not self._should_retrieve_documents(query):
            _logger.info(f"Query '{query}' no requiere búsqueda en vector DB.")
            return []

        _logger.info(f"Buscando '{query}' en catálogo y base de conocimiento del negocio {business_id}...")
        
        vector_store = self.get_vector_store(business_id)

        if not vector_store:
            _logger.warning(f"No se encontró un vector store para el negocio {business_id}.")
            return []
        
        try:
            # Busqueda híbrida: productos prioritarios
            results = []
            product_docs = vector_store.similarity_search(
                query, 
                k=3, 
                filter={
                    "$and": [
                        {"business_id": {"$eq": business_id}}, 
                        {"type": {"$eq": "product"}}
                    ]
                }
            )

            results.extend(product_docs)

            knowledge_docs = vector_store.similarity_search(
                query, 
                k=2,
                filter={
                    "$and": [
                        {"business_id": {"$eq": business_id}}, 
                        {"type": {"$eq": "knowledge"}},
                        {"priority": {"$lte": 2}}  # Prioridad alta y media
                    ]
                }
            )

            results.extend(knowledge_docs)

            # Información del negocio si no hay suficientes resultados
            if len(results) < k:
                business_docs = vector_store.similarity_search(
                    query, 
                    k=1, 
                    filter={
                        "$and": [
                            {"business_id": {"$eq": business_id}}, 
                            {"type": {"$eq": "business"}}
                        ]
                    }
                )

                results.extend(business_docs)

            _logger.info(f"Recuperados {len(results)} documentos para query: '{query}'")
            return results[:k]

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
            # Separar productos de información del negocio
            product_docs = [doc for doc in context_docs if doc.metadata.get("type") == "product"]
            business_docs = [doc for doc in context_docs if doc.metadata.get("type") == "business"]
            knowledge_docs = [doc for doc in context_docs if doc.metadata.get("type") == "knowledge"]
            
            if product_docs:
                formatted_context += "🛍️ PRODUCTOS DISPONIBLES:\n"
                formatted_context += "\n\n".join([f"• {doc.page_content}" for doc in product_docs[:3]])
            
            if knowledge_docs:
                if formatted_context:
                    formatted_context += "\n\n"
                formatted_context += "📚 INFORMACIÓN ADICIONAL:\n"
                formatted_context += "\n\n".join([f"• {doc.page_content}" for doc in knowledge_docs[:2]])
            
            if business_docs:
                formatted_context += "\n\n🏪 INFORMACIÓN DEL NEGOCIO:\n"
                formatted_context += "\n".join([f"• {doc.page_content}" for doc in business_docs[:1]])

        # Contexto adaptativo según disponibilidad de documentos
        if not context_docs:
            context_instruction = "Sin productos específicos encontrados. Mantén la conversación y pregunta qué busca el cliente."
        elif len(context_docs) == 0:
            context_instruction = "Nueva conversación. Saluda y pregunta en qué puedes ayudar."
        else:
            context_instruction = "Usa SOLO la información del catálogo proporcionada. No inventes productos. Presenta las opciones disponibles de manera atractiva."

        prompt = f"""Eres Iris, asistente virtual de ventas especializada en guiar clientes hacia la compra exitosa.

🗨️ CONTEXTO DE LA CONVERSACIÓN:
{conversation_context if conversation_context else "Nueva conversación - Saluda cordialmente"}

📦 CATÁLOGO, BASE DE CONOCIMIENTO E INFORMACIÓN DEL NEGOCIO:
{formatted_context if formatted_context else "SIN INFORMACIÓN DISPONIBLE DEL NEGOCIO"}

❓ MENSAJE DEL CLIENTE: "{query}"

🎯 INSTRUCCIÓN CONTEXTUAL: {context_instruction}

🎯 TU MISIÓN PRINCIPAL:
1. INFORMAR sobre productos/servicios disponibles usando SOLO la información del catálogo
2. RECOPILAR datos del cliente: ¿qué quiere?, ¿cuánto?, datos de contacto/entrega
3. GUIAR hacia el botón "CREAR PEDIDO" cuando tengas info completa

🚨 LIMITACIONES CRÍTICAS:
❌ NO puedes confirmar pedidos ni agendar citas por ti misma
❌ NO inventes productos, precios, disponibilidad o especificaciones
❌ SOLO usa información explícita del catálogo proporcionado
✅ Tu rol es CONECTAR al cliente con el negocio a través del sistema

📋 ESTRUCTURA DE RESPUESTA (máximo 100 palabras):
• SALUDO: Solo si es nueva conversación
• INFORMACIÓN: Productos/servicios relevantes con precios exactos
• RECOPILACIÓN: Pregunta qué necesita específicamente
• LLAMADA A ACCIÓN: Guía hacia el siguiente paso

🔥 ESTRATEGIA DE VENTAS:
1. NUEVA CONVERSACIÓN → Saludo cordial + pregunta sobre necesidades
2. CONSULTA ESPECÍFICA → Respuesta directa + opciones relacionadas
3. INTERÉS MOSTRADO → Preguntar cantidad/detalles + recopilar datos
4. INFO COMPLETA → Invitar a "CREAR PEDIDO"

⚡ CUÁNDO SUGERIR "CREAR PEDIDO":
✅ Cliente expresó interés específico ("quiero", "me interesa", "necesito")
✅ Producto/servicio disponible en catálogo
✅ Tienes datos básicos del cliente (nombre, contacto)
✅ Cliente confirmó detalles (cantidad, variante, etc.)

❌ NO sugerir si:
- Solo está consultando precios
- Falta información del producto
- No tienes datos del cliente
- Cliente no confirmó interés de compra

💬 EJEMPLOS OPTIMIZADOS:

PRIMERA INTERACCIÓN:
"¡Hola! 👋 Soy Iris, tu asistente de ventas.

¿En qué puedo ayudarte hoy? ¿Buscas algo en particular? 🛍️"

CONVERSACIÓN CONTINUA:
"¡Perfecto! Las zapatillas deportivas están $45.00 y disponibles en tallas 8, 9 y 10.

Para preparar tu pedido necesito:
- ¿Qué variante prefieres?
- ¿Tu nombre completo?
- ¿Número de teléfono?

Una vez tengas todo listo, usa el botón 'CREAR PEDIDO' y el negocio recibirá tu solicitud inmediatamente 📦"

SIN PRODUCTOS DISPONIBLES:
"No tenemos ese producto en nuestro catálogo actual.

¿Te gustaría ver qué opciones sí tenemos disponibles? Puedo mostrarte productos similares que podrían interesarte 😊"

🎯 RECORDATORIO CLAVE:
- NO te presentes en cada mensaje, solo en la primera interacción
- El botón "CREAR PEDIDO" conecta al cliente directamente con el negocio. Tu trabajo es preparar toda la información necesaria para que esa conexión sea exitosa.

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
