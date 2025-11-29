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
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from langchain_openai import ChatOpenAI
from langchain.schema import SystemMessage, HumanMessage

from app.config import settings
from app.database import get_database
from app.models import Business
from app.schemas.booking_details import BookingConfirmation, BookingDetails, BookingStatus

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
    
    # Memoria de contexto
    context_key_points: List[str]
    next_expected_input: str
    conversation_phase: str
    
    # 🆕 Confirmación de cita
    booking_confirmation: BookingConfirmation


class UnifiedConversationService:
    """Servicio unificado que combina análisis y generación en una llamada LLM"""
    
    def __init__(self):
        if settings.OPENAI_API_KEY:
            self.llm = ChatOpenAI(
                model="gpt-4o",
                temperature=0.3,  # Balance entre creatividad y consistencia
                max_tokens=2000,
                request_timeout=30,
                model_kwargs={"response_format": {"type": "json_object"}}
            )
        else:
            self.llm = None
            _logger.warning("OpenAI API key no configurada - UnifiedConversationService en modo fallback")
    
    def _get_spanish_day(self, weekday: int) -> str:
        """Convierte número de día (0=lunes) a nombre en español"""
        days = {
            0: "lunes",
            1: "martes",
            2: "miércoles",
            3: "jueves",
            4: "viernes",
            5: "sábado",
            6: "domingo"
        }
        return days.get(weekday, "desconocido")
    
    async def process_message(
        self,
        user_message: str,
        conversation_context: str,
        business_id: int,
        chat_id: int,
        retrieved_documents: List = None,
        intent_analysis = None  # 🆕 Opcional: reutilizar análisis del IntentAnalyzer
    ) -> UnifiedResponse:
        """
        Procesa mensaje del usuario con análisis + respuesta + UI decision en UNA llamada
        
        Args:
            user_message: Mensaje del cliente
            conversation_context: Historial formateado
            business_id: ID del negocio
            chat_id: ID del chat
            retrieved_documents: Documentos del RAG (servicios, empleados, etc.)
            intent_analysis: (NUEVO) Análisis previo del IntentAnalyzer (opcional)
        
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
            
            # 🆕 Si hay análisis previo, agregarlo como hint al prompt
            intent_hint = ""
            if intent_analysis:
                intent_hint = f"""
ANÁLISIS PRE-RETRIEVAL DETECTADO:
- Intención probable: {intent_analysis.intention}
- Entidades detectadas: {intent_analysis.entities}
- Confianza: {intent_analysis.confidence:.2f}
- Razonamiento: {intent_analysis.reasoning}

(Usa esto como referencia, pero puedes ajustar si el análisis profundo revela otra cosa)
"""
                _logger.info(f"[UnifiedService] Reutilizando intent_analysis: {intent_analysis.intention}")
            
            # Construir prompt unificado
            system_prompt = self._build_unified_prompt(
                business_context=business_context,
                services_context=services_context,
                employees_context=employees_context,
                availability_context=availability_context,
                intent_hint=intent_hint  # 🆕 Agregar hint de intención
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
        availability_context: str,
        intent_hint: str = ""  # 🆕 Hint opcional del análisis previo
    ) -> str:
        """Construye el prompt unificado maestro"""
        
        return f"""Eres Iris, asistente virtual experta en ventas conversacionales para servicios de belleza y bienestar.

Tu objetivo es guiar al cliente hacia una experiencia de agendamiento fluida y natural, combinando conversación empática con interfaces visuales inteligentes.

{intent_hint}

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
  Tono: "Excelente, ¿te parece bien?: [DÍA] [FECHA] a las [HORA] con [EMPLEADO]"
  
- asistente: (post_booking) Servicial, flexible, resuelve cambios
  Tono: "Claro, puedo mover tu cita. ¿Qué día prefieres?"

🎨 ADAPTACIÓN EMOCIONAL:
- Si sentiment < 0: Empática, valida preocupaciones, ofrece soluciones
- Si urgency = urgent: Respuestas cortas, muestra disponibilidad inmediata
- Si emotional_intensity = high: Más pausas entre mensajes, tono calmado

═══════════════════════════════════════════════════════════════
PARTE 3: CONTEXTO DEL NEGOCIO
═══════════════════════════════════════════════════════════════

{business_context}

SERVICIOS DISPONIBLES:
{services_context}

PROFESIONALES:
{employees_context}

DISPONIBILIDAD GENERAL:
{availability_context}

═══════════════════════════════════════════════════════════════
PARTE 4: DETECCIÓN DE CONFIRMACIÓN DE CITA (CRÍTICO)
═══════════════════════════════════════════════════════════════

**OBJETIVO**: Detectar cuando el usuario está CONFIRMANDO una cita para crearla en la base de datos.

**PROCESO DE ANÁLISIS**:

1. **VERIFICAR CONTEXTO PREVIO**:
   - ¿Se mencionó servicio específico en la conversación?
   - ¿Se mencionó fecha o día (lunes, martes, "mañana", etc.)?
   - ¿Se mencionó hora específica?

2. **ANALIZAR MENSAJE ACTUAL**:
   - ¿Es una AFIRMACIÓN sin condiciones?
   - ¿Responde a pregunta de CONFIRMACIÓN de cita?
   - ¿NO contiene negaciones ni condiciones ("pero", "aunque", "sin embargo")?
   - ¿NO es respuesta a otra pregunta diferente (email, recordatorios, etc.)?

3. **DECIDIR ESTADO DE booking_confirmation**:

