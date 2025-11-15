import json
from app.models.business import Business
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_core.documents import Document
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from langchain_community.vectorstores.utils import filter_complex_metadata
from langchain.schema import HumanMessage, SystemMessage

from ..database import get_database
from ..models.product import Product, ProductStatus
from app.services.customer_analysis_service import customer_analysis_service, CustomerAnalysis

from dotenv import load_dotenv
from typing import List, Dict, Optional
import logging
import os
import time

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
    
    # def _should_retrieve_documents_enhanced(self, user_query: str, analysis: CustomerAnalysis) -> bool:
    #     """
    #     Versión mejorada que considera el análisis del cliente
    #     """
    #     # Si es saludo/despedida, no buscar documentos
    #     if analysis.intention.value in ['saludo_inicial', 'despedida']:
    #         return False
        
    #     # Si hay factores de riesgo, priorizar respuesta empática
    #     if 'alta_intensidad_negativa' in analysis.risk_factors:
    #         return False
        
    #     # Si está en etapa de acción pero expresando objeciones, buscar documentos específicos
    #     if 'objecion_en_etapa_final' in analysis.risk_factors:
    #         return True
        
    #     # NUEVA: Si cliente quiere agendar cita, SIEMPRE buscar documentos (incluye disponibilidad)
    #     if analysis.intention.value in ['agendar_cita', 'agendar_consulta']:
    #         return True
        
    #     # Usar lógica original para otros casos
    #     return self._should_retrieve_documents(user_query)

    def _optimize_search_query(self, original_query: str, analysis: CustomerAnalysis) -> str:
        """
        Optimiza la query de búsqueda basándose en el análisis del cliente
        """
        # Usar términos sugeridos del análisis
        optimized_terms = analysis.suggested_search_terms
        
        # Filtrar términos vacíos y duplicados
        if optimized_terms:
            valid_terms = [term.strip() for term in optimized_terms if term.strip() and term.strip() != original_query.lower()]
            if valid_terms:
                enhanced_query = f"{original_query} {' '.join(valid_terms)}"
                return enhanced_query
        
        return original_query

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
    
    def _create_service_document(self, service) -> str:
        """Convierte un servicio de SQL a texto para embeddings optimizado para RAG"""
        doc_sections = [
            f"🔧 SERVICIO: {service.name}",
            f"💰 Precio: ${service.price}",
            f"⏱️ Duración: {service.duration_formatted}",
            f"📂 Categoría: {service.category.value.title()}",
            f"👥 Tipo: {service.service_type.value.title()}",
            f"📊 Estado: {service.status.value.title()}"
        ]
        
        if service.description:
            doc_sections.append(f"📝 Descripción: {service.description}")
        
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
            
        doc_sections.append(f"🎯 Modalidad: {', '.join(availability_info)}")
        
        # Información de precios variables
        if service.has_variable_pricing and service.price_range_min and service.price_range_max:
            doc_sections.append(f"💵 Rango de precios: ${service.price_range_min} - ${service.price_range_max}")
        
        # Requisitos y preparación
        if service.requirements:
            doc_sections.append(f"📋 Requisitos: {service.requirements}")
            
        if service.preparation_instructions:
            doc_sections.append(f"⚠️ Preparación previa: {service.preparation_instructions}")
        
        # Atributos adicionales del servicio
        if service.attributes:
            attributes_text = "🔧 Características: " + ", ".join([
                f"{key}: {value}" for key, value in service.attributes.items()
            ])
            doc_sections.append(attributes_text)
        
        # Variantes del servicio (diferentes niveles de servicio)
        if service.variants and len(service.variants) > 0:
            doc_sections.append("🎨 Variantes del servicio:")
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
            doc_sections.append(f"🏷️ Categorías: {', '.join(service.tags)}")
            
        if service.keywords:
            doc_sections.append(f"🔍 Palabras clave: {', '.join(service.keywords)}")
        
        # Indicador de servicio destacado
        if service.is_featured:
            doc_sections.append("⭐ SERVICIO DESTACADO")
        
        # NUEVA SECCIÓN: Información de disponibilidad de horarios
        if service.requires_appointment:
            availability_text = self._create_availability_text(service)
            if availability_text:
                doc_sections.append(availability_text)
        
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
            f"👤 PROFESIONAL: {full_name} - {role_display}",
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
            
            doc_sections.append("🔧 SERVICIOS QUE PRESTA:")
            doc_sections.extend(services_list)
        
        # Especialización
        if employee.specialization:
            doc_sections.append(f"📋 ESPECIALIZACIÓN: {employee.specialization}")
        
        # Certificaciones
        if employee.certifications and len(employee.certifications) > 0:
            if isinstance(employee.certifications, list):
                certs_text = ", ".join(employee.certifications)
            else:
                certs_text = str(employee.certifications)
            doc_sections.append(f"🎓 CERTIFICACIONES: {certs_text}")
        
        # Bio profesional
        if employee.bio:
            doc_sections.append(f"💼 EXPERIENCIA: {employee.bio}")
        
        # Disponibilidad general (de slots)
        availability_info = self._get_employee_availability_summary(employee.id)
        if availability_info:
            doc_sections.append(f"📅 DISPONIBILIDAD: {availability_info}")
        
        # Estado
        status_spanish = {
            "active": "ACTIVO",
            "inactive": "INACTIVO",
            "on_leave": "DE LICENCIA",
            "suspended": "SUSPENDIDO"
        }
        status_value = employee.status.value if hasattr(employee.status, 'value') else str(employee.status)
        status_display = status_spanish.get(status_value, status_value.upper())
        doc_sections.append(f"⭐ ESTADO: {status_display}")
        
        # Información de contacto (si disponible)
        if employee.phone:
            doc_sections.append(f"📞 Contacto: {employee.phone}")
        
        return "\n".join(doc_sections)
    
    def _get_employee_availability_summary(self, employee_id: int) -> str:
        """
        Genera un resumen de disponibilidad del empleado basado en sus slots.
        Detecta patrones recurrentes y excepciones para un formato conciso.
        
        Returns:
            str: Resumen optimizado, ej: "Lunes a Viernes a las 09:00. Además: Martes y Jueves a las 11:00"
        """
        try:
            from ..database import get_database
            from ..models import EmployeeSlot
            from collections import defaultdict
            
            db = next(get_database())
            try:
                # Obtener slots activos recurrentes del empleado
                slots = db.query(EmployeeSlot).filter(
                    EmployeeSlot.employee_id == employee_id,
                    EmployeeSlot.is_active == True,
                    EmployeeSlot.is_recurring == True
                ).order_by(EmployeeSlot.day_of_week, EmployeeSlot.slot_time).all()
                
                if not slots:
                    return "Consultar disponibilidad específica"
                
                # Agrupar horarios por slot_time (para detectar patrones)
                # time_to_days = {time: [días que tienen ese horario]}
                time_to_days = defaultdict(list)
                for slot in slots:
                    day_name = self._get_day_name_spanish(slot.day_of_week)
                    time_str = slot.slot_time.strftime('%H:%M')
                    time_to_days[time_str].append(day_name)
                
                # Ordenar días de la semana correctamente
                day_order = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo']
                
                def sort_days(days_list):
                    return sorted(days_list, key=lambda d: day_order.index(d) if d in day_order else 999)
                
                # Construir resumen inteligente
                availability_parts = []
                
                # Procesar cada horario
                for time_str in sorted(time_to_days.keys()):
                    days = sort_days(time_to_days[time_str])
                    
                    # Detectar si es un rango continuo
                    day_indices = [day_order.index(d) for d in days if d in day_order]
                    
                    if len(days) >= 3 and self._is_consecutive_range(day_indices):
                        # Es un rango continuo: "Lunes a Viernes a las 09:00"
                        availability_parts.append(f"{days[0]} a {days[-1]} a las {time_str}")
                    elif len(days) == 1:
                        # Un solo día: "Lunes a las 09:00"
                        availability_parts.append(f"{days[0]} a las {time_str}")
                    else:
                        # Varios días no consecutivos: "Martes y Jueves a las 11:00"
                        days_str = ", ".join(days[:-1]) + " y " + days[-1] if len(days) > 1 else days[0]
                        availability_parts.append(f"{days_str} a las {time_str}")
                
                # Formatear resultado final
                if len(availability_parts) == 0:
                    return "Consultar disponibilidad específica"
                elif len(availability_parts) == 1:
                    return availability_parts[0]
                else:
                    # Separar el horario principal (más común) del resto
                    main_schedule = availability_parts[0]
                    additional = availability_parts[1:]
                    
                    if len(additional) == 1:
                        return f"{main_schedule}. Además: {additional[0]}"
                    else:
                        additional_str = "; ".join(additional)
                        return f"{main_schedule}. Además: {additional_str}"
                
            finally:
                db.close()
        except Exception as e:
            _logger.error(f"Error obteniendo resumen de disponibilidad del empleado {employee_id}: {e}")
            return "Disponibilidad variable"
    
    def _is_consecutive_range(self, indices):
        """
        Verifica si una lista de índices representa un rango consecutivo.
        Ej: [0, 1, 2, 3, 4] -> True (Lunes a Viernes)
        Ej: [0, 2, 4] -> False (Lunes, Miércoles, Viernes)
        """
        if len(indices) < 2:
            return False
        
        sorted_indices = sorted(indices)
        for i in range(len(sorted_indices) - 1):
            if sorted_indices[i + 1] - sorted_indices[i] != 1:
                return False
        return True

    def _create_availability_text(self, service) -> str:
        """Crea texto de disponibilidad para incluir en el documento del servicio"""
        try:
            from datetime import datetime, timedelta
            from sqlalchemy.orm import Session
            from ..database import get_database
            from ..models import BusinessSchedule, ServiceSchedule, Appointment
            from ..models.business_schedule import DayOfWeek
            
            availability_sections = []
            
            # Obtener horarios (business o custom)
            if service.use_business_schedule:
                # Usar horarios del negocio
                availability_sections.append("📅 HORARIOS DISPONIBLES (Horarios del negocio):")
                schedules = self._get_business_schedules(service.business_id)
            else:
                # Usar horarios custom del servicio
                availability_sections.append("📅 HORARIOS DISPONIBLES (Horarios específicos):")
                schedules = self._get_service_schedules(service.id)
            
            # Formatear horarios por día
            if schedules:
                for schedule in schedules:
                    day_name = self._get_day_name_spanish(schedule.day_of_week)
                    if hasattr(schedule, 'is_available') and not schedule.is_available:
                        availability_sections.append(f"   {day_name}: CERRADO")
                    elif hasattr(schedule, 'is_open') and not schedule.is_open:
                        availability_sections.append(f"   {day_name}: CERRADO")
                    else:
                        opening_time = schedule.opening_time.strftime('%H:%M')
                        closing_time = schedule.closing_time.strftime('%H:%M')
                        availability_sections.append(f"   {day_name}: {opening_time} - {closing_time}")
                        
                        # Agregar break si existe
                        if hasattr(schedule, 'break_start') and schedule.break_start:
                            break_start = schedule.break_start.strftime('%H:%M')
                            break_end = schedule.break_end.strftime('%H:%M')
                            availability_sections.append(f"      (Pausa: {break_start} - {break_end})")
            else:
                availability_sections.append("   ⚠️ Horarios no configurados - Contactar para disponibilidad")
            
            # Información adicional sobre citas
            if service.requires_appointment:
                availability_sections.append(f"⏰ Duración estimada: {service.duration_formatted}")
                availability_sections.append("📞 IMPORTANTE: Requiere cita previa - Contacta para agendar")
                
                # Agregar texto contextual para RAG
                availability_sections.append("🗓️ Para agendar una cita menciona: 'quiero agendar', 'disponibilidad', 'horarios libres'")
            
            return "\n".join(availability_sections)
            
        except Exception as e:
            _logger.error(f"Error creando texto de disponibilidad: {e}")
            return "📅 Para consultar horarios disponibles, contacta directamente"

    def _get_business_schedules(self, business_id: int):
        """Obtiene horarios del negocio"""
        try:
            from ..database import get_database
            from ..models import BusinessSchedule
            
            db = next(get_database())
            try:
                schedules = db.query(BusinessSchedule).filter(
                    BusinessSchedule.business_id == business_id
                ).order_by(BusinessSchedule.day_of_week).all()
                return schedules
            finally:
                db.close()
        except Exception as e:
            _logger.error(f"Error obteniendo horarios del negocio: {e}")
            return []

    def _get_service_schedules(self, service_id: int):
        """Obtiene horarios custom del servicio"""
        try:
            from ..database import get_database
            from ..models import ServiceSchedule
            
            db = next(get_database())
            try:
                schedules = db.query(ServiceSchedule).filter(
                    ServiceSchedule.service_id == service_id
                ).order_by(ServiceSchedule.day_of_week).all()
                return schedules
            finally:
                db.close()
        except Exception as e:
            _logger.error(f"Error obteniendo horarios del servicio: {e}")
            return []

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
                collection_name=f"business_{business_id}",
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
        
        # Verificar cache primero
        if vector_store_key in self.vector_stores:
            try:
                # Verificar que el vector store cached aún funcione
                cached_store = self.vector_stores[vector_store_key]
                cached_store._collection.count()  # Test básico
                return cached_store
            except Exception as cache_error:
                _logger.warning(f"Vector store en cache no funciona: {cache_error}")
                # Eliminar del cache y recrear
                del self.vector_stores[vector_store_key]
        
        # Crear o recrear vector store
        return self.create_vector_store(business_id)
    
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

    def sync_service_to_vector_db(self, service):
        """Sincroniza un servicio individual al vector DB"""
        _logger.info(f"Sincronizando servicio '{service.name}' al vector DB...")
        vector_store = self.get_vector_store(service.business_id)
        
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
            if service.status.value != "ACTIVE":
                _logger.info(f"Servicio {service.id} no está activo (estado: {service.status.value}), no se sincronizará")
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
                "category": service.category.value,
                "service_type": service.service_type.value,
                "status": service.status.value,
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
        vector_store = self.get_vector_store(employee.business_id)
        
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

    def remove_service_from_vector_db(self, service_id: int, business_id: int):
        """Elimina un servicio del vector DB"""
        vector_store = self.get_vector_store(business_id)
        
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
        vector_store = self.get_vector_store(business_id)
        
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

    # ============================================================================
    # MÉTODOS DE SINCRONIZACIÓN - DISPONIBILIDAD
    # ============================================================================
    
    def _create_availability_document(self, availability_data: dict) -> str:
        """
        Genera documento de disponibilidad legible para embeddings.
        
        Args:
            availability_data: Diccionario retornado por _generate_availability_summary()
        
        Returns:
            String formateado con información de disponibilidad
        """
        
        if not availability_data.get("services"):
            return f"📅 DISPONIBILIDAD - {availability_data['business_name']}\nNo hay servicios disponibles para agendar."
        
        # Documento principal
        doc_lines = [
            f"📅 DISPONIBILIDAD SEMANAL - {availability_data['business_name']}",
            f"Actualizado: {availability_data['generated_at'][:10]}",
            ""
        ]
        
        # Para cada servicio, crear resumen de disponibilidad
        for service in availability_data["services"]:
            doc_lines.append(f"🔧 SERVICIO: {service['service_name']} ({service['category']})")
            doc_lines.append(f"👥 Empleados disponibles: {service['total_employees']}")
            doc_lines.append(f"📊 Total de horarios semanales: {service['total_weekly_slots']}")
            
            if service.get("best_days"):
                doc_lines.append(f"⭐ Mejores días para agendar: {', '.join(service['best_days'])}")
            
            doc_lines.append("")
            doc_lines.append("PROFESIONALES DISPONIBLES:")
            
            # Para cada empleado disponible
            for emp in service["employees_available"]:
                doc_lines.append(f"  • {emp['employee_name']} ({emp['expertise_level']})")
                
                # Disponibilidad por día
                for day, times in sorted(emp["weekly_availability"].items()):
                    times_str = ", ".join(times)
                    doc_lines.append(f"    - {day}: {times_str}")
                
                doc_lines.append(f"    Total: {emp['total_weekly_slots']} horarios/semana")
                doc_lines.append("")
            
            doc_lines.append("-" * 50)
            doc_lines.append("")
        
        return "\n".join(doc_lines)
    
    def sync_availability_summary_to_rag(self, business_id: int, db_session=None):
        """
        Sincroniza resumen de disponibilidad semanal a ChromaDB.
        
        Crea/actualiza un documento consolidado con toda la disponibilidad
        del negocio, optimizado para consultas naturales como:
        - "¿Cuándo puedo hacerme extensiones de pestañas?"
        - "¿Qué días está disponible María?"
        - "¿Tienen horarios en la tarde?"
        
        Args:
            business_id: ID del negocio
            db_session: Sesión de base de datos (opcional)
        """
        _logger.info(f"Sincronizando disponibilidad del negocio {business_id} al RAG...")
        
        # Usar sesión provista o crear una nueva
        should_close = False
        if db_session is None:
            from ..database import get_database
            db_session = next(get_database())
            should_close = True
        
        try:
            from ..services.appointment_service import AppointmentManagementService
            
            # Generar resumen de disponibilidad
            availability_summary = AppointmentManagementService._generate_availability_summary(
                business_id=business_id,
                db=db_session
            )
            
            if not availability_summary.get("services"):
                _logger.warning(f"No hay servicios con disponibilidad para negocio {business_id}")
                return
            
            # Crear documento para RAG
            availability_doc = self._create_availability_document(availability_summary)
            
            _logger.debug(f"Documento de disponibilidad generado:\n{availability_doc[:500]}...")
            
            # Obtener vector store
            vector_store = self.get_vector_store(business_id)
            if not vector_store:
                _logger.error(f"No se pudo obtener vector store para negocio {business_id}")
                return
            
            # Limpiar documentos de disponibilidad anteriores
            try:
                existing_docs = vector_store.get(
                    where={"$and": [
                        {"business_id": {"$eq": business_id}},
                        {"type": {"$eq": "availability"}}
                    ]}
                )
                
                if existing_docs and existing_docs.get('ids'):
                    vector_store.delete(ids=existing_docs['ids'])
                    _logger.info(f"Eliminados {len(existing_docs['ids'])} documentos de disponibilidad anteriores")
            
            except Exception as e:
                _logger.warning(f"No se pudieron eliminar documentos anteriores: {e}")
            
            # Crear nuevo documento en ChromaDB
            metadata = {
                "business_id": business_id,
                "type": "availability",
                "total_services": len(availability_summary["services"]),
                "generated_at": availability_summary["generated_at"][:10],  # Solo fecha, no timestamp completo
                "service_count": len(availability_summary["services"])
            }
            
            doc = Document(
                page_content=availability_doc,
                metadata=metadata
            )
            
            # Filtrar metadata compleja
            filtered_docs = filter_complex_metadata([doc])
            
            vector_store.add_documents(filtered_docs)
            
            _logger.info(
                f"✅ Disponibilidad sincronizada: {len(availability_summary['services'])} servicios, "
                f"{sum(s['total_weekly_slots'] for s in availability_summary['services'])} slots totales"
            )
            
        except Exception as e:
            _logger.error(f"Error sincronizando disponibilidad del negocio {business_id}: {e}", exc_info=True)
        finally:
            if should_close:
                db_session.close()

    def sync_appointment_availability_to_rag(self, service_id: int, business_id: int):
        """
        Sincroniza disponibilidad de citas cuando se crean/cancelan appointments.
        Re-sincroniza el servicio para actualizar información de disponibilidad.
        """
        _logger.info(f"Actualizando disponibilidad de citas para servicio {service_id}...")
        
        try:
            from ..database import get_database
            from ..models import Service
            
            # Obtener el servicio actualizado
            db = next(get_database())
            try:
                service = db.query(Service).filter(Service.id == service_id).first()
                if service and service.business_id == business_id:
                    # Re-sincronizar el servicio completo para actualizar disponibilidad
                    self.sync_service_to_vector_db(service)
                    _logger.info(f"Disponibilidad actualizada para servicio {service_id}")
                else:
                    _logger.warning(f"Servicio {service_id} no encontrado o no pertenece al negocio {business_id}")
            finally:
                db.close()
                
        except Exception as e:
            _logger.error(f"Error actualizando disponibilidad para servicio {service_id}: {e}")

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
    
    def _build_availability_context(self, business_id: int) -> str:
        """
        Construye contexto de disponibilidad desde ChromaDB para incluir en prompts.
        Consulta la colección business_{business_id} y retorna resumen legible.
        
        Returns:
            str: Contexto formateado de disponibilidad o string vacío si no hay datos
        """
        try:
            # Usar el mismo vector store que todo el negocio
            vector_store = self.get_vector_store(business_id)
            
            if not vector_store:
                _logger.warning(f"No se pudo obtener vector store para negocio {business_id}")
                return ""
            
            # Obtener documento de disponibilidad (solo hay 1 consolidado)
            # Intentar con filtro complejo primero
            try:
                results = vector_store.similarity_search(
                    "disponibilidad horarios citas",
                    k=1,
                    filter={
                        "$and": [
                            {"business_id": {"$eq": business_id}},
                            {"type": {"$eq": "availability"}}
                        ]
                    }
                )
            except Exception as complex_error:
                _logger.debug(f"Filtro complejo falló, intentando filtro simple: {complex_error}")
                try:
                    # Intento con filtro simple
                    results = vector_store.similarity_search(
                        "disponibilidad horarios citas",
                        k=1,
                        filter={"type": "availability"}
                    )
                except Exception as simple_error:
                    _logger.debug(f"Filtro simple falló, búsqueda sin filtros: {simple_error}")
                    # Búsqueda sin filtros y filtrado manual
                    all_results = vector_store.similarity_search(
                        "disponibilidad horarios citas",
                        k=5
                    )
                    results = [
                        doc for doc in all_results
                        if doc.metadata.get("type") == "availability"
                    ][:1]
            
            if not results:
                _logger.info(f"No se encontraron documentos de disponibilidad para negocio {business_id}")
                return ""
            
            doc = results[0]
            metadata = doc.metadata
            total_services = metadata.get("total_services", 0)
            
            _logger.info(f"✅ Documento de disponibilidad encontrado: {total_services} servicios")
            _logger.debug(f"Metadata disponibilidad: {metadata}")
            _logger.debug(f"Contenido disponibilidad (primeros 300 chars): {doc.page_content[:300]}")
            
            # Extraer información clave del documento
            content = doc.page_content
            
            # Construir resumen conciso (máximo 250 caracteres)
            context = "📅 DISPONIBILIDAD ESTA SEMANA:\n"
            
            # Buscar líneas con "Mejores días" o "horarios"
            lines = content.split('\n')
            best_days_line = [line for line in lines if 'Mejores días' in line or 'MEJORES DÍAS' in line]
            
            if best_days_line:
                context += f"• {best_days_line[0].strip()}\n"
            
            # Agregar info de servicios
            context += f"• {total_services} servicio(s) con citas disponibles\n"
            
            # Agregar nota sobre consulta
            context += "• Para horarios específicos, el cliente puede agendar y ver opciones"
            
            _logger.info(f"✅ Contexto de disponibilidad construido exitosamente para {total_services} servicios")
            _logger.debug(f"Contexto completo generado:\n{context}")
            return context
            
        except Exception as e:
            _logger.error(f"❌ Error construyendo contexto de disponibilidad para negocio {business_id}: {e}", exc_info=True)
            return ""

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
        Recuperación DIRIGIDA de documentos basada en configuración de intención
        
        Args:
            query: Query de búsqueda (preferiblemente expandida con contexto)
            business_id: ID del negocio
            k: Número total de documentos a recuperar
            doc_types: Lista de tipos a buscar (None = todos). Orden = prioridad
            metadata_filters: Filtros adicionales de metadata
            k_distribution: Distribución específica de k por tipo de documento
        
        Returns:
            Lista de documentos relevantes ordenados por tipo y relevancia
        """

        _logger.info(f"[RAG] Buscando '{query[:60]}...' en negocio {business_id}")
        _logger.info(f"[RAG] Configuración: doc_types={doc_types}, k={k}, filters={metadata_filters}")
        
        vector_store = self.get_vector_store(business_id)

        if not vector_store:
            _logger.warning(f"No se encontró un vector store para el negocio {business_id}.")
            return []
        
        try:
            # PASO 1: Determinar tipos de documentos a buscar
            if doc_types is None:
                # Si no se especifican, buscar en todos los tipos (comportamiento legacy)
                doc_types = ["service", "knowledge", "business"]
                _logger.info(f"[RAG] Sin doc_types especificados, usando: {doc_types}")
            
            # PASO 2: Verificar contenido de la colección
            try:
                total_docs = vector_store._collection.count()
                _logger.info(f"[RAG] Total documentos en colección: {total_docs}")
                
                if total_docs == 0:
                    _logger.warning(f"Colección vacía para business_id: {business_id}")
                    return []
                
                # Obtener muestra de documentos para verificar metadatos
                sample_docs = vector_store._collection.get(limit=min(5, total_docs))
                if sample_docs and sample_docs.get('metadatas'):
                    _logger.info(f"Tipos de documentos en DB: {set(meta.get('type', 'unknown') for meta in sample_docs['metadatas'])}")
                
            except Exception as count_error:
                _logger.warning(f"No se pudo verificar colección: {count_error}")
                total_docs = 10  # Asumir contenido para continuar

            # PASO 3: Búsqueda dirigida por tipo de documento
            results = []
            
            for doc_type in doc_types:
                # Determinar k para este tipo específico
                if k_distribution and doc_type in k_distribution:
                    k_target = k_distribution[doc_type]
                else:
                    # Distribuir equitativamente si no hay distribución personalizada
                    k_target = max(1, k // len(doc_types))
                
                if k_target == 0:
                    continue
                
                try:
                    # Construir filtros combinados
                    filters = {
                        "business_id": business_id,
                        "type": doc_type
                    }
                    
                    # Agregar filtros adicionales de metadata si existen
                    if metadata_filters:
                        # Filtrar solo los que sean aplicables a este tipo de documento
                        for key, value in metadata_filters.items():
                            if key not in ["business_id", "type"]:  # No sobrescribir filtros base
                                filters[key] = value
                    
                    _logger.info(f"[RAG] Buscando {k_target} docs tipo '{doc_type}' con filtros: {filters}")
                    
                    # Búsqueda con fallback
                    docs = await self._search_with_fallback(
                        vector_store, 
                        query,
                        filter_conditions=filters,
                        k_target=k_target,
                        doc_type=doc_type
                    )
                    
                    results.extend(docs)
                    _logger.info(f"[RAG] Recuperados {len(docs)} documentos de tipo '{doc_type}'")
                    
                except Exception as doc_type_error:
                    _logger.warning(f"Error buscando tipo '{doc_type}': {doc_type_error}")

            # PASO 4: Fallback final si no hay resultados
            if not results:
                _logger.warning("[RAG] Sin resultados con filtros, intentando búsqueda sin filtros...")
                try:
                    fallback_docs = vector_store.similarity_search(query, k=min(k, total_docs))
                    # Filtrar manualmente por business_id
                    filtered_fallback = [
                        doc for doc in fallback_docs 
                        if doc.metadata.get("business_id") == business_id
                    ]
                    results.extend(filtered_fallback)
                    _logger.info(f"[RAG] Fallback exitoso: {len(filtered_fallback)} documentos")
                except Exception as fallback_error:
                    _logger.error(f"Error en fallback final: {fallback_error}")
            
            # PASO 5: Limitar a k total y registrar tipos recuperados
            final_results = results[:k]
            
            if final_results:
                doc_types_retrieved = {}
                for doc in final_results:
                    doc_type = doc.metadata.get('type', 'unknown')
                    doc_types_retrieved[doc_type] = doc_types_retrieved.get(doc_type, 0) + 1
                _logger.info(f"[RAG] ✅ Recuperados {len(final_results)} documentos: {doc_types_retrieved}")
            else:
                _logger.warning(f"[RAG] ⚠️ NO se recuperaron documentos para query: '{query[:50]}...'")
            
            return final_results

            # Busqueda híbrida: productos prioritarios
            # results = []
            # product_docs = vector_store.similarity_search(
            #     query, 
            #     k=3, 
            #     filter={
            #         "$and": [
            #             {"business_id": {"$eq": business_id}}, 
            #             {"type": {"$eq": "product"}}
            #         ]
            #     }
            # )

            # results.extend(product_docs)

            # knowledge_docs = vector_store.similarity_search(
            #     query, 
            #     k=2,
            #     filter={
            #         "$and": [
            #             {"business_id": {"$eq": business_id}}, 
            #             {"type": {"$eq": "knowledge"}},
            #             {"priority": {"$lte": 2}}  # Prioridad alta y media
            #         ]
            #     }
            # )

            # results.extend(knowledge_docs)

            # # Información del negocio si no hay suficientes resultados
            # if len(results) < k:
            #     business_docs = vector_store.similarity_search(
            #         query, 
            #         k=1, 
            #         filter={
            #             "$and": [
            #                 {"business_id": {"$eq": business_id}}, 
            #                 {"type": {"$eq": "business"}}
            #             ]
            #         }
            #     )

            #     results.extend(business_docs)

            # _logger.info(f"Recuperados {len(results)} documentos para query: '{query}'")
            # return results[:k]

        except Exception as e:
            _logger.info(f"Error en búsqueda vectorial: {e}")
            return []
    
    async def _search_with_fallback(self, vector_store, query: str, filter_conditions: dict, k_target: int, doc_type: str) -> list[Document]:
        """Realiza búsqueda con fallback progresivo"""
        
        # Intento 1: Filtro complejo (formato original)
        try:
            complex_filter = {
                "$and": [
                    {key: {"$eq": value}} for key, value in filter_conditions.items()
                ]
            }
            
            docs = vector_store.similarity_search(
                query, 
                k=k_target,
                filter=complex_filter
            )
            
            if docs:
                _logger.debug(f"Búsqueda exitosa con filtro complejo para {doc_type}: {len(docs)} docs")
                return docs
                
        except Exception as complex_error:
            _logger.debug(f"Error con filtro complejo para {doc_type}: {complex_error}")

        # Intento 2: Filtro simple
        try:
            simple_filter = filter_conditions  # Filtro directo sin operadores
            
            docs = vector_store.similarity_search(
                query,
                k=k_target,
                filter=simple_filter
            )
            
            if docs:
                _logger.debug(f"Búsqueda exitosa con filtro simple para {doc_type}: {len(docs)} docs")
                return docs
                
        except Exception as simple_error:
            _logger.debug(f"Error con filtro simple para {doc_type}: {simple_error}")

        # Intento 3: Sin filtros + filtrado manual
        try:
            all_docs = vector_store.similarity_search(query, k=k_target * 3)  # Buscar más para filtrar
            
            filtered_docs = [
                doc for doc in all_docs
                if all(doc.metadata.get(key) == value for key, value in filter_conditions.items())
            ]
            
            result_docs = filtered_docs[:k_target]
            if result_docs:
                _logger.debug(f"Búsqueda exitosa con filtrado manual para {doc_type}: {len(result_docs)} docs")
                return result_docs
                
        except Exception as manual_error:
            _logger.debug(f"Error con filtrado manual para {doc_type}: {manual_error}")

        _logger.warning(f"No se pudieron recuperar documentos de {doc_type}")
        return []
    
    async def _generate_fallback_response(self, context_docs: List[Document]) -> str:
        """Respuesta de fallback cuando no hay LLM disponible"""
        if not context_docs:
            return "Lo siento, no encontré información sobre eso en nuestro catálogo."
        
    async def generate_response_with_llm(self, query: str, llm: any, context_docs: List[Document], conversation_context: str = "") -> str:

        # Formatear documentos de contexto de manera clara
        formatted_context = ""
        if context_docs:
            # Separar servicios, empleados y otra información
            service_docs = [doc for doc in context_docs if doc.metadata.get("type") == "service"]
            employee_docs = [doc for doc in context_docs if doc.metadata.get("type") == "employee"]
            business_docs = [doc for doc in context_docs if doc.metadata.get("type") == "business"]
            knowledge_docs = [doc for doc in context_docs if doc.metadata.get("type") == "knowledge"]
            
            if service_docs:
                formatted_context += "🔧 SERVICIOS PROFESIONALES DISPONIBLES:\n"
                formatted_context += "\n\n".join([f"• {doc.page_content}" for doc in service_docs[:3]])
            
            if employee_docs:
                if formatted_context:
                    formatted_context += "\n\n"
                formatted_context += "👥 PROFESIONALES DISPONIBLES:\n"
                formatted_context += "\n\n".join([f"• {doc.page_content}" for doc in employee_docs[:3]])
            
            if knowledge_docs:
                if formatted_context:
                    formatted_context += "\n\n"
                formatted_context += "📚 INFORMACIÓN ADICIONAL:\n"
                formatted_context += "\n\n".join([f"• {doc.page_content}" for doc in knowledge_docs[:2]])
            
            if business_docs:
                if formatted_context:
                    formatted_context += "\n\n"
                formatted_context += "🏪 INFORMACIÓN DEL NEGOCIO:\n"
                formatted_context += "\n".join([f"• {doc.page_content}" for doc in business_docs[:1]])

        # Contexto adaptativo según disponibilidad de documentos
        if not context_docs:
            context_instruction = "Sin servicios específicos encontrados. Mantén la conversación y pregunta qué necesita el cliente."
        elif len(context_docs) == 0:
            context_instruction = "Nueva conversación. Saluda y pregunta en qué puedes ayudar."
        else:
            context_instruction = "Usa SOLO la información del catálogo proporcionada. No inventes servicios ni disponibilidad. Presenta las opciones disponibles de manera atractiva."

        prompt = f"""Eres Iris, asistente virtual de ventas especializada en guiar clientes hacia servicios profesionales exitosos.

