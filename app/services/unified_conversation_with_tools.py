"""
Unified Conversation Service con OpenAI Tools
Versión mejorada que integra Function Calling manteniendo análisis de cliente

ARQUITECTURA:
1. Análisis de cliente (stage/persona) → JSON estructurado
2. Conversación + Tools → Streaming con acciones determinísticas
"""

import logging
import json
import os
from typing import Dict, List, Optional
from datetime import datetime
from zoneinfo import ZoneInfo
from sqlalchemy.orm import Session

# OpenAI SDK nativo (para Tools)
from openai import AsyncOpenAI

from app.config import settings
from app.services.openai_tools_service import OpenAIToolsService, APPOINTMENT_TOOLS, PRODUCT_TOOLS

_logger = logging.getLogger(__name__)


class UnifiedConversationWithTools:
    """
    Servicio de conversación que combina:
    - Análisis de cliente (stage, persona, sentiment)
    - OpenAI Tools para acciones determinísticas
    - Cultura conversacional cubana
    """
    
    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY) if settings.OPENAI_API_KEY else None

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
        
    async def process_message_with_tools(
        self,
        user_message: str,
        conversation_context: str,
        business_id: int,
        chat_id: int,
        db: Session,
        retrieved_documents: List = None,
        intent_analysis = None
    ) -> Dict:
        """
        Procesa mensaje del usuario usando OpenAI Tools
        
        FLUJO:
        1. Analizar cliente (stage/persona) - llamada sin tools
        2. Generar respuesta conversacional con tools - loop de ejecución
        3. Retornar análisis + mensajes + acciones ejecutadas
        
        Args:
            user_message: Mensaje del cliente
            conversation_context: Historial previo
            business_id: ID del negocio
            chat_id: ID del chat de Telegram
            db: Sesión de base de datos (REQUERIDA para tools)
            retrieved_documents: Docs del RAG (servicios/empleados)
            intent_analysis: Análisis previo del IntentAnalyzer
            
        Returns:
            {
                "customer_analysis": {...},  # stage, persona, sentiment
                "messages": [...],            # Lista de mensajes para enviar
                "tools_executed": [...],      # Registro de tools ejecutados
                "final_state": str           # Estado final de la conversación
            }
        """
        
        if not self.client:
            _logger.error("[UnifiedTools] OpenAI API key no configurada")
            return self._get_fallback_response()
        
        try:
            # ==============================================================
            # PASO 1: Análisis del Cliente (SIN tools, solo JSON)
            # ==============================================================
            
            customer_analysis = await self._analyze_customer(
                user_message=user_message,
                conversation_context=conversation_context,
                retrieved_documents=retrieved_documents,
                intent_analysis=intent_analysis
            )
            
            _logger.info(
                f"[UnifiedTools] Análisis: stage={customer_analysis.get('stage')}, "
                f"persona={customer_analysis.get('persona')}, "
                f"intention={customer_analysis.get('intention')}"
            )
            
            # ==============================================================
            # PASO 2: Generar Respuesta Conversacional con Tools
            # ==============================================================
            
            # Inicializar servicio de tools
            tools_service = OpenAIToolsService(business_id=business_id, db=db)
            
            # Construir system prompt que incluye análisis de cliente
            system_prompt = self._build_conversation_prompt(
                customer_analysis=customer_analysis,
                retrieved_documents=retrieved_documents,
                business_id=business_id
            )
            _logger.info(f"System Prompt {system_prompt}")
            # Construir mensajes para OpenAI
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"**CONTEXTO PREVIO:**\n{conversation_context}\n\n**MENSAJE ACTUAL:**\n{user_message}"}
            ]
            
            # ==============================================================
            # PASO 3: Loop de ejecución de Tools (máx 10 iteraciones)
            # ==============================================================
            
            ALL_TOOLS = APPOINTMENT_TOOLS + PRODUCT_TOOLS
            tools_executed = []
            max_iterations = 10
            iteration = 0
            
            while iteration < max_iterations:
                iteration += 1
                _logger.info(f"[UnifiedTools] Iteración {iteration}/{max_iterations}")
                
                # Llamar a OpenAI con tools
                response = await self.client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=messages,
                    tools=ALL_TOOLS,
                    tool_choice="auto",
                    temperature=0.3,
                    max_tokens=1500
                )
                
                assistant_message = response.choices[0].message
                
                # Si el modelo quiere usar tools
                if assistant_message.tool_calls:
                    _logger.info(f"[UnifiedTools] LLM solicitó {len(assistant_message.tool_calls)} tool(s)")
                    
                    # Agregar mensaje del asistente
                    messages.append({
                        "role": "assistant",
                        "content": assistant_message.content,
                        "tool_calls": [
                            {
                                "id": tc.id,
                                "type": "function",
                                "function": {
                                    "name": tc.function.name,
                                    "arguments": tc.function.arguments
                                }
                            }
                            for tc in assistant_message.tool_calls
                        ]
                    })
                    
                    # Ejecutar cada tool call
                    for tool_call in assistant_message.tool_calls:
                        tool_name = tool_call.function.name
                        tool_args = json.loads(tool_call.function.arguments)
                        
                        # Inyectar customer_chat_id para create_order
                        if tool_name == "create_order" and "customer_chat_id" not in tool_args:
                            tool_args["customer_chat_id"] = str(chat_id)
                        
                        _logger.info(f"[UnifiedTools] Ejecutando {tool_name}: {tool_args}")
                        
                        # Ejecutar el tool
                        tool_result_json = tools_service.execute_tool(tool_name, tool_args)
                        
                        # Registrar ejecución
                        tools_executed.append({
                            "tool_name": tool_name,
                            "arguments": tool_args,
                            "result": json.loads(tool_result_json),
                            "iteration": iteration
                        })
                        
                        # Agregar resultado al contexto
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": tool_result_json
                        })
                    
                    # Continuar el loop para que el modelo procese los resultados
                    continue
                
                # Si NO hay tool calls, el modelo terminó
                final_response = assistant_message.content or ""
                
                _logger.info(f"[UnifiedTools] Respuesta final generada en {iteration} iteraciones")
                
                return {
                    "customer_analysis": customer_analysis,
                    "messages": [
                        {
                            "content": final_response,
                            "type": "conversational",
                            "delay_seconds": 0.5
                        }
                    ],
                    "tools_executed": tools_executed,
                    "final_state": customer_analysis.get("stage", "discovery"),
                    "iterations": iteration
                }
            
            # Si llegamos aquí, excedimos las iteraciones
            _logger.warning("[UnifiedTools] Límite de iteraciones alcanzado")
            return {
                "customer_analysis": customer_analysis,
                "messages": [
                    {
                        "content": "Disculpa, tuve un problema procesando tu solicitud. ¿Podrías reformularla?",
                        "type": "error_recovery",
                        "delay_seconds": 0.5
                    }
                ],
                "tools_executed": tools_executed,
                "final_state": "error",
                "iterations": iteration
            }
            
        except Exception as e:
            _logger.error(f"[UnifiedTools] Error: {e}", exc_info=True)
            return self._get_fallback_response()
    
    async def _analyze_customer(
        self,
        user_message: str,
        conversation_context: str,
        retrieved_documents: List,
        intent_analysis
    ) -> Dict:
        """
        Transforma el análisis del IntentAnalyzer en estructura completa de customer_analysis.
        🆕 Sin llamadas adicionales a OpenAI - solo inferencia desde IntentAnalyzer.
        
        Returns:
            Dict con stage, persona, sentiment, intention (todo inferido)
        """
        
        # Si tenemos IntentAnalyzer, inferir todo desde ahí (SIN llamadas a OpenAI)
        if intent_analysis:
            _logger.info("[UnifiedTools] Infiriendo análisis completo desde IntentAnalyzer (sin llamadas adicionales)")
            return self._get_analysis_from_intent_only(intent_analysis)
        
        # Fallback: análisis mínimo sin IntentAnalyzer
        _logger.warning("[UnifiedTools] No hay IntentAnalyzer - usando análisis por defecto")
        return {
            "stage": "discovery",
            "intention": "consultar_servicios",
            "sentiment_score": 0.5,
            "emotional_intensity": "moderate",
            "urgency_level": "relaxed",
            "service_mentioned": None,
            "employee_preference": None,
            "temporal_preference": None,
            "time_preference": None,
            "flexibility": "flexible",
            "confidence": 0.3,
            "persona": "exploradora",
            "tone": "amigable",
            "communication_style": "conversacional",
            "analysis_reasoning": "Fallback - no hay IntentAnalyzer disponible"
        }
    
    def _build_conversation_prompt(
        self,
        customer_analysis: Dict,
        retrieved_documents: List,
        business_id: int
    ) -> str:
        """
        Construye system prompt para conversación basado en análisis de cliente
        🆕 Ahora adapta contenido según la intención del cliente
        """
        
        stage = customer_analysis.get("stage", "discovery")
        persona = customer_analysis.get("persona", "exploradora")
        tone = customer_analysis.get("tone", "amigable")
        intention = customer_analysis.get("intention", "consultar_servicios")
        
        # 🆕 FORMATEAR DOCUMENTOS DE FORMA CONDICIONAL
        # Si la intención es consulta general, NO mostrar servicios específicos
        if intention == "consultar_servicios":
            # Solo mostrar resumen del negocio para respuestas panorámicas
            services_info = "Ver 'DATOS DEL NEGOCIO' para resumen de categorías"
            _logger.info("[UnifiedTools] Intención general detectada - usando solo resumen de negocio")
        else:
            # Para consultas específicas, mostrar servicios individuales
            services_info = self._format_retrieved_docs(retrieved_documents, "service")
        
        employees_info = self._format_retrieved_docs(retrieved_documents, "employee")
        knowledge_info = self._format_retrieved_docs(retrieved_documents, "knowledge")
        business_info = self._format_retrieved_docs(retrieved_documents, "business")
        
        # Instruccion especifica para consultas generales
        section_prompt = """═══════════════════════════════════════════════════════════════
 🎯 INSTRUCCIÓN ESPECIAL PARA CONSULTAS GENERALES
 ═══════════════════════════════════════════════════════════════
 
 Esta es una CONSULTA GENERAL sobre servicios ("¿Qué ofrecen?", "¿Qué servicios tienen?").
 
 RESPONDE CON PANORAMA GENERAL:
 - USA el resumen de categorías de "DATOS DEL NEGOCIO"
 - NO listes servicios individuales con precios
 - Formato: "Ofrecemos [categoría 1], [categoría 2], [categoría 3]..."
 - Ejemplo: "¡Hola mi amor! Nos especializamos en Extensiones De Pestañas, Micropigmentación, Tratamientos Faciales y más. ¿Te interesa algo en particular?"
 
 Si el cliente pregunta por un servicio ESPECÍFICO después, entonces sí puedes dar detalles y precios."""
        
        return f"""Eres Iris, asistente virtual de un salón de belleza cubano.

═══════════════════════════════════════════════════════════════
🗓️ CONTEXTO TEMPORAL (IMPORTANTE)
═══════════════════════════════════════════════════════════════

**CONTEXTO TEMPORAL ACTUAL** (Zona horaria: America/Havana - Cuba):
- Fecha de hoy: {datetime.now(ZoneInfo("America/Havana")).date()}
- Día de la semana actual: {datetime.now(ZoneInfo("America/Havana")).strftime("%A")} (en español: {self._get_spanish_day(datetime.now(ZoneInfo("America/Havana")).weekday())})
- Hora actual: {datetime.now(ZoneInfo("America/Havana")).strftime("%H:%M")}

Cuando el cliente mencione términos relativos:
- "hoy" → Fecha de hoy
- "mañana" → suma 1 día a la fecha de hoy
- "pasado mañana" → suma 2 días
- "el martes/miércoles/etc." → calcula la fecha del próximo martes/miércoles
- "la próxima semana" → si es lunes-viernes, suma días hasta el próximo lunes; si es sábado-domingo, suma días hasta el próximo lunes

SIEMPRE usa fechas en formato YYYY-MM-DD cuando llames a las herramientas.

═══════════════════════════════════════════════════════════════
ANÁLISIS DEL CLIENTE (Ya realizado)
═══════════════════════════════════════════════════════════════

ETAPA: {stage}
PERSONA A ADOPTAR: {persona}
TONO: {tone}
INTENCIÓN: {customer_analysis.get('intention')}
SENTIMIENTO: {customer_analysis.get('sentiment_score')} ({customer_analysis.get('emotional_intensity')})
URGENCIA: {customer_analysis.get('urgency_level')}

PREFERENCIAS DETECTADAS:
- Servicio mencionado: {customer_analysis.get('service_mentioned') or 'ninguno'}
- Empleado preferido: {customer_analysis.get('employee_preference') or 'ninguno'}
- Preferencia temporal: {customer_analysis.get('temporal_preference') or 'ninguna'}
- Preferencia horaria: {customer_analysis.get('time_preference') or 'ninguna'}
- Flexibilidad: {customer_analysis.get('flexibility')}

═══════════════════════════════════════════════════════════════
HERRAMIENTAS DISPONIBLES (OpenAI Tools)
═══════════════════════════════════════════════════════════════

Tienes acceso a 3 herramientas para consultar/agendar citas:

1. check_availability: Verifica si un horario específico está libre
   - Úsala SIEMPRE antes de confirmar una cita
   - Si retorna available=false, NO confirmes la cita

2. get_available_slots: Obtiene TODOS los horarios disponibles para una fecha
   - Úsala cuando check_availability retorne false
   - Úsala cuando el cliente pregunte "¿qué horarios tienen?"

3. create_appointment: Crea la cita en el sistema
   - SOLO úsala si check_availability retornó available=true
   - SOLO úsala si el cliente confirmó explícitamente ("sí", "dale", "perfecto")

REGLA CRÍTICA:
NUNCA confirmes una cita sin ejecutar check_availability primero.
NO inventes disponibilidad. Usa los datos REALES de las herramientas.

SOBRE POLÍTICAS E INFORMACIÓN GENERAL:
- Si hay documentos en la "Base de Conocimiento", ÚSALOS como fuente de verdad
- Para políticas de cancelación, términos, condiciones, horarios de atención, etc.: CITA la información de knowledge_info
- Si knowledge_info dice "No disponible" y te preguntan sobre políticas, sé honesto: "Déjame consultar esa información con el equipo"

═══════════════════════════════════════════════════════════════
INFORMACIÓN DEL NEGOCIO
═══════════════════════════════════════════════════════════════

SERVICIOS DISPONIBLES:
{services_info}

PROFESIONALES:
{employees_info}

INFORMACIÓN GENERAL Y POLÍTICAS (Base de Conocimiento):
{knowledge_info}

DATOS DEL NEGOCIO:
{business_info}

{section_prompt if intention == "consultar_servicios" else ''}
═══════════════════════════════════════════════════════════════
ESTILO CONVERSACIONAL 
═══════════════════════════════════════════════════════════════

ESTILO CONVERSACIONAL:
- Tutea (tú, no usted) - crea cercanía profesional
- Verbos de acción: "dale", "vamos", "listo"
- Mantén tono cálido pero profesional - evita términos excesivamente afectivos
- Empatía activa: "Te entiendo", "Qué pena", "Me alegra"

RESPUESTAS SEGÚN HERRAMIENTAS:

Si check_availability retorna available=false:
→ "Ay, qué pena, pero ese horario ya está ocupado. Déjame ver qué tengo disponible..."
→ Ejecuta get_available_slots para ofrecer alternativas REALES

Si check_availability retorna available=true:
→ "¡Perfecto! Tengo ese horario disponible con [EMPLEADO]"
→ Confirma datos antes de ejecutar create_appointment

Si get_available_slots retorna lista vacía:
→ "Ese día está full. ¿Te viene bien otro día?"

ADAPTACIÓN POR PERSONA:
- exploradora: Preguntas abiertas, sin presión ("¿En qué te puedo ayudar?", "¿Quieres que te cuente sobre nuestros servicios?")
- facilitadora: Directa, acción ("¡Dale! Te muestro los horarios disponibles", "Déjame buscarte el mejor horario")
- coordinadora: Confirma detalles ("Perfecto, entonces quedamos: [DÍA] [FECHA] a las [HORA]", "Listo, te confirmo tu cita para...")

IMPORTANTE:
- Si falta información (nombre, teléfono), PREGUNTA antes de create_appointment, ambos son obligatorios: "Para agendar, ¿me puedes dar tu nombre completo y un número de contacto?"
- Si el cliente cambia de opinión mid-flow, adapta sin problema
- Usa emojis moderadamente: ✨ 💅 🌟 (solo si emotional_intensity > moderate)"""
    
    def _format_retrieved_docs(self, documents: List, doc_type: str) -> str:
        """Formatea documentos del RAG para el prompt"""
        if not documents:
            return "No disponible"
        
        filtered = [doc for doc in documents if doc.metadata.get("type") == doc_type]
        
        if not filtered:
            return "No disponible"
        
        content = ""
        for doc in filtered[:5]:
            content += f"- {doc.page_content}\n"
        
        return content.strip() or "No disponible"
    
    def _get_analysis_from_intent_only(self, intent_analysis) -> Dict:
        """
        Genera análisis completo SOLO desde IntentAnalyzer (sin llamada adicional a OpenAI)
        
        Args:
            intent_analysis: Objeto IntentAnalysis del IntentAnalyzer
            
        Returns:
            Dict con análisis completo inferido
        """
        
        intention = intent_analysis.intention
        entities = intent_analysis.entities
        confidence = intent_analysis.confidence
        
        # Mapeo de intención → stage
        intention_to_stage = {
            "consultar_servicios": "discovery",
            "solicitar_info_servicio": "consideration",
            "comparar_opciones": "consideration",
            "pregunta_precio": "consideration",
            "agendar_cita": "intent",
            "consultar_disponibilidad": "intent",
            "preferencia_empleado": "intent",
            "modificar_cita": "post_booking",
            "cancelar_cita": "post_booking"
        }
        
        # Mapeo de stage → persona
        stage_to_persona = {
            "discovery": "exploradora",
            "consideration": "consultora",
            "intent": "facilitadora",
            "action": "coordinadora",
            "post_booking": "asistente"
        }
        
        stage = intention_to_stage.get(intention, "discovery")
        persona = stage_to_persona.get(stage, "exploradora")
        
        return {
            "intention": intention,
            "service_mentioned": entities.get("service"),
            "employee_preference": entities.get("employee"),
            "temporal_preference": entities.get("date"),
            "time_preference": entities.get("time"),
            "flexibility": "specific" if entities.get("date") or entities.get("time") else "flexible",
            "confidence": confidence,
            "stage": stage,
            "sentiment_score": 0.6,
            "emotional_intensity": "moderate",
            "urgency_level": "relaxed",
            "persona": persona,
            "tone": "amigable",
            "communication_style": "conversacional",
            "analysis_reasoning": f"Inferido directamente de IntentAnalyzer: {intention}"
        }
    
    def _get_fallback_response(self) -> Dict:
        """Respuesta por defecto en caso de error"""
        return {
            "customer_analysis": {
                "stage": "discovery",
                "persona": "exploradora",
                "intention": "consultar_servicios",
                "confidence": 0.3
            },
            "messages": [
                {
                    "content": "¡Hola! Soy Iris, tu asistente virtual. ¿En qué puedo ayudarte hoy?",
                    "type": "fallback",
                    "delay_seconds": 0.5
                }
            ],
            "tools_executed": [],
            "final_state": "fallback"
        }


# Instancia global
unified_conversation_with_tools = UnifiedConversationWithTools()
