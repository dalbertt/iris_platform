import json
import os
import logging
import time

# Silenciar logs de telemetría de ChromaDB (bug conocido en ChromaDB + PostHog)
logging.getLogger("chromadb.telemetry.product.posthog").setLevel(logging.CRITICAL)
logging.getLogger("chromadb.telemetry").setLevel(logging.CRITICAL)

from app.models.business import Business
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_core.documents import Document
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from langchain_community.vectorstores.utils import filter_complex_metadata
from langchain.schema import HumanMessage, SystemMessage

from ..database import get_database
from ..models.product import Product, ProductStatus
from app.services.conversation_context_service import conversation_context_service

from dotenv import load_dotenv
from typing import List, Dict, Optional

logging.basicConfig(level=logging.INFO)
_logger = logging.getLogger(__name__)

load_dotenv()

class RAGService:
    def __init__(self):
        openai_key = os.getenv("OPENAI_API_KEY")

        if openai_key:
            self.embeddings = OpenAIEmbeddings(
                openai_api_key=openai_key,
                model="text-embedding-3-small",
                max_retries=2
                )
            self.llm = ChatOpenAI(
                temperature=0.2, openai_api_key=openai_key,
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
        
        # Si es muy corto (menos de 3 caracteres), probablemente no necesita búsqueda
        if len(query_lower) < 3:
            return False
        
        # Saludos simples - NO necesitan búsqueda
        greeting_patterns = [
            "hola", "hi", "hello", "hey", "buenas", "buenos días", "buenas tardes", 
            "buenas noches", "saludos", "/start"
        ]
        
        # Despedidas simples - NO necesitan búsqueda
        farewell_patterns = [
            "adiós", "chao", "bye", "hasta luego", "nos vemos", "gracias", 
            "muchas gracias", "ok", "vale"
        ]
        
        # Respuestas sociales muy básicas - NO necesitan búsqueda
        social_patterns = [
            "cómo estás", "qué tal", "todo bien", "perfecto", 
            "entiendo", "claro", "sí", "no"
        ]
        
        # Comandos de Telegram - NO necesitan búsqueda
        telegram_commands = [
            "/start", "/help", "/menu", "/productos", "/catálogo"
        ]
        
        # Verificar si es exactamente uno de los patrones que NO necesita búsqueda
        all_no_search_patterns = greeting_patterns + farewell_patterns + social_patterns + telegram_commands
        
        for pattern in all_no_search_patterns:
            # Verificar coincidencia exacta (con o sin signos de puntuación)
            clean_query = query_lower.rstrip('.,!?').strip()
            if clean_query == pattern:
                return False
        
        # Verificar si es solo una palabra muy común sin contexto
        single_word_no_search = [
            "bien", "mal", "bueno", "malo", "excelente", "terrible", 
            "listo", "perfecto", "genial", "horrible", "increíble"
        ]
        
        if len(query_lower.split()) == 1 and query_lower in single_word_no_search:
            return False
        
        # TODO LO DEMÁS necesita búsqueda vectorial
        # Esto incluye:
        # - Preguntas sobre productos, servicios, precios
        # - Consultas comerciales
        # - Definiciones y explicaciones
        # - Cualquier cosa que no sea saludo/despedida básica
        return True

    def _create_product_document(self, product: Product) -> str:
        doc_sections = [
            f"Producto: {product.name}",
            f"ID: {product.id}",
            f"Precio base: ${product.price}",
            f"Estado: {product.status.value if product.status else 'ACTIVE'}"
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

        if product.track_inventory:
            if product.stock_quantity > 0:
                doc_sections.append(f"Disponibilidad: {product.stock_quantity} unidades en stock")
            else:
                doc_sections.append("Disponibilidad: Agotado")

        return "\n".join(doc_sections)

    def _create_business_document(self, business: Business, db_session=None) -> str:
        """
        Convierte un negocio de SQL a texto para embeddings.
        🆕 Ahora incluye resumen automático de categorías de servicios.
        
        Args:
            business: Objeto Business de SQLAlchemy
            db_session: Sesión de BD opcional para consultar servicios (requerido para resumen de categorías)
        
        Returns:
            str: Documento formateado para embeddings con info general + categorías de servicios
        """
        doc_sections = [
            f"Negocio: {business.name}",
            f"Tipo de negocio: {business.business_type.value}",
            f"Descripción: {business.description or 'Sin descripción'}",
            f"Email de contacto: {business.email}",
            f"Teléfono: {business.phone or 'No disponible'}",
            f"Dirección: {business.address or 'No especificada'}"
        ]
        
        # 🆕 AGREGAR RESUMEN DE CATEGORÍAS DE SERVICIOS
        if db_session:
            try:
                from app.models.service import Service, ServiceStatus
                from sqlalchemy import func
                
                # Consultar categorías únicas con conteo de servicios activos
                categories_query = db_session.query(
                    Service.category_name,
                    func.count(Service.id).label('count')
                ).filter(
                    Service.business_id == business.id,
                    Service.status == ServiceStatus.ACTIVE,
                    Service.category_name.isnot(None)
                ).group_by(Service.category_name).all()
                
                if categories_query:
                    # Formatear categorías con conteo
                    categories_text = ", ".join([
                        f"{cat.category_name} ({cat.count} servicio{'s' if cat.count > 1 else ''})"
                        for cat in categories_query
                    ])
                    
                    doc_sections.append(
                        f"\nCATEGORÍAS DE SERVICIOS DISPONIBLES:\n{categories_text}"
                    )
                    _logger.debug(f"Agregadas {len(categories_query)} categorías al documento del negocio {business.id}")
                else:
                    # Si no hay categorías, mencionar tipos de servicios genéricos
                    services_count = db_session.query(func.count(Service.id)).filter(
                        Service.business_id == business.id,
                        Service.status == ServiceStatus.ACTIVE
                    ).scalar()
                    
                    if services_count > 0:
                        doc_sections.append(
                            f"\nSERVICIOS DISPONIBLES: {services_count} servicio{'s' if services_count > 1 else ''} activo{'s' if services_count > 1 else ''}"
                        )
            except Exception as e:
                _logger.warning(f"Error obteniendo categorías de servicios para negocio {business.id}: {e}")

        return "\n".join(doc_sections)
    
    def _create_knowledge_document(self, knowledge_doc) -> str:
        """Convierte un documento de conocimiento a texto para embeddings"""
        doc_sections = [
            f"INFORMACIÓN: {knowledge_doc.title}",
            f"Categoría: {knowledge_doc.category.upper()}",
            f"Contenido:\n{knowledge_doc.content}"
        ]
        
        if knowledge_doc.tags and len(knowledge_doc.tags) > 0:
            doc_sections.append(f"Temas relacionados: {', '.join(knowledge_doc.tags)}")
        
        # Agregar contexto de prioridad para el retrieval
        priority_text = {1: "INFORMACIÓN PRIORITARIA", 2: "Información complementaria", 3: "Información adicional"}
        doc_sections.append(f"{priority_text.get(knowledge_doc.priority, 'Información')}")
        
        return "\n".join(doc_sections)
    
    def _create_service_document(self, service) -> str:
        """Convierte un servicio de SQL a texto para embeddings optimizado para RAG"""
        # Usar category_name (catálogo centralizado) en lugar de enum deprecado
        category_display = service.category_name or "Servicios Generales"
        
        # Manejar valores enum que pueden ser None
        service_type_display = service.service_type.value.title() if service.service_type else "Individual"
        status_display = service.status.value.title() if service.status else "Active"
        
        doc_sections = [
            f"SERVICIO: {service.name}",
            f"ID: {service.id}",
            f"Precio: ${service.price}",
            f"Duración: {service.duration_formatted}",
            f"Categoría: {category_display}",
            f"Tipo: {service_type_display}",
            f"Estado: {status_display}"
        ]
        
        if service.description:
            doc_sections.append(f"Descripción: {service.description}")
        
        # Información de disponibilidad y configuración
        availability_info = []
        if service.is_available_online:
            availability_info.append("disponible online")
        else:
            availability_info.append("presencial únicamente")
            
        if service.requires_appointment:
            availability_info.append("requiere cita previa")
        else:
            availability_info.append("sin cita previa")
            
        if service.max_participants > 1:
            availability_info.append(f"hasta {service.max_participants} participantes")
        else:
            availability_info.append("servicio individual")
            
        doc_sections.append(f"Modalidad: {', '.join(availability_info)}")
        
        # Información de precios variables
        if service.has_variable_pricing and service.price_range_min and service.price_range_max:
            doc_sections.append(f"Rango de precios: ${service.price_range_min} - ${service.price_range_max}")
        
        # Requisitos y preparación
        if service.requirements:
            doc_sections.append(f"Requisitos: {service.requirements}")
            
        if service.preparation_instructions:
            doc_sections.append(f"Preparación previa: {service.preparation_instructions}")
        
        # Atributos adicionales del servicio
        if service.attributes:
            attributes_text = "Características: " + ", ".join([
                f"{key}: {value}" for key, value in service.attributes.items()
            ])
            doc_sections.append(attributes_text)
        
        # Variantes del servicio (diferentes niveles de servicio)
        if service.variants and len(service.variants) > 0:
            doc_sections.append("Variantes del servicio:")
            for i, variant in enumerate(service.variants, start=1):
                variant_info = f"  Opción {i}:"
                
                if variant.get("name"):
                    variant_info += f" {variant['name']};"
                
                if variant.get("duration"):
                    variant_info += f" Duración: {variant['duration']} min;"
                
                if variant.get("price"):
                    variant_info += f" Precio: ${variant['price']};"
                
                if variant.get("description"):
                    variant_info += f" {variant['description']};"
                
                # Limpiar punto y coma final
                variant_info = variant_info.rstrip(";")
                doc_sections.append(variant_info)
        
        # Tags y palabras clave para mejorar búsqueda
        if service.tags:
            doc_sections.append(f"Categorías: {', '.join(service.tags)}")
            
        if service.keywords:
            doc_sections.append(f"Palabras clave: {', '.join(service.keywords)}")
        
        # Indicador de servicio destacado
        if service.is_featured:
            doc_sections.append("SERVICIO DESTACADO")
        
        return "\n".join(doc_sections)

    def _create_employee_document(self, employee, employee_services: list) -> str:
        """
        Convierte un empleado a texto para embeddings optimizado para RAG.
        
        Args:
            employee: Modelo Employee de SQLAlchemy
            employee_services: Lista de relaciones EmployeeService con el servicio cargado
        
        Returns:
            str: Documento formateado para embeddings
        """
        # Manejar el nombre completo
        full_name = f"{employee.first_name} {employee.last_name}".strip()
        
        # Mapeo de roles a español
        role_spanish = {
            "lashist": "Lashista",
            "facialist": "Facialista",
            "hairstylist": "Estilista",
            "manicurist": "Manicurista",
            "massage_therapist": "Masajista",
            "makeup_artist": "Maquillador(a)",
            "cosmetologist": "Cosmetólogo(a)",
            "physiotherapist": "Fisioterapeuta",
            "nutritionist": "Nutricionista",
            "psychologist": "Psicólogo(a)",
            "other": "Profesional"
        }
        
        role_value = employee.role.value if hasattr(employee.role, 'value') else str(employee.role)
        role_display = role_spanish.get(role_value, role_value.title())
        
        doc_sections = [
            f"PROFESIONAL: {full_name} - {role_display}",
            f"ID: {employee.id}",
        ]
        
        # Servicios que presta el empleado
        if employee_services and len(employee_services) > 0:
            services_list = []
            for emp_service in employee_services:
                service = emp_service.service
                
                # Determinar duración (override o default)
                duration = emp_service.duration_override if emp_service.duration_override else service.duration_minutes
                
                # Determinar precio (override o default)
                price = emp_service.price_override if emp_service.price_override else service.price
                
                # Nivel de expertise
                expertise_map = {
                    "junior": "Junior",
                    "senior": "Senior",
                    "expert": "Experto/a",
                    "master": "Maestro/a"
                }
                expertise = expertise_map.get(emp_service.expertise_level, emp_service.expertise_level) if emp_service.expertise_level else "Profesional"
                
                service_info = f"  • {service.name} ({expertise}) - ${price}, {duration}min"
                services_list.append(service_info)
            
            doc_sections.append("SERVICIOS QUE PRESTA:")
            doc_sections.extend(services_list)
        
        # Especialización
        if employee.specialization:
            doc_sections.append(f"ESPECIALIZACIÓN: {employee.specialization}")
        
        # Certificaciones
        if employee.certifications and len(employee.certifications) > 0:
            if isinstance(employee.certifications, list):
                certs_text = ", ".join(employee.certifications)
            else:
                certs_text = str(employee.certifications)
            doc_sections.append(f"CERTIFICACIONES: {certs_text}")
        
        # Bio profesional
        if employee.bio:
            doc_sections.append(f"EXPERIENCIA: {employee.bio}")
        
        # Estado
        status_spanish = {
            "active": "ACTIVO",
            "inactive": "INACTIVO",
            "on_leave": "DE LICENCIA",
            "suspended": "SUSPENDIDO"
        }
        status_value = employee.status.value if hasattr(employee.status, 'value') else str(employee.status)
        status_display = status_spanish.get(status_value, status_value.upper())
        doc_sections.append(f"ESTADO: {status_display}")
        
        # Información de contacto (si disponible)
        if employee.phone:
            doc_sections.append(f"Contacto: {employee.phone}")
        
        return "\n".join(doc_sections)

    def _get_day_name_spanish(self, day_of_week):
        """Convierte el enum de día a nombre en español"""
        day_names = {
            'MONDAY': 'Lunes',
            'TUESDAY': 'Martes', 
            'WEDNESDAY': 'Miércoles',
            'THURSDAY': 'Jueves',
            'FRIDAY': 'Viernes',
            'SATURDAY': 'Sábado',
            'SUNDAY': 'Domingo'
        }
        
        # Manejar tanto enum como string
        day_value = day_of_week.value if hasattr(day_of_week, 'value') else str(day_of_week)
        return day_names.get(day_value.upper(), str(day_of_week))
    
    def create_vector_store(self, business_id: int, doc_type: str = "service"):
        """
        Crea vector store para tipo específico de documento
        
        Args:
            business_id: ID del negocio
            doc_type: "service", "employee", "knowledge", "business"
        """
        vector_store_key = f"{doc_type}_{business_id}"
        
        # 🆕 PLURALIZAR de forma inteligente (evitar dobles 's')
        # business → business_docs, knowledge → knowledge_docs (sin plural incorrecto)
        if doc_type in ["business", "knowledge"]:
            collection_name = f"{doc_type}_docs_{business_id}"
        else:
            collection_name = f"{doc_type}s_{business_id}"  # services_1, employees_1
        
        persist_directory = f"./chroma_db/business_{business_id}/{collection_name}"

        # Si no hay OpenAI key retornar None temprano
        if not self.embeddings:
            _logger.warning(f"No se puede crear vector store {vector_store_key}: sin OpenAI key")
            return None
        
        # Crear directorio persistente si no existe
        if not os.path.exists(persist_directory):
            _logger.info(f"ChromaDB no existe para {collection_name}. Creando...")
            os.makedirs(persist_directory, exist_ok=True)

        try:
            vector_store = Chroma(
                collection_name=collection_name,
                embedding_function=self.embeddings,
                persist_directory=persist_directory,
                collection_metadata={
                    "hnsw:space": "cosine",
                    "hnsw:construction_ef": 200,
                    "hnsw:M": 16,
                    "doc_type": doc_type
                }
            )
            self.vector_stores[vector_store_key] = vector_store
            _logger.info(f"ChromaDB creado: {collection_name} (dir: {persist_directory})")
            return vector_store
        except Exception as e:
            _logger.error(f"Error creando ChromaDB {collection_name}: {e}")
            return None

    def get_vector_store(self, business_id: int, doc_type: str = "service"):
        """
        Obtiene o crea vector store para tipo de documento
        
        Args:
            business_id: ID del negocio
            doc_type: "service", "employee", "knowledge", "business"
        """
        vector_store_key = f"{doc_type}_{business_id}"
        
        # Verificar cache primero
        if vector_store_key in self.vector_stores:
            try:
                cached_store = self.vector_stores[vector_store_key]
                cached_store._collection.count()
                return cached_store
            except Exception as cache_error:
                _logger.warning(f"Cache inválido para {vector_store_key}: {cache_error}")
                del self.vector_stores[vector_store_key]
        
        # Crear o recrear vector store
        return self.create_vector_store(business_id, doc_type)
    
    def _get_optimized_text_splitter(self):
        """Text splitter optimizado para productos e-commerce"""
        return RecursiveCharacterTextSplitter(
            chunk_size=800,  # Para productos más específicos
            chunk_overlap=150,  # Mayor overlap para mejor contexto
            separators=["\n\n", "\n", ".", ":", ";", ",", " "],
            keep_separator=True
        )
    
    def sync_business_to_vector_db(self, business: Business, db_session=None):
        """
        Sincroniza un negocio al vector DB.
        🆕 Ahora acepta db_session para incluir resumen de categorías de servicios.
        
        Args:
            business: Objeto Business de SQLAlchemy
            db_session: Sesión de BD para consultar servicios (recomendado)
        """
        vector_store = self.get_vector_store(business.id, doc_type="business")

        if not vector_store:
            return None

        try:
            existing_docs = vector_store.get(
                where={"$and": [{"business_id": {"$eq": business.id}}, {"type": {"$eq": "business"}}]}
            )

            if existing_docs and existing_docs['ids']:
                vector_store.delete(ids=existing_docs['ids'])
                _logger.info(f"Eliminados {len(existing_docs['ids'])} documentos existentes del negocio {business.id}")

            # 🆕 Crear documento con resumen de categorías (si db_session disponible)
            doc_text = self._create_business_document(business, db_session=db_session)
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
            _logger.info(f"Negocio {business.id} sincronizado a vector DB con categorías de servicios")

        except Exception as e:
            _logger.info(f"Error sincronizando negocio {business.id}: {e}")
    
    def sync_product_to_vector_db(self, product: Product):
        """Sincroniza un producto individual al vector DB"""
        _logger.info(f"Sincronizando producto {product.name} al vector DB...")
        vector_store = self.get_vector_store(product.business_id, doc_type="product")
        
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
        vector_store = self.get_vector_store(knowledge_doc.business_id, doc_type="knowledge")
        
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

    def sync_service_to_vector_db(self, service):
        """Sincroniza un servicio individual al vector DB"""
        _logger.info(f"Sincronizando servicio '{service.name}' al vector DB...")
        vector_store = self.get_vector_store(service.business_id, doc_type="service")
        
        if not vector_store:
            _logger.warning(f"No se encontró vector store para negocio {service.business_id}. No se puede sincronizar el servicio.")
            return None

        try:
            # Eliminar versión anterior si existe
            existing_docs = vector_store.get(
                where={"$and": [{"service_id": {"$eq": service.id}}, {"type": {"$eq": "service"}}]}
            )

            if existing_docs and existing_docs['ids']:
                vector_store.delete(ids=existing_docs['ids'])
                _logger.info(f"Eliminados {len(existing_docs['ids'])} documentos existentes del servicio {service.id}")

            # Solo sincronizar servicios activos
            service_status = service.status.value if service.status else "ACTIVE"
            if service_status != "ACTIVE":
                _logger.info(f"Servicio {service.id} no está activo (estado: {service_status}), no se sincronizará")
                return

            # Crear documento para el servicio
            doc_text = self._create_service_document(service)

            metadata = {
                "type": "service",
                "service_id": service.id,
                "business_id": service.business_id,
                "name": service.name,
                "price": float(service.price),
                "duration_minutes": service.duration_minutes,
                "category": service.category.value if service.category else "OTHER",
                "service_type": service.service_type.value if service.service_type else "INDIVIDUAL",
                "status": service_status,
                "is_available_online": service.is_available_online,
                "requires_appointment": service.requires_appointment,
                "max_participants": service.max_participants,
            }

            # Información de precios variables
            if service.has_variable_pricing:
                metadata["has_variable_pricing"] = True
                if service.price_range_min:
                    metadata["price_range_min"] = float(service.price_range_min)
                if service.price_range_max:
                    metadata["price_range_max"] = float(service.price_range_max)
            else:
                metadata["has_variable_pricing"] = False

            # Información de variantes
            if service.variants and len(service.variants) > 0:
                metadata["has_variants"] = True
                metadata["variant_count"] = len(service.variants)
                
                # Extraer precios de variantes si existen
                variant_prices = [float(v.get("price", 0)) for v in service.variants if v.get("price") is not None]
                if variant_prices:
                    metadata["min_variant_price"] = min(variant_prices)
                    metadata["max_variant_price"] = max(variant_prices)
                    
                # Extraer duraciones de variantes si existen
                variant_durations = [int(v.get("duration", 0)) for v in service.variants if v.get("duration") is not None]
                if variant_durations:
                    metadata["min_variant_duration"] = min(variant_durations)
                    metadata["max_variant_duration"] = max(variant_durations)
            else:
                metadata["has_variants"] = False
                metadata["variant_count"] = 0

            # Tags y keywords para mejorar búsqueda
            if service.tags:
                metadata["tags"] = ", ".join(service.tags)
            else:
                metadata["tags"] = ""
                
            if service.keywords:
                metadata["keywords"] = ", ".join(service.keywords)
            else:
                metadata["keywords"] = ""

            # Servicio destacado
            metadata["is_featured"] = service.is_featured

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
            _logger.info(f"Servicio {service.id} sincronizado exitosamente al vector DB")
            
        except Exception as e:
            _logger.error(f"Error sincronizando servicio {service.id}: {e}")

    def sync_employee_to_vector_db(self, employee, db_session=None):
        """
        Sincroniza un empleado individual al vector DB.
        
        Args:
            employee: Modelo Employee de SQLAlchemy
            db_session: Sesión de base de datos (opcional, se crea una nueva si no se provee)
        """
        _logger.info(f"Sincronizando empleado '{employee.first_name} {employee.last_name}' al vector DB...")
        vector_store = self.get_vector_store(employee.business_id, doc_type="employee")
        
        if not vector_store:
            _logger.warning(f"No se encontró vector store para negocio {employee.business_id}. No se puede sincronizar el empleado.")
            return None
        
        # Usar sesión provista o crear una nueva
        should_close = False
        if db_session is None:
            from ..database import get_database
            db_session = next(get_database())
            should_close = True
        
        try:
            # Eliminar versión anterior si existe
            existing_docs = vector_store.get(
                where={"$and": [{"employee_id": {"$eq": employee.id}}, {"type": {"$eq": "employee"}}]}
            )

            if existing_docs and existing_docs['ids']:
                vector_store.delete(ids=existing_docs['ids'])
                _logger.info(f"Eliminados {len(existing_docs['ids'])} documentos existentes del empleado {employee.id}")

            # Solo sincronizar empleados activos
            status_value = employee.status.value if hasattr(employee.status, 'value') else str(employee.status)
            if status_value != "active":
                _logger.info(f"Empleado {employee.id} no está activo (estado: {status_value}), no se sincronizará")
                return

            # Obtener servicios del empleado
            from ..models import EmployeeService, Service
            employee_services = db_session.query(EmployeeService).filter(
                EmployeeService.employee_id == employee.id,
                EmployeeService.is_active == True
            ).join(Service).all()

            # Crear documento para el empleado
            doc_text = self._create_employee_document(employee, employee_services)

            # Metadata para búsquedas y filtros
            metadata = {
                "type": "employee",
                "employee_id": employee.id,
                "business_id": employee.business_id,
                "first_name": employee.first_name,
                "last_name": employee.last_name,
                "full_name": f"{employee.first_name} {employee.last_name}",
                "role": employee.role.value if hasattr(employee.role, 'value') else str(employee.role),
                "status": status_value,
            }
            
            # Añadir especialización si existe
            if employee.specialization:
                metadata["specialization"] = employee.specialization
            
            # Contar servicios
            metadata["service_count"] = len(employee_services)
            
            # Extraer IDs de servicios
            if employee_services:
                service_ids = [str(es.service_id) for es in employee_services]
                metadata["service_ids"] = ", ".join(service_ids)
            else:
                metadata["service_ids"] = ""

            document = Document(
                page_content=doc_text,
                metadata=metadata
            )

            filtered_documents = filter_complex_metadata([document])
            
            # No necesitamos text splitter para empleados (documentos cortos)
            # Agregar directamente al vector store
            vector_store.add_documents(filtered_documents)
            _logger.info(f"Empleado {employee.id} - {employee.first_name} {employee.last_name} sincronizado exitosamente al vector DB")
            
        except Exception as e:
            _logger.error(f"Error sincronizando empleado {employee.id}: {e}")
        finally:
            if should_close:
                db_session.close()

    def sync_employees_to_rag(self, business_id: int, db_session=None):
        """
        Sincroniza todos los empleados activos de un negocio a ChromaDB.
        
        Args:
            business_id: ID del negocio
            db_session: Sesión de base de datos (opcional)
        """
        _logger.info(f"Sincronizando todos los empleados del negocio {business_id} al RAG...")
        
        # Usar sesión provista o crear una nueva
        should_close = False
        if db_session is None:
            from ..database import get_database
            db_session = next(get_database())
            should_close = True
        
        try:
            from ..models import Employee
            from ..models.employee import EmployeeStatus
            
            # Obtener todos los empleados activos del negocio
            employees = db_session.query(Employee).filter(
                Employee.business_id == business_id,
                Employee.status == EmployeeStatus.ACTIVE
            ).all()
            
            _logger.info(f"Encontrados {len(employees)} empleados activos para sincronizar")
            
            # Sincronizar cada empleado
            synced_count = 0
            for employee in employees:
                try:
                    self.sync_employee_to_vector_db(employee, db_session)
                    synced_count += 1
                except Exception as e:
                    _logger.error(f"Error sincronizando empleado {employee.id}: {e}")
            
            _logger.info(f"Sincronización completada: {synced_count}/{len(employees)} empleados sincronizados")
            
        except Exception as e:
            _logger.error(f"Error en sincronización masiva de empleados: {e}")
        finally:
            if should_close:
                db_session.close()

    def remove_product_from_vector_db(self, product_id: int, business_id: int):
        """Elimina un producto del vector DB"""
        vector_store = self.get_vector_store(business_id, doc_type="product")
        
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
        vector_store = self.get_vector_store(business_id, doc_type="business")
        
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
        vector_store = self.get_vector_store(business_id, doc_type="knowledge")
        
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

    def remove_service_from_vector_db(self, service_id: int, business_id: int):
        """Elimina un servicio del vector DB"""
        vector_store = self.get_vector_store(business_id, doc_type="service")
        
        if not vector_store:
            _logger.warning(f"No se encontró vector store para negocio {business_id}")
            return None

        try:
            existing_docs = vector_store.get(
                where={"$and": [{"service_id": {"$eq": service_id}}, {"type": {"$eq": "service"}}]}
            )

            if existing_docs and existing_docs['ids']:
                vector_store.delete(ids=existing_docs['ids'])
                _logger.info(f"Servicio {service_id} eliminado del vector DB")
            else:
                _logger.info(f"No se encontraron documentos para eliminar del servicio {service_id}")
                
        except Exception as e:
            _logger.error(f"Error eliminando servicio {service_id}: {e}")

    def remove_employee_from_vector_db(self, employee_id: int, business_id: int):
        """Elimina un empleado del vector DB"""
        vector_store = self.get_vector_store(business_id, doc_type="employee")
        
        if not vector_store:
            _logger.warning(f"No se encontró vector store para negocio {business_id}")
            return None

        try:
            existing_docs = vector_store.get(
                where={"$and": [{"employee_id": {"$eq": employee_id}}, {"type": {"$eq": "employee"}}]}
            )

            if existing_docs and existing_docs['ids']:
                vector_store.delete(ids=existing_docs['ids'])
                _logger.info(f"Empleado {employee_id} eliminado del vector DB")
            else:
                _logger.info(f"No se encontraron documentos para eliminar del empleado {employee_id}")
                
        except Exception as e:
            _logger.error(f"Error eliminando empleado {employee_id}: {e}")

    def _build_employee_context(self, business_id: int) -> str:
        """
        Construye contexto de empleados desde ChromaDB para incluir en prompts.
        Consulta la colección business_{business_id} y retorna información legible.
        
        Returns:
            str: Contexto formateado de empleados o string vacío si no hay datos
        """
        try:
            # Usar el mismo vector store que todo el negocio
            vector_store = self.get_vector_store(business_id)
            
            if not vector_store:
                _logger.warning(f"No se pudo obtener vector store para negocio {business_id}")
                return ""
            
            # Obtener todos los empleados activos (máximo 10) con fallback
            try:
                results = vector_store.similarity_search(
                    "empleados profesionales especialistas",
                    k=10,
                    filter={
                        "$and": [
                            {"business_id": {"$eq": business_id}},
                            {"type": {"$eq": "employee"}},
                            {"status": {"$eq": "active"}}
                        ]
                    }
                )
            except Exception as complex_error:
                _logger.debug(f"Filtro complejo falló, intentando filtro simple: {complex_error}")
                try:
                    results = vector_store.similarity_search(
                        "empleados profesionales especialistas",
                        k=10,
                        filter={"type": "employee", "status": "active"}
                    )
                except Exception as simple_error:
                    _logger.debug(f"Filtro simple falló, búsqueda sin filtros: {simple_error}")
                    all_results = vector_store.similarity_search(
                        "empleados profesionales especialistas",
                        k=20
                    )
                    results = [
                        doc for doc in all_results
                        if doc.metadata.get("type") == "employee" and doc.metadata.get("status") == "active"
                    ][:10]
            
            if not results:
                _logger.info(f"No se encontraron empleados activos para negocio {business_id}")
                return ""
            
            _logger.info(f"✅ Encontrados {len(results)} empleados activos")
            
            # Construir contexto legible
            context = "👥 PROFESIONALES DISPONIBLES:\n"
            
            for doc in results:
                metadata = doc.metadata
                employee_name = metadata.get("full_name", "Profesional")
                role = metadata.get("role", "").replace("_", " ").title()
                specialization = metadata.get("specialization", "")
                service_count = metadata.get("service_count", 0)
                
                # Extraer servicios del contenido del documento
                content_lines = doc.page_content.split('\n')
                services_line = [line for line in content_lines if line.startswith('🔧')]
                
                context += f"\n• {employee_name} ({role})"
                if specialization:
                    context += f" - {specialization}"
                if service_count > 0:
                    context += f" | {service_count} servicio(s)"
                if services_line:
                    # Mostrar primera línea de servicios (sin emoji)
                    services_text = services_line[0].replace('🔧 SERVICIOS: ', '').strip()
                    if len(services_text) > 80:
                        services_text = services_text[:80] + "..."
                    context += f"\n  Servicios: {services_text}"
            
            _logger.info(f"✅ Contexto de empleados construido exitosamente: {len(results)} profesionales")
            _logger.debug(f"Contexto completo generado:\n{context}")
            return context
            
        except Exception as e:
            _logger.error(f"❌ Error construyendo contexto de empleados para negocio {business_id}: {e}", exc_info=True)
            return ""

    async def retrieve_from_vector_db(
        self, 
        query: str, 
        business_id: int, 
        k: int = 5,
        doc_types: List[str] = None,
        metadata_filters: Dict = None,
        k_distribution: Dict[str, int] = None
    ) -> list[Document]:
        """
        Recuperación multi-collection: busca directamente en collections separadas
        
        Args:
            query: Query de búsqueda (preferiblemente expandida)
            business_id: ID del negocio
            k: Número total de documentos a recuperar
            doc_types: Tipos a buscar ["service", "employee", "knowledge"]
            metadata_filters: Filtros adicionales (ej: requires_appointment=True)
            k_distribution: Distribución de k por tipo {"service": 5, "employee": 3}
        
        Returns:
            Lista de documentos ordenados por relevancia
        """

        _logger.info(f"[RAG Multi-Collection] Query: '{query[:60]}...' en negocio {business_id}")
        _logger.info(f"[RAG Multi-Collection] Config: doc_types={doc_types}, k={k}")
        
        # Determinar tipos de documentos a buscar
        if doc_types is None:
            doc_types = ["service", "knowledge", "business"]
            _logger.info(f"[RAG Multi-Collection] Usando tipos por defecto: {doc_types}")
        
        all_results = []
        
        # ═══════════════════════════════════════════════════════════════
        # 🆕 BÚSQUEDA POR COLLECTION SEPARADA (sin filtros post-búsqueda)
        # ═══════════════════════════════════════════════════════════════
        
        for doc_type in doc_types:
            # Obtener collection específica para este tipo
            vector_store = self.get_vector_store(business_id, doc_type)
            
            if not vector_store:
                _logger.warning(f"Vector store no disponible para {doc_type}_{business_id}")
                continue
            
            # Determinar k para este tipo específico
            if k_distribution and doc_type in k_distribution:
                k_target = k_distribution[doc_type]
            else:
                # Distribuir equitativamente
                k_target = max(1, k // len(doc_types))
            
            _logger.info(f"  → Buscando {k_target} docs en collection '{doc_type}s_{business_id}'")
            
            try:
                # 🔥 BÚSQUEDA DIRECTA (collection ya filtrada por tipo)
                if metadata_filters:
                    # Solo aplicar filtros de negocio (ej: requires_appointment)
                    results = vector_store.similarity_search(
                        query, 
                        k=k_target,
                        filter=metadata_filters
                    )
                else:
                    results = vector_store.similarity_search(query, k=k_target)
                
                _logger.info(f"  ✓ Recuperados {len(results)} docs de tipo '{doc_type}'")
                all_results.extend(results)
                
            except Exception as e:
                _logger.error(f"Error buscando en collection {doc_type}_{business_id}: {e}")
                continue
        
        # Limitar al k total solicitado
        final_results = all_results[:k]
        
        if final_results:
            doc_types_count = {}
            for doc in final_results:
                dtype = doc.metadata.get('type', 'unknown')
                doc_types_count[dtype] = doc_types_count.get(dtype, 0) + 1
            _logger.info(f"[RAG Multi-Collection] ✅ Total: {len(final_results)} docs - {doc_types_count}")
        else:
            _logger.warning(f"[RAG Multi-Collection] ⚠️ NO se recuperaron documentos")
        
        return final_results

    async def _generate_fallback_response(self, context_docs: List[Document]) -> str:
        """Respuesta de fallback cuando no hay LLM disponible"""
        if not context_docs:
            return "Lo siento, no encontré información sobre eso en nuestro catálogo."
        


    def _format_context_documents(self, context_docs: List[Document]) -> str:
        """Formatea documentos de contexto para el prompt de manera clara"""
        if not context_docs:
            return ""
        
        formatted_context = ""
        
        # Separar por tipos de documentos (prioridad para servicios)
        service_docs = [doc for doc in context_docs if doc.metadata.get("type") == "service"]
        employee_docs = [doc for doc in context_docs if doc.metadata.get("type") == "employee"]
        knowledge_docs = [doc for doc in context_docs if doc.metadata.get("type") == "knowledge"]
        business_docs = [doc for doc in context_docs if doc.metadata.get("type") == "business"]
        
        # Servicios tienen prioridad (negocio de servicios profesionales)
        if service_docs:
            formatted_context += "🔧 SERVICIOS PROFESIONALES DISPONIBLES:\n"
            for doc in service_docs[:3]:  # Máximo 3 servicios
                formatted_context += f"• {doc.page_content}\n\n"

        if employee_docs:
            if formatted_context:
                formatted_context += "\n"
            formatted_context += "👥 PROFESIONALES:\n"
            for doc in employee_docs[:3]:  # Máximo 3 empleados
                # Extraer solo nombre y especialización del contenido
                content_lines = doc.page_content.split('\n')
                if content_lines:
                    formatted_context += f"• {content_lines[0]}\n"  # Primera línea (nombre + rol)
        
        if knowledge_docs:
            if formatted_context:
                formatted_context += "\n"
            formatted_context += "📚 INFORMACIÓN ADICIONAL:\n"
            for doc in knowledge_docs[:2]:  # Máximo 2 documentos de conocimiento
                formatted_context += f"• {doc.page_content}\n\n"
        
        if business_docs:
            if formatted_context:
                formatted_context += "\n"
            formatted_context += "🏪 INFORMACIÓN DEL NEGOCIO:\n"
            formatted_context += f"• {business_docs[0].page_content}\n"
        
        return formatted_context.strip()
        
    async def _fallback_basic_pipeline(self, user_query: str, business_id: int, conversation_context: str) -> str:
        """Pipeline básico de fallback en caso de error en el análisis"""
        _logger.info("Usando pipeline RAG básico como fallback")
        
        if not self._should_retrieve_documents(user_query):
            # Respuesta simple para saludos/despedidas
            system_content = """Eres Iris, asistente virtual de ventas amigable.
            
    Responde de manera cordial y pregunta en qué puedes ayudar si es un saludo.
    Si es una despedida, responde cordialmente.
    Mantén respuestas cortas (máximo 50 palabras)."""

            human_content = f"Cliente dice: '{user_query}'"

            try:
                if self.llm:
                    response = self.llm.invoke([
                        SystemMessage(content=system_content),
                        HumanMessage(content=human_content)
                    ])
                    return response.content.strip()
                else:
                    return "¡Hola! Soy Iris, tu asistente de ventas. ¿En qué puedo ayudarte hoy?"
            except Exception as e:
                _logger.error(f"Error en fallback simple: {e}")
                return "¡Hola! Soy Iris, tu asistente de ventas. ¿En qué puedo ayudarte hoy?"
        
        documents = await self.retrieve_from_vector_db(user_query, business_id)

        if self.llm:
            return await self.generate_response_with_llm(
                user_query, self.llm, documents, conversation_context
            )
        else:
            return await self._generate_fallback_response(documents)

# Instancia global del servicio RAG
rag_service = RAGService()

def initialize_vector_db_for_business(business_id: int):
    """
    Inicializa vector DB para un negocio (llamar al startup)
    
    ESTRATEGIA ACTUAL: Sync completo al startup
    - Pro: Primera consulta instantánea
    - Contra: Startup lento con muchos negocios
    
    TODO FUTURO: Migrar a lazy loading para startups <1s
    """
    db = next(get_database())
    try:
        from app.models import Service, Employee
        from app.models.service import ServiceStatus
        from app.models.employee import EmployeeStatus
        
        business = db.query(Business).filter(Business.id == business_id).first()
        if not business:
            _logger.warning(f"No se encontró el negocio con ID {business_id}")
            return
        
        _logger.info(f"📦 Inicializando vector DB para negocio {business_id}: {business.name}")
        
        # 1. Sincronizar información del negocio (🆕 con db_session para categorías)
        rag_service.sync_business_to_vector_db(business, db_session=db)
        
        # 2. Sincronizar servicios activos
        services = db.query(Service).filter(
            Service.business_id == business_id,
            Service.status == ServiceStatus.ACTIVE
        ).all()
        
        for service in services:
            rag_service.sync_service_to_vector_db(service)
        
        # 3. Sincronizar empleados activos
        employees = db.query(Employee).filter(
            Employee.business_id == business_id,
            Employee.status == EmployeeStatus.ACTIVE
        ).all()
        
        for employee in employees:
            rag_service.sync_employee_to_vector_db(employee, db)
        
        # 4. Sincronizar knowledge documents (si existen)
        try:
            from app.models import KnowledgeDocument
            knowledge_docs = db.query(KnowledgeDocument).filter(
                KnowledgeDocument.business_id == business_id
            ).all()
            
            for doc in knowledge_docs:
                rag_service.sync_knowledge_to_vector_db(doc)
            
            _logger.info(
                f"✅ Vector DB inicializado para '{business.name}': "
                f"{len(services)} servicios, {len(employees)} empleados, "
                f"{len(knowledge_docs)} documentos"
            )
        except Exception as knowledge_error:
            # Knowledge es opcional
            _logger.info(
                f"✅ Vector DB inicializado para '{business.name}': "
                f"{len(services)} servicios, {len(employees)} empleados"
            )
            
    except Exception as e:
        _logger.error(f"❌ Error inicializando vector DB para negocio {business_id}: {e}")
    finally:
        db.close()

def sync_product_to_rag(product: Product):
    """Sincroniza producto individual al RAG (llamar al crear/actualizar)"""
    rag_service.sync_product_to_vector_db(product)

def sync_service_to_rag(service):
    """Sincroniza servicio individual al RAG (llamar al crear/actualizar)"""
    rag_service.sync_service_to_vector_db(service)

def sync_business_to_rag(business: Business, db_session=None):
    """
    Sincroniza negocio al RAG (llamar al crear/actualizar).
    🆕 Ahora acepta db_session para incluir resumen de categorías de servicios.
    """
    rag_service.sync_business_to_vector_db(business, db_session=db_session)

def remove_product_from_rag(product_id: int, business_id: int):
    """Elimina producto del RAG (llamar al eliminar)"""
    rag_service.remove_product_from_vector_db(product_id, business_id)

def remove_service_from_rag(service_id: int, business_id: int):
    """Elimina servicio del RAG (llamar al eliminar)"""
    rag_service.remove_service_from_vector_db(service_id, business_id)

def remove_business_from_rag(business_id: int):
    """Elimina negocio del RAG (llamar al eliminar)"""
    rag_service.remove_business_from_vector_db(business_id)

def sync_employee_to_rag(employee, db_session=None):
    """Sincroniza empleado individual al RAG (llamar al crear/actualizar)"""
    rag_service.sync_employee_to_vector_db(employee, db_session)

def sync_employees_to_rag(business_id: int, db_session=None):
    """Sincroniza todos los empleados activos de un negocio al RAG"""
    rag_service.sync_employees_to_rag(business_id, db_session)

def remove_employee_from_rag(employee_id: int, business_id: int):
    """Elimina empleado del RAG (llamar al eliminar/desactivar)"""
    rag_service.remove_employee_from_vector_db(employee_id, business_id)