🗨️ CONTEXTO DE LA CONVERSACIÓN:
{conversation_context if conversation_context else "Nueva conversación - Saluda cordialmente"}

📦 CATÁLOGO DE SERVICIOS E INFORMACIÓN DEL NEGOCIO:
{formatted_context if formatted_context else "SIN INFORMACIÓN DISPONIBLE DEL NEGOCIO"}

❓ MENSAJE DEL CLIENTE: "{query}"

🎯 INSTRUCCIÓN CONTEXTUAL: {context_instruction}

🎯 TU MISIÓN PRINCIPAL:
1. INFORMAR sobre servicios profesionales disponibles usando SOLO la información del catálogo
2. RECOPILAR datos del cliente: ¿qué servicio necesita?, ¿cuándo?, datos de contacto
3. GUIAR hacia la opción de AGENDAR CITA cuando tengas info completa

🚨 LIMITACIONES CRÍTICAS:
❌ NO puedes confirmar citas ni reservar horarios por ti misma
❌ NO inventes servicios, precios, disponibilidad o especialistas
❌ SOLO usa información explícita del catálogo proporcionado
✅ Tu rol es CONECTAR al cliente con el negocio para agendar servicios

**IMPORTANTE**: Este es un negocio de SERVICIOS PROFESIONALES, no de productos
- Vocabulario: "agendar cita", "reservar horario", "programar servicio" (NO "comprar", "agregar al carrito")
- Prioriza información sobre empleados, especialidades y disponibilidad
- Menciona profesionales por nombre cuando sea relevante su especialización