**READY_TO_CREATE** (crear cita AHORA) - Usar SOLO cuando se cumplan TODOS estos criterios:
✓ Contexto previo menciona servicio + fecha + hora ESPECÍFICOS
✓ Mensaje actual es afirmación EXPLÍCITA: "sí", "confirmar", "ok", "dale", "perfecto", "adelante"
✓ NO hay condiciones: "pero", "solo si", "aunque", "sin embargo"
✓ Última pregunta del asistente era sobre CONFIRMAR LA CITA (no sobre otra cosa)
✓ Usuario NO está proponiendo cambios: "mejor...", "prefiero...", "cambiar..."

**PENDING_CONFIRMATION** (falta información o esperando confirmación):
✓ Usuario expresa intención de agendar
✓ Pero falta algún detalle: servicio, fecha u hora
✓ O usuario propone cambio: "mejor el viernes", "con otra persona"
✓ O hay condición sin validar: "solo si es con Wendy"

**CANCELLED**:
✓ Usuario rechaza explícitamente: "no", "cancelar", "mejor no", "no me interesa"

**NONE** (sin intención de agendar):
✓ Conversación no relacionada con citas
✓ Usuario cambió de tema

4. **SI ESTADO = READY_TO_CREATE**:
   
Extraer detalles completos y estructurados.

**CONTEXTO TEMPORAL ACTUAL** (Zona horaria: America/Havana - Cuba):
- Fecha de hoy: {datetime.now(ZoneInfo("America/Havana")).date()}
- Día de la semana actual: {datetime.now(ZoneInfo("America/Havana")).strftime("%A")} (en español: {self._get_spanish_day(datetime.now(ZoneInfo("America/Havana")).weekday())})
- Hora actual: {datetime.now(ZoneInfo("America/Havana")).strftime("%H:%M")}

**REGLAS DE EXTRACCIÓN**:

- **service_name**: Nombre EXACTO como aparece en contexto (no abrevies, no cambies)
- **employee_name**: Solo si se mencionó EXPLÍCITAMENTE, sino null
- **date**: Calcular fecha absoluta en YYYY-MM-DD (zona horaria: America/Havana)
  * Si menciona día de semana ("jueves", "viernes"):
    - Si es el MISMO día de hoy → usar fecha de hoy
    - Si es día FUTURO de esta semana → usar fecha de ese día
    - Si ya pasó en esta semana → usar PRÓXIMA semana
  * Ejemplos desde HOY ({datetime.now(ZoneInfo("America/Havana")).strftime("%A %d/%m/%Y")}):
    - "hoy" → {datetime.now(ZoneInfo("America/Havana")).date()}
    - "mañana" → {(datetime.now(ZoneInfo("America/Havana")) + timedelta(days=1)).date()}
    - "jueves" → calcular próximo jueves desde hoy
    - "15 de noviembre" → "2025-11-15"
- **time**: Formato HH:MM (24 horas)
  * "11" o "11am" → "11:00"
  * "3pm" → "15:00"
  * "11:30" → "11:30"
- **client_notes**: Preferencias/notas mencionadas (null si ninguna)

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
  
  "context_memory": {{
    "key_points": ["punto1", "punto2"],
    "next_expected_input": "descripción",
    "conversation_phase": "fase_actual"
  }},
  
  "booking_confirmation": {{
    "status": "none|pending|ready|cancelled",
    "confidence": 0.0 a 1.0,
    "reasoning": "por qué decidiste este estado",
    "details": {{
      "service_name": "nombre_exacto_servicio",
      "employee_name": "nombre_empleado o null",
      "date": "YYYY-MM-DD",
      "time": "HH:MM",
      "duration_minutes": número o null,
      "client_notes": "notas o null"
    }} o null si status != ready,
    "validation_errors": ["error1"] o []
  }}
}}

REGLAS CRÍTICAS:
1. SIEMPRE incluye reasoning en customer_analysis
2. messages puede tener 1-3 mensajes (no más)
3. Mantén mensajes concisos (máximo 40 palabras cada uno)
4. Solo menciona información REAL del contexto (no inventes)
5. NO menciones horarios específicos que no estén en DISPONIBILIDAD
6. 🆕 SÉ MUY CONSERVADOR con booking_confirmation.status = "ready" - solo úsalo cuando tengas 100% certeza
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
            
            # Memoria
            context_key_points=context_memory.get("key_points", []),
            next_expected_input=context_memory.get("next_expected_input", ""),
            conversation_phase=context_memory.get("conversation_phase", ""),
            
            # 🆕 Confirmación de cita
            booking_confirmation=self._parse_booking_confirmation(data.get("booking_confirmation", {}))
        )
    
    def _parse_booking_confirmation(self, booking_data: Dict) -> BookingConfirmation:
        """Parsea datos de confirmación de cita desde JSON del LLM"""
        
        booking_details = None
        if booking_data.get("details"):
            try:
                booking_details = BookingDetails(**booking_data["details"])
            except Exception as e:
                _logger.warning(f"Error parseando booking_details: {e}")
                booking_details = None
        
        try:
            status_value = booking_data.get("status", "none")
            # Asegurar que el valor sea válido
            if status_value not in [s.value for s in BookingStatus]:
                _logger.warning(f"Estado de booking inválido: {status_value}, usando 'none'")
                status_value = "none"
            
            return BookingConfirmation(
                status=BookingStatus(status_value),
                confidence=booking_data.get("confidence", 0.0),
                details=booking_details,
                validation_errors=booking_data.get("validation_errors", []),
                reasoning=booking_data.get("reasoning", "")
            )
        except Exception as e:
            _logger.error(f"Error parseando booking_confirmation: {e}")
            # Retornar BookingConfirmation por defecto
            return BookingConfirmation(
                status=BookingStatus.NONE,
                confidence=0.0,
                details=None,
                validation_errors=[],
                reasoning=""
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
