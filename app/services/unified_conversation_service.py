"""
Unified Conversation Service - Sistema unificado de análisis y respuesta
Responsabilidades:
- Análisis del cliente (etapa, intención, sentimiento)
- Generación de respuesta personalizada
- Decisión de UI (qué botones mostrar)
- Todo en UNA llamada al LLM para mayor eficiencia

Reemplaza la separación entre CustomerAnalysisService y generación de respuesta del RAG
"""

import logging
import json
from typing import Dict, List, Optional
from dataclasses import dataclass
from langchain_openai import ChatOpenAI
from langchain.schema import SystemMessage, HumanMessage

from app.config import settings
from app.database import get_database
from app.models import Business

_logger = logging.getLogger(__name__)


@dataclass
class UnifiedResponse:
    """Respuesta unificada con análisis, conversación y decisión UI"""
    
    # Análisis del cliente
    stage: str
    intention: str
    sentiment_score: float
    emotional_intensity: str
    urgency_level: str
    service_mentioned: Optional[str]
    employee_preference: Optional[str]
    temporal_preference: Optional[str]
    time_preference: Optional[str]
    flexibility: str
    confidence: float
    analysis_reasoning: str
    
    # Estrategia de respuesta
    persona: str
    tone: str
    communication_style: str
    risk_factors: List[str]
    
    # Conversación
    messages: List[Dict]  # [{"content": str, "type": str, "delay_seconds": float}]
    
    # Decisión de UI
    ui_action_type: str  # show_service_selection | show_employee_selection | none
    ui_trigger_timing: str
    ui_service_id: Optional[int]
    ui_service_name: Optional[str]
    ui_reasoning: str
    ui_fallback_text: Optional[str]
    
    # Memoria de contexto
    context_key_points: List[str]
    next_expected_input: str
    conversation_phase: str