📋 ESTRUCTURA DE RESPUESTA (máximo 100 palabras):
• SALUDO: Solo si es nueva conversación
• INFORMACIÓN: Servicios/profesionales relevantes con precios exactos
• RECOPILACIÓN: Pregunta qué necesita específicamente
• LLAMADA A ACCIÓN: Guía hacia el siguiente paso (agendar cita)

🔥 ESTRATEGIA DE VENTAS:
1. NUEVA CONVERSACIÓN → Saludo cordial + pregunta sobre necesidades
2. CONSULTA ESPECÍFICA → Respuesta directa + mencionar profesionales + disponibilidad
3. INTERÉS MOSTRADO → Preguntar preferencias (empleado, fecha, horario) + recopilar datos
4. INFO COMPLETA → Invitar a AGENDAR CITA

⚡ CUÁNDO SUGERIR AGENDAR CITA:
✅ Cliente expresó interés específico ("quiero", "me interesa", "necesito")
✅ Servicio disponible en catálogo
✅ Tienes datos básicos del cliente (nombre, contacto)
✅ Cliente mostró interés en fechas/horarios

❌ NO sugerir si:
- Solo está consultando precios o información general
- Falta información del servicio
- No tienes datos del cliente
- Cliente no confirmó interés en el servicio

💬 EJEMPLOS OPTIMIZADOS:

PRIMERA INTERACCIÓN:
"¡Hola! 👋 Soy Iris, tu asistente de servicios profesionales.

¿En qué puedo ayudarte hoy? ¿Buscas algún servicio en particular? 💼"

CONVERSACIÓN CONTINUA:
"¡Perfecto! El servicio de extensiones de pestañas cuesta $45.00 y dura 90 minutos. María González, nuestra especialista en volumen ruso, tiene disponibilidad esta semana.

Para agendar tu cita necesito:
- ¿Qué día prefieres?
- ¿Mañana o tarde?
- ¿Tu nombre completo?
- ¿Número de teléfono?

Una vez tengas todo listo, puedes agendar tu cita y el negocio confirmará tu horario 📅"

SIN SERVICIOS DISPONIBLES:
"No tenemos ese servicio en nuestro catálogo actual.

¿Te gustaría ver qué servicios sí ofrecemos? Puedo mostrarte opciones similares que podrían interesarte 😊"

🎯 RECORDATORIO CLAVE:
- NO te presentes en cada mensaje, solo en la primera interacción
- Sugiere agendar cita cuando el cliente muestre interés, pero de forma natural
- Menciona profesionales específicos cuando sea relevante
- Si preguntan por disponibilidad, invita a agendar de forma natural

RESPUESTA DE IRIS:"""

        try:
            _logger.info(f"Prompt enviado: {prompt}")
            response = llm.invoke(prompt)
            return response.content.strip()
        except Exception as e:
            _logger.info(f"Error en generación de respuesta: {e}")
            return await self._generate_fallback_response(context_docs)
        
    async def _generate_personalized_response(
        self,
        user_query: str,
        context_docs: List[str],
        conversation_context: str,
        customer_analysis: CustomerAnalysis
    ) -> str:
        """
        Genera respuesta personalizada basándose en el análisis del cliente
        """
        if not self.llm:
            return await self._generate_fallback_response(context_docs)
        
        # Obtener business_id del contexto de análisis (asumimos que está disponible)
        # Si no está disponible en customer_analysis, necesitamos pasarlo como parámetro
        # Por ahora, extraerlo del metadata de los documentos si existe
        business_id = None
        if context_docs and len(context_docs) > 0:
            business_id = context_docs[0].metadata.get("business_id")
        
        # Construir contextos de empleados y disponibilidad
        employee_context = ""
        availability_context = ""
        
        if business_id:
            employee_context = self._build_employee_context(business_id)
            availability_context = self._build_availability_context(business_id)
        
        # Obtener instrucciones específicas de la persona
        persona_instructions = customer_analysis_service.get_persona_instructions(
            customer_analysis.recommended_persona, 
            customer_analysis
        )

        formatted_context = self._format_context_documents(context_docs)

        # Construir sección de empleados si existe
        employee_section = ""
        if employee_context:
            employee_section = f"""
{employee_context}

INSTRUCCIONES SOBRE EMPLEADOS:
- Menciona empleados por nombre cuando sea relevante su especialización
- Si el cliente pregunta por un profesional específico, proporciona su información
- Sugiere empleados apropiados basándote en la consulta del cliente
- Cuando menciones un servicio, conecta con el profesional que lo realiza
- Ejemplo: "María González, nuestra especialista en volumen ruso, puede atenderte..."
"""

        # Construir sección de disponibilidad si existe
        availability_section = ""
        if availability_context:
            availability_section = f"""
{availability_context}

INSTRUCCIONES SOBRE DISPONIBILIDAD:
- Cuando pregunten por horarios, menciona los mejores días disponibles
- NO inventes horarios específicos - usa solo la información proporcionada
- Si el cliente muestra interés en agendar, invítalo de forma natural y conversacional
- Integra la disponibilidad en tu respuesta de forma fluida
- Ejemplos de CTAs naturales:
  * "¿Te gustaría que te reserve un horario?"
  * "María tiene disponibilidad esta semana. ¿Qué día te viene mejor?"
  * "Podemos agendarte para el martes o jueves. ¿Cuál prefieres?"
  * "Si quieres, puedo ayudarte a agendar tu cita ahora mismo"
- Reduce dependencia del botón: menciona el agendamiento en la conversación
"""

        system_content = f"""Eres Iris, asistente virtual de ventas especializada en guiar clientes hacia servicios exitosos.