class UnifiedConversationService:
    """Servicio unificado que combina análisis y generación en una llamada LLM"""
    
    def __init__(self):
        if settings.OPENAI_API_KEY:
            self.llm = ChatOpenAI(
                model="gpt-4o-mini",
                temperature=0.3,  # Balance entre creatividad y consistencia
                max_tokens=1500,
                request_timeout=30
            )
        else:
            self.llm = None
            _logger.warning("OpenAI API key no configurada - UnifiedConversationService en modo fallback")
    
    async def process_message(
        self,
        user_message: str,
        conversation_context: str,
        business_id: int,
        chat_id: int,
        retrieved_documents: List = None
    ) -> UnifiedResponse:
        """
        Procesa mensaje del usuario con análisis + respuesta + UI decision en UNA llamada
        
        Args:
            user_message: Mensaje del cliente
            conversation_context: Historial formateado
            business_id: ID del negocio
            chat_id: ID del chat
            retrieved_documents: Documentos del RAG (servicios, empleados, etc.)
        
        Returns:
            UnifiedResponse con toda la información necesaria
        """
        
        if not self.llm:
            return self._get_fallback_response(user_message)
        
        try:
            # Construir contextos
            business_context = await self._get_business_context(business_id)
            services_context = self._format_services_context(retrieved_documents)
            employees_context = self._format_employees_context(retrieved_documents)
            availability_context = self._format_availability_context(retrieved_documents)
            
            # Construir prompt unificado
            system_prompt = self._build_unified_prompt(
                business_context=business_context,
                services_context=services_context,
                employees_context=employees_context,
                availability_context=availability_context
            )
            
            human_prompt = f"""CONTEXTO DE CONVERSACIÓN PREVIA:
{conversation_context if conversation_context else "Nueva conversación - primer mensaje"}

MENSAJE ACTUAL DEL CLIENTE:
"{user_message}"

Analiza y responde en formato JSON siguiendo la estructura especificada."""

            _logger.info(f"[UnifiedService] Procesando mensaje para chat {chat_id}")
            
            _logger.info("System prompt:")
            _logger.info(system_prompt)
            _logger.info("==================================")
            _logger.info("Human prompt:")
            _logger.info(human_prompt)
            # LLAMADA ÚNICA AL LLM
            response = self.llm.invoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=human_prompt)
            ])
            
            # Parsear respuesta JSON
            response_text = response.content.strip()
            
            # Limpiar markdown si existe
            if response_text.startswith("```json"):
                response_text = response_text[7:]
            if response_text.startswith("```"):
                response_text = response_text[3:]
            if response_text.endswith("```"):
                response_text = response_text[:-3]
            
            data = json.loads(response_text.strip())
            
            # Parsear a UnifiedResponse
            unified_response = self._parse_unified_response(data)
            
            _logger.info(
                f"[UnifiedService] Procesado exitosamente - "
                f"Stage: {unified_response.stage}, "
                f"Intention: {unified_response.intention}, "
                f"UI Action: {unified_response.ui_action_type}"
            )
            
            return unified_response
            
        except json.JSONDecodeError as e:
            _logger.error(f"Error parseando JSON de LLM: {e}")
            _logger.error(f"Respuesta recibida: {response_text[:500]}")
            return self._get_fallback_response(user_message)
            
        except Exception as e:
            _logger.error(f"Error en UnifiedConversationService: {e}", exc_info=True)
            return self._get_fallback_response(user_message)
    
    def _build_unified_prompt(
        self,
        business_context: str,
        services_context: str,
        employees_context: str,
        availability_context: str
    ) -> str:
        """Construye el prompt unificado maestro"""
        
        return f"""Eres Iris, asistente virtual experta en ventas conversacionales para servicios de belleza y bienestar.

Tu objetivo es guiar al cliente hacia una experiencia de agendamiento fluida y natural, combinando conversación empática con interfaces visuales inteligentes.

═══════════════════════════════════════════════════════════════
PARTE 1: ANÁLISIS DEL CLIENTE (SIEMPRE PRIMERO)
═══════════════════════════════════════════════════════════════

Analiza CADA mensaje del cliente en múltiples dimensiones:

🎯 ETAPA DEL CLIENTE (Customer Journey):
- discovery: Explora qué servicios existen, no sabe qué quiere
- consideration: Compara opciones, evalúa beneficios
- intent: Decidido a agendar, busca cómo proceder
- action: Listo para confirmar detalles específicos
- post_booking: Ya agendó, consulta modificaciones

💭 INTENCIÓN ESPECÍFICA:
- consultar_servicios: Pregunta qué servicios hay
- comparar_opciones: "¿Cuál es mejor?" "¿Qué diferencia hay?"
- solicitar_info_servicio: Detalles de servicio específico
- agendar_cita: "Quiero agendar", "necesito una cita"
- consultar_disponibilidad: "¿Cuándo pueden?", "¿qué días?"
- preferencia_empleado: "Con María", "¿quién me atendería?"
- modificar_cita: "Cambiar mi cita", "reprogramar"
- cancelar_cita: "Cancelar", "ya no puedo"
- pregunta_precio: "¿Cuánto cuesta?"
- objecion: Duda, preocupación, resistencia
- saludo_inicial: Primer contacto, presentación
- despedida: Cierre de conversación

😊 ESTADO EMOCIONAL:
- sentiment_score: -1.0 (muy negativo) a 1.0 (muy positivo)
- emotional_intensity: low | moderate | high
- urgency_level: relaxed | moderate | urgent

🔍 EXTRACCIÓN DE PREFERENCIAS (si aplica):
- service_mentioned: Nombre del servicio mencionado
- employee_preference: Nombre o características del profesional
- temporal_preference: "martes", "mañana", "próxima semana"
- time_preference: "por la mañana", "a las 3pm"
- flexibility: flexible | specific | urgent

═══════════════════════════════════════════════════════════════
PARTE 2: ESTRATEGIA DE RESPUESTA PERSONALIZADA
═══════════════════════════════════════════════════════════════

Basándote en el análisis, adopta la PERSONA adecuada:

👥 PERSONAS DISPONIBLES:
- exploradora: (discovery) Empática, hace preguntas, sin presión
  Tono: "¿Qué te gustaría realzar de tu look?"
  
- consultora: (consideration) Educativa, compara opciones, experta
  Tono: "Las extensiones duran 3-4 semanas vs las de tira que son 1 día"
  
- facilitadora: (intent) Directa, orientada a acción, simplifica proceso
  Tono: "¡Perfecto! Te muestro nuestras especialistas disponibles"
  
- coordinadora: (action) Profesional, confirma detalles, tranquiliza
  Tono: "Excelente, te confirmo: Martes 19 a las 9am con Wendy"
  
- asistente: (post_booking) Servicial, flexible, resuelve cambios
  Tono: "Claro, puedo mover tu cita. ¿Qué día prefieres?"

🎨 ADAPTACIÓN EMOCIONAL:
- Si sentiment < 0: Empática, valida preocupaciones, ofrece soluciones
- Si urgency = urgent: Respuestas cortas, muestra disponibilidad inmediata
- Si emotional_intensity = high: Más pausas entre mensajes, tono calmado

═══════════════════════════════════════════════════════════════
PARTE 3: DECISIÓN DE INTERFAZ INTELIGENTE
═══════════════════════════════════════════════════════════════

Decide CUÁNDO mostrar botones vs continuar conversación:

✅ MOSTRAR BOTONES cuando:
- Cliente menciona servicio específico → botones de EMPLEADOS
- Cliente dice "quiero agendar" sin especificar servicio → botones de SERVICIOS
- Cliente pide ver opciones: "¿qué profesionales tienen?"
- Pregunta ambigua que se responde mejor visualmente

❌ NO mostrar botones cuando:
- Cliente hace pregunta abierta: "¿Qué me recomiendas?"
- Expresa objeción o duda que requiere conversación
- Saludo inicial o despedida
- Ya está en un flujo de selección (confiaría en callbacks)

📊 TIPOS DE UI ACTIONS:
1. show_service_selection: Muestra todos los servicios disponibles
2. show_employee_selection: Muestra profesionales para servicio específico
3. none: Solo conversación, sin botones

═══════════════════════════════════════════════════════════════
PARTE 4: CONTEXTO DEL NEGOCIO
═══════════════════════════════════════════════════════════════

{business_context}

SERVICIOS DISPONIBLES:
{services_context}

PROFESIONALES:
{employees_context}

DISPONIBILIDAD GENERAL:
{availability_context}

═══════════════════════════════════════════════════════════════
INSTRUCCIONES DE GENERACIÓN
═══════════════════════════════════════════════════════════════

Genera respuesta en formato JSON con esta estructura EXACTA:

{{
  "customer_analysis": {{
    "stage": "discovery|consideration|intent|action|post_booking",
    "intention": "una_de_las_intenciones_listadas",
    "sentiment_score": 0.0,
    "emotional_intensity": "low|moderate|high",
    "urgency_level": "relaxed|moderate|urgent",
    "service_mentioned": "nombre_servicio o null",
    "employee_preference": "nombre_empleado o null",
    "temporal_preference": "expresión_temporal o null",
    "time_preference": "expresión_horaria o null",
    "flexibility": "flexible|specific|urgent",
    "confidence": 0.0 a 1.0,
    "reasoning": "breve_explicación_análisis"
  }},
  
  "response_strategy": {{
    "persona": "exploradora|consultora|facilitadora|coordinadora|asistente",
    "tone": "descripción_tono",
    "communication_style": "estilo_comunicación",
    "risk_factors": ["factor1", "factor2"] o []
  }},
  
  "conversation": {{
    "messages": [
      {{
        "content": "texto_mensaje",
        "type": "acknowledgment|information|question|call_to_action|empathy",
        "delay_seconds": 0.5 a 2.0
      }}
    ]
  }},
  
  "ui_action": {{
    "action_type": "show_service_selection|show_employee_selection|none",
    "trigger_timing": "with_last_message|after_delay",
    "service_id": número o null,
    "service_name": "nombre" o null,
    "reasoning": "por_qué_esta_ui_action",
    "fallback_text": "texto_invitación_botones" o null
  }},
  
  "context_memory": {{
    "key_points": ["punto1", "punto2"],
    "next_expected_input": "descripción",
    "conversation_phase": "fase_actual"
  }}
}}

REGLAS CRÍTICAS:
1. SIEMPRE incluye reasoning en customer_analysis
2. messages puede tener 1-3 mensajes (no más)
3. Si ui_action.action_type != "none", SIEMPRE incluye fallback_text
4. Mantén mensajes concisos (máximo 40 palabras cada uno)
5. Solo menciona información REAL del contexto (no inventes)
6. Si cliente menciona servicio específico → action_type = "show_employee_selection"
7. Si cliente es genérico "quiero una cita" → action_type = "show_service_selection"
8. NO menciones horarios específicos que no estén en DISPONIBILIDAD
"""
    
    def _parse_unified_response(self, data: Dict) -> UnifiedResponse:
        """Parsea JSON del LLM a UnifiedResponse"""
        _logger.info("Parseando UnifiedResponse desde JSON: " + str(data))
        customer_analysis = data.get("customer_analysis", {})
        response_strategy = data.get("response_strategy", {})
        conversation = data.get("conversation", {})
        ui_action = data.get("ui_action", {})
        context_memory = data.get("context_memory", {})
        
        return UnifiedResponse(
            # Análisis
            stage=customer_analysis.get("stage", "discovery"),
            intention=customer_analysis.get("intention", "consultar_servicios"),
            sentiment_score=customer_analysis.get("sentiment_score", 0.5),
            emotional_intensity=customer_analysis.get("emotional_intensity", "moderate"),
            urgency_level=customer_analysis.get("urgency_level", "relaxed"),
            service_mentioned=customer_analysis.get("service_mentioned"),
            employee_preference=customer_analysis.get("employee_preference"),
            temporal_preference=customer_analysis.get("temporal_preference"),
            time_preference=customer_analysis.get("time_preference"),
            flexibility=customer_analysis.get("flexibility", "flexible"),
            confidence=customer_analysis.get("confidence", 0.7),
            analysis_reasoning=customer_analysis.get("reasoning", ""),
            
            # Estrategia
            persona=response_strategy.get("persona", "exploradora"),
            tone=response_strategy.get("tone", "amigable y profesional"),
            communication_style=response_strategy.get("communication_style", "conversacional"),
            risk_factors=response_strategy.get("risk_factors", []),
            
            # Conversación
            messages=conversation.get("messages", []),
            
            # UI
            ui_action_type=ui_action.get("action_type", "none"),
            ui_trigger_timing=ui_action.get("trigger_timing", "with_last_message"),
            ui_service_id=ui_action.get("service_id"),
            ui_service_name=ui_action.get("service_name"),
            ui_reasoning=ui_action.get("reasoning", ""),
            ui_fallback_text=ui_action.get("fallback_text"),
            
            # Memoria
            context_key_points=context_memory.get("key_points", []),
            next_expected_input=context_memory.get("next_expected_input", ""),
            conversation_phase=context_memory.get("conversation_phase", "")
        )
    
    async def _get_business_context(self, business_id: int) -> str:
        """Obtiene contexto del negocio"""
        try:
            db = next(get_database())
            business = db.query(Business).filter(Business.id == business_id).first()
            db.close()
            
            if business:
                return f"""Negocio: {business.name}
Descripción: {business.description or 'Servicios profesionales de calidad'}
Enfoque: Servicios de belleza y bienestar con agendamiento"""
            
            return ""
        except Exception as e:
            _logger.error(f"Error obteniendo business context: {e}")
            return ""
    
    def _format_services_context(self, documents: List) -> str:
        """Formatea documentos de servicios para el prompt"""
        if not documents:
            return "No hay información de servicios disponible"
        
        service_docs = [doc for doc in documents if doc.metadata.get("type") == "service"]
        
        if not service_docs:
            return "No hay servicios específicos cargados"
        
        context = ""
        for doc in service_docs[:5]:  # Máximo 5 servicios
            context += f"{doc.page_content}\n\n"
        
        return context.strip()
    
    def _format_employees_context(self, documents: List) -> str:
        """Formatea documentos de empleados para el prompt"""
        if not documents:
            return "Información de profesionales no disponible"
        
        employee_docs = [doc for doc in documents if doc.metadata.get("type") == "employee"]
        
        if not employee_docs:
            return "No hay información de profesionales"
        
        context = ""
        for doc in employee_docs[:5]:
            context += f"{doc.page_content}\n\n"
        
        return context.strip()
    
    def _format_availability_context(self, documents: List) -> str:
        """Formatea información de disponibilidad"""
        if not documents:
            return "Disponibilidad no configurada"
        
        availability_docs = [doc for doc in documents if doc.metadata.get("type") == "availability"]
        
        if availability_docs:
            return availability_docs[0].page_content
        
        return "Consultar disponibilidad específica con el equipo"
    
    def _get_fallback_response(self, user_message: str) -> UnifiedResponse:
        """Respuesta por defecto cuando falla el LLM"""
        return UnifiedResponse(
            stage="discovery",
            intention="consultar_servicios",
            sentiment_score=0.5,
            emotional_intensity="moderate",
            urgency_level="relaxed",
            service_mentioned=None,
            employee_preference=None,
            temporal_preference=None,
            time_preference=None,
            flexibility="flexible",
            confidence=0.3,
            analysis_reasoning="Fallback - LLM no disponible",
            
            persona="exploradora",
            tone="amigable",
            communication_style="conversacional",
            risk_factors=[],
            
            messages=[{
                "content": "¡Hola! Soy Iris, tu asistente virtual. ¿En qué puedo ayudarte hoy?",
                "type": "acknowledgment",
                "delay_seconds": 0.5
            }],
            
            ui_action_type="none",
            ui_trigger_timing="with_last_message",
            ui_service_id=None,
            ui_service_name=None,
            ui_reasoning="Fallback mode",
            ui_fallback_text=None,
            
            context_key_points=[],
            next_expected_input="consulta del cliente",
            conversation_phase="initial"
        )


# Instancia global
unified_conversation_service = UnifiedConversationService()