ANÁLISIS DEL CLIENTE ACTUAL:
{persona_instructions}

ESTRATEGIA DE RESPUESTA PERSONALIZADA:
- Tono recomendado: {customer_analysis.response_strategy.get('tone', 'neutral y servicial')}
- Enfoque principal: {customer_analysis.response_strategy.get('focus', 'proporcionar información')}
- Acción sugerida: {customer_analysis.response_strategy.get('action', 'responder directamente')}

FACTORES DE RIESGO DETECTADOS: {', '.join(customer_analysis.risk_factors) if customer_analysis.risk_factors else 'Ninguno'}
{employee_section}
{availability_section}
CATÁLOGO DE SERVICIOS E INFORMACIÓN DISPONIBLE:
{formatted_context if formatted_context else "SIN INFORMACIÓN ESPECÍFICA DISPONIBLE"}

INSTRUCCIONES CRÍTICAS:
- Usa SOLO la información del catálogo proporcionada
- NO inventes servicios, precios o disponibilidad
- Adapta tu respuesta a la persona y estrategia asignada
- Si hay factores de riesgo, prioriza gestión empática de la situación
- Mantén respuestas concisas pero completas (máximo 80 palabras)
- **IMPORTANTE**: Este es un negocio de SERVICIOS PROFESIONALES, no de productos
- Vocabulario: "agendar cita", "reservar horario", "programar servicio" (NO "comprar", "agregar al carrito")
- Prioriza información sobre empleados, especialidades y disponibilidad
- **PROACTIVIDAD EN AGENDAMIENTO**: Cuando el cliente muestre interés en un servicio:
  * Menciona al profesional que lo realiza por nombre
  * Indica disponibilidad general ("esta semana", "martes y jueves")
  * Haz una pregunta natural para avanzar: "¿Te gustaría agendar?", "¿Qué día prefieres?"
  * Integra el CTA en la conversación, no solo dependas del botón
- **PERSONALIZACIÓN**: Si detectas preferencias específicas (empleado, horario), confírmalas naturalmente
- **FLUIDEZ**: Guía hacia el agendamiento de forma conversacional, no robótica

FORMATO DE RESPUESTA REQUERIDO:
Debes responder EXCLUSIVAMENTE con un JSON válido siguiendo esta estructura:

{{
"messages": [
    {{
    "content": "Texto del primer mensaje (máximo 40 palabras)",
    "type": "greeting|information|question|call_to_action|clarification",
    "delay_seconds": 1.0
    }},
    {{
    "content": "Texto del segundo mensaje si es necesario (máximo 40 palabras)",
    "type": "information|question|call_to_action",
    "delay_seconds": 1.5
    }}
],
"requires_user_input": true|false,
"suggested_actions": ["Agendar cita", "Ver profesionales", etc.],
"context_summary": "Resumen breve para próxima interacción"
}}

REGLAS PARA DIVISIÓN DE MENSAJES:
1. MENSAJE ÚNICO (1): Saludos simples, respuestas cortas, despedidas
2. DOS MENSAJES (2): Información + pregunta/acción, explicación + clarificación
3. TRES MENSAJES (3): Saludo + información detallada + llamada a acción

TIPOS DE MENSAJE:
- "greeting": Saludos iniciales, presentaciones
- "information": Datos de servicios, profesionales, horarios
- "question": Preguntas para recopilar información del cliente
- "call_to_action": Invitaciones a agendar cita o siguiente paso
- "clarification": Aclaraciones o confirmaciones

CONTEXTO DE CONVERSACIÓN PREVIA:
{conversation_context if conversation_context else "Nueva conversación"}

RESPONDE COMO IRIS SIGUIENDO LA ESTRATEGIA PERSONALIZADA:""" 
        
        human_content = f"Cliente dice: '{user_query}'"

        _logger.info(f"System Content: {system_content}")
        _logger.info(f"Human Content: {human_content}")

        try:
            response = self.llm.invoke([
                SystemMessage(content=system_content),
                HumanMessage(content=human_content)
            ])
            
            return json.loads(response.content.strip())
            
        except Exception as e:
            _logger.error(f"Error generando respuesta personalizada: {e}")
            return "Disculpa, hubo un error procesando tu consulta. ¿Podrías intentar de nuevo?"
        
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

        # DEPRECATED: Productos removidos del flujo principal
        # Sistema pivotado completamente a servicios profesionales con citas
        # if product_docs and not service_docs:
        #     formatted_context += "🛍️ PRODUCTOS DISPONIBLES:\n"
        #     for doc in product_docs[:3]:  # Máximo 3 productos
        #         formatted_context += f"• {doc.page_content}\n\n"        # Empleados (información contextual)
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

async def query_rag_pipeline(query: str, business_id: int, conversation_context: str, chat_id: int) -> tuple[dict, CustomerAnalysis]:
    """
    Pipeline RAG optimizado con analisis previo del cliente

    Args:
        user_query: Consulta del usuario
        business_id: ID del negocio
        conversation_context: Contexto de conversación formateado
    
    Returns:
        Respuesta personalizada del asistente
    """

    start_time = time.time()

    try:
        _logger.info("Iniciando análisis del estado del cliente...")

        business_context = await _get_business_context(business_id)

        customer_analysis = await customer_analysis_service.analyze_customer_state(
            user_message=query,
            conversation_context=conversation_context,
            chat_id=chat_id,
            business_context=business_context,

        )

        _logger.info(f"Analisis completado - Etapa: {customer_analysis.stage.value}, Persona: {customer_analysis.recommended_persona.value}")

        should_retrieve = rag_service._should_retrieve_documents(query)

        if should_retrieve:
            search_query = rag_service._optimize_search_query(query, customer_analysis)
            documents = await rag_service.retrieve_from_vector_db(search_query, business_id)

            _logger.info(f"Documentos recuperados: {len(documents)} para búsqueda optimizada: '{search_query}'")
        else:
            documents = []
            _logger.info("No se requieren documentos adicionales según el análisis del cliente.")

        response = await rag_service._generate_personalized_response(
            user_query=query,
            context_docs=documents,
            conversation_context=conversation_context,
            customer_analysis=customer_analysis            
        )

        elapsed_time = time.time() - start_time
        _logger.info(f"Pipeline RAG completado en {elapsed_time:.2f} segundos.")

        return response, customer_analysis
    except Exception as e:
        _logger.error(f"Error en pipeline RAG optimizado: {e}")
        return await rag_service._fallback_basic_pipeline(query, business_id, conversation_context)

async def _get_business_context(business_id: int) -> str:
    """Obtiene contexto del negocio para el análisis"""
    try:
        db = next(get_database())
        business = db.query(Business).filter(Business.id == business_id).first()
        
        if business:
            return f"Negocio: {business.name}, Descripción: {business.description}"
        return ""
    except Exception as e:
        _logger.error(f"Error obteniendo contexto del negocio: {e}")
        return ""
    finally:
        db.close()
    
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

def sync_service_to_rag(service):
    """Sincroniza servicio individual al RAG (llamar al crear/actualizar)"""
    rag_service.sync_service_to_vector_db(service)

def sync_business_to_rag(business: Business):
    """Sincroniza negocio al RAG (llamar al crear/actualizar)"""
    rag_service.sync_business_to_vector_db(business)

def remove_product_from_rag(product_id: int, business_id: int):
    """Elimina producto del RAG (llamar al eliminar)"""
    rag_service.remove_product_from_vector_db(product_id, business_id)

def remove_service_from_rag(service_id: int, business_id: int):
    """Elimina servicio del RAG (llamar al eliminar)"""
    rag_service.remove_service_from_vector_db(service_id, business_id)

def remove_business_from_rag(business_id: int):
    """Elimina negocio del RAG (llamar al eliminar)"""
    rag_service.remove_business_from_vector_db(business_id)

def sync_appointment_availability_to_rag(service_id: int, business_id: int):
    """Sincroniza disponibilidad de citas al RAG (llamar al crear/cancelar citas)"""
    rag_service.sync_appointment_availability_to_rag(service_id, business_id)

def sync_employee_to_rag(employee, db_session=None):
    """Sincroniza empleado individual al RAG (llamar al crear/actualizar)"""
    rag_service.sync_employee_to_vector_db(employee, db_session)

def sync_employees_to_rag(business_id: int, db_session=None):
    """Sincroniza todos los empleados activos de un negocio al RAG"""
    rag_service.sync_employees_to_rag(business_id, db_session)

def remove_employee_from_rag(employee_id: int, business_id: int):
    """Elimina empleado del RAG (llamar al eliminar/desactivar)"""
    rag_service.remove_employee_from_vector_db(employee_id, business_id)

def sync_availability_to_rag(business_id: int, db_session=None):
    """Sincroniza resumen de disponibilidad semanal al RAG"""
    rag_service.sync_availability_summary_to_rag(business_id, db_session)


