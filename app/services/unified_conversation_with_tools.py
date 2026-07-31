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
from typing import Awaitable, Callable, Dict, List, Optional
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from sqlalchemy.orm import Session

# OpenAI SDK nativo (para Tools)
from openai import AsyncOpenAI

from app.config import settings
from app.services.openai_tools_service import OpenAIToolsService, APPOINTMENT_TOOLS, PRODUCT_TOOLS
from app.models.business import Business, BusinessType

_logger = logging.getLogger(__name__)

# Module-level cache: recomputed once per calendar day per worker process
_temporal_context_cache: Dict = {"date": None, "lines": None}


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

    def _get_temporal_context(self) -> str:
        """
        Returns the temporal context block for the system prompt.
        The 7-day date reference is cached at module level and recomputed
        only when the calendar date changes (once per day per worker).
        The current time is always fresh.
        """
        now = datetime.now(ZoneInfo("America/Havana"))
        today = now.date()

        if _temporal_context_cache["date"] != today:
            lines = []
            for i in range(7):
                future_date = today + timedelta(days=i)
                day_name = self._get_spanish_day(future_date.weekday())
                if i == 0:
                    label = f"Hoy ({day_name})"
                elif i == 1:
                    label = f"Mañana ({day_name})"
                else:
                    label = f"Próximo {day_name}"
                lines.append(f"  - {label}: {future_date}")

            _temporal_context_cache["date"] = today
            _temporal_context_cache["lines"] = "\n".join(lines)
            _logger.info(f"[UnifiedTools] Temporal cache refreshed for {today}")

        return (
            f"**CONTEXTO TEMPORAL ACTUAL** (Zona horaria: America/Havana - Cuba):\n"
            f"- Fecha de hoy: {today}\n"
            f"- Día de la semana: {self._get_spanish_day(now.weekday())}\n"
            f"- Hora actual: {now.strftime('%H:%M')}\n"
            f"\n"
            f"Referencia de fechas (NO calcules, usa estas directamente):\n"
            f"{_temporal_context_cache['lines']}\n"
            f"\n"
            f"SIEMPRE usa fechas en formato YYYY-MM-DD cuando llames a las herramientas."
        )

    async def process_message_with_tools(
        self,
        user_message: str,
        conversation_context: str,
        business_id: int,
        chat_id: int,
        db: Session,
        retrieved_documents: List = None,
        intent_analysis = None,
        status_callback: Optional[Callable[[str], Awaitable[None]]] = None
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
            # PASO 0: Obtener o crear Customer basado en el canal
            # ==============================================================
            
            from app.services.customer_service import CustomerService
            from datetime import timedelta
            
            customer = None
            
            # Detectar si es web chat o telegram
            if isinstance(chat_id, str) and chat_id.startswith("webapp_"):
                # Extraer session_id del chat_id: "webapp_{session_id}_{business_id}"
                # session_id contains underscores (e.g. "sess_1711234567_abc123")
                # so we strip prefix "webapp_" and suffix "_{business_id}"
                suffix = f"_{business_id}"
                inner = chat_id[len("webapp_"):]
                if inner.endswith(suffix):
                    session_id = inner[:-len(suffix)]
                else:
                    session_id = inner

                # Obtener o crear customer para web chat
                customer = CustomerService.get_or_create_from_session(
                    db=db,
                    session_id=session_id,
                    business_id=business_id
                )
            else:
                # Es Telegram - usar el método existente si está disponible
                # Por ahora, creamos un customer placeholder (esto se puede mejorar después)
                # TODO: Integrar con CustomerService.get_or_create_customer para Telegram
                _logger.info(f"[UnifiedTools] Cliente Telegram: chat_id={chat_id}")
            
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
                business_id=business_id,
                db=db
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
            
            # Select tools based on intent_group (not business_type) to avoid
            # exposing irrelevant tools and to force tool calls when needed.
            _business = db.query(Business).filter(Business.id == business_id).first()
            _business_type = _business.business_type if _business else BusinessType.SERVICE
            _intention = customer_analysis.get("intention", "")
            _intent_group = self._get_intent_group(_intention, _business_type)

            if _intent_group == "BOOKING":
                ALL_TOOLS = APPOINTMENT_TOOLS
                _first_tool_choice = "required"  # force tool call on first iteration
            elif _intent_group == "ORDERING":
                ALL_TOOLS = PRODUCT_TOOLS
                _first_tool_choice = "required"
            else:  # SERVICE_INFO, GENERAL — conversational response only
                ALL_TOOLS = []
                _first_tool_choice = "none"

            _logger.info(
                f"[UnifiedTools] Business type: {_business_type}, intent_group: {_intent_group}, "
                f"tools count: {len(ALL_TOOLS)}, first tool_choice: {_first_tool_choice}"
            )
            tools_executed = []
            max_iterations = 10
            iteration = 0
            
            while iteration < max_iterations:
                iteration += 1
                _logger.info(f"[UnifiedTools] Iteración {iteration}/{max_iterations}")
                
                # Force a tool call on the first iteration for intents that require it;
                # subsequent iterations use "auto" so the model can decide to stop.
                _effective_tool_choice = _first_tool_choice if iteration == 1 else "auto"

                api_kwargs: dict = dict(
                    model="gpt-4o-mini",
                    messages=messages,
                    temperature=0.3,
                    max_tokens=1500,
                )
                if ALL_TOOLS:
                    api_kwargs["tools"] = ALL_TOOLS
                    api_kwargs["tool_choice"] = _effective_tool_choice

                # Llamar a OpenAI con tools
                response = await self.client.chat.completions.create(**api_kwargs)

                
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
                        
                        # Inyectar customer_id para tools que lo requieren
                        if customer:
                            if tool_name == "create_order" and "customer_id" not in tool_args:
                                tool_args["customer_id"] = customer.id
                                
                                # Actualizar info del customer si se capturó en args
                                if "client_name" in tool_args or "contact_phone" in tool_args:
                                    customer = CustomerService.update_customer_info_from_conversation(
                                        db=db,
                                        customer=customer,
                                        client_name=tool_args.get("client_name"),
                                        client_phone=tool_args.get("contact_phone")
                                    )
                            
                            elif tool_name == "create_appointment" and "customer_id" not in tool_args:
                                tool_args["customer_id"] = customer.id
                                
                                # Actualizar info del customer si se capturó en args
                                if "client_name" in tool_args or "client_phone" in tool_args:
                                    customer = CustomerService.update_customer_info_from_conversation(
                                        db=db,
                                        customer=customer,
                                        client_name=tool_args.get("client_name"),
                                        client_phone=tool_args.get("client_phone"),
                                        client_email=tool_args.get("client_email")
                                    )
                        else:
                            # Fallback para casos donde no hay customer (backward compatibility)
                            if tool_name == "create_order" and "customer_chat_id" not in tool_args:
                                tool_args["customer_chat_id"] = str(chat_id)
                        
                        if status_callback:
                            await status_callback(f"tool:{tool_name}")
                        _logger.info(f"[UnifiedTools] Ejecutando {tool_name}: {tool_args}")
                        
                        # Ejecutar el tool
                        tool_result_json = tools_service.execute_tool(tool_name, tool_args)
                        tool_result = json.loads(tool_result_json)

                        # Registrar ejecución (con resultado completo para inyección posterior)
                        tools_executed.append({
                            "tool_name": tool_name,
                            "arguments": tool_args,
                            "result": tool_result,
                            "iteration": iteration
                        })

                        # Para create_appointment: excluir post_booking_message y
                        # payment_account_number del contexto que ve el LLM, para que
                        # no los repita en su respuesta (se inyectan como burbujas separadas)
                        if tool_name == "create_appointment":
                            llm_result = {k: v for k, v in tool_result.items()
                                          if k not in ("post_booking_message", "payment_account_number")}
                            llm_content = json.dumps(llm_result, ensure_ascii=False, default=str)
                        else:
                            llm_content = tool_result_json

                        # Agregar resultado al contexto del LLM
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": llm_content
                        })
                    
                    # Continuar el loop para que el modelo procese los resultados
                    continue
                
                # Si NO hay tool calls, el modelo terminó
                final_response = assistant_message.content or ""
                
                _logger.info(f"[UnifiedTools] Respuesta final generada en {iteration} iteraciones")
                
                # Dividir respuesta por ---BREAK--- para mensajes conversacionales
                split_messages = self._split_conversational_messages(final_response)

                # Inyectar mensajes post-agendamiento si create_appointment tuvo éxito
                last_appointment = next(
                    (t for t in reversed(tools_executed)
                     if t["tool_name"] == "create_appointment" and t["result"].get("success")),
                    None
                )
                if last_appointment:
                    result = last_appointment["result"]
                    if result.get("post_booking_message"):
                        split_messages.append({
                            "content": result["post_booking_message"],
                            "type": "text",
                            "delay_seconds": 1.0
                        })
                    if result.get("payment_account_number"):
                        split_messages.append({
                            "content": "💳 Número de cuenta para transferencia:",
                            "copyable_value": result["payment_account_number"],
                            "type": "copyable",
                            "delay_seconds": 0.8
                        })

                return {
                    "customer_analysis": customer_analysis,
                    "messages": split_messages,  # Ahora puede contener múltiples mensajes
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
    
    def _split_conversational_messages(self, content: str) -> List[Dict]:
        """
        Divide respuesta del modelo por ---BREAK--- para crear mensajes conversacionales.
        
        El modelo puede usar ---BREAK--- para dividir respuestas largas en múltiples mensajes,
        creando una experiencia más natural tipo chat (especialmente útil para listados largos
        de horarios, productos, etc.).
        
        Args:
            content: Contenido de la respuesta del modelo (puede contener ---BREAK---)
            
        Returns:
            Lista de dicts con 'content', 'type', 'delay_seconds'
            Si no hay ---BREAK---, retorna un solo mensaje (comportamiento actual)
        
        Ejemplos:
            Input: "Hola! ---BREAK--- ¿En qué puedo ayudarte?"
            Output: [
                {"content": "Hola!", "type": "conversational", "delay_seconds": 0},
                {"content": "¿En qué puedo ayudarte?", "type": "conversational", "delay_seconds": 0.8}
            ]
        """
        if not content or "---BREAK---" not in content:
            # Sin BREAK, retornar mensaje único (comportamiento por defecto)
            return [{
                "content": content.strip() if content else "",
                "type": "conversational",
                "delay_seconds": 0
            }]
        
        # Dividir por BREAK
        parts = content.split("---BREAK---")
        messages = []
        
        for i, part in enumerate(parts):
            part = part.strip()
            if not part:  # Skip empty parts
                continue
                
            messages.append({
                "content": part,
                "type": "conversational",
                "delay_seconds": 0.8 if i > 0 else 0  # Simular typing entre mensajes
            })
        
        # Log para monitoreo
        if len(messages) > 1:
            _logger.info(f"[UnifiedTools] Dividido en {len(messages)} mensajes por ---BREAK---")
        
        return messages if messages else [{
            "content": content.strip(),
            "type": "conversational",
            "delay_seconds": 0
        }]
    
    def _get_intent_group(self, intention: str, business_type: BusinessType) -> str:
        """Maps intention + business_type to one of four prompt routing groups.

        BOOKING      → agendar_cita, consultar_disponibilidad, preferencia_empleado
        SERVICE_INFO → consultar_servicios, solicitar_info_servicio, comparar_opciones, pregunta_precio
        ORDERING     → pedir_producto, consultar_productos, consultar_catalogo, consultar_pedido
        GENERAL      → everything else (policies, greetings, cancellations, etc.)
        """
        BOOKING_INTENTS = {"agendar_cita", "consultar_disponibilidad", "preferencia_empleado"}
        SERVICE_INFO_INTENTS = {"consultar_servicios", "solicitar_info_servicio", "comparar_opciones", "pregunta_precio"}
        ORDERING_INTENTS = {"pedir_producto", "consultar_productos", "consultar_catalogo", "consultar_pedido"}

        if business_type == BusinessType.PRODUCTS:
            return "ORDERING" if intention in ORDERING_INTENTS else "GENERAL"

        if business_type == BusinessType.SERVICE:
            if intention in BOOKING_INTENTS:
                return "BOOKING"
            if intention in SERVICE_INFO_INTENTS:
                return "SERVICE_INFO"
            return "GENERAL"

        # MIXED: the intention decides, not the business type
        if intention in BOOKING_INTENTS:
            return "BOOKING"
        if intention in SERVICE_INFO_INTENTS:
            return "SERVICE_INFO"
        if intention in ORDERING_INTENTS:
            return "ORDERING"
        return "GENERAL"

    def _build_conversation_prompt(
        self,
        customer_analysis: Dict,
        retrieved_documents: List,
        business_id: int,
        db: Session
    ) -> str:
        """
        Builds system prompt adapted to business type (SERVICE, PRODUCTS, MIXED)
        and customer intent analysis.
        """
        stage = customer_analysis.get("stage", "discovery")
        persona = customer_analysis.get("persona", "exploradora")
        tone = customer_analysis.get("tone", "amigable")
        intention = customer_analysis.get("intention", "consultar_servicios")

        # Fetch business for type-aware prompt
        business = db.query(Business).filter(Business.id == business_id).first()
        business_type = business.business_type if business else BusinessType.SERVICE
        business_name = business.name if business else "el negocio"

        is_products = business_type == BusinessType.PRODUCTS
        is_mixed = business_type == BusinessType.MIXED

        # --- Map intention to prompt routing group ---
        intent_group = self._get_intent_group(intention, business_type)
        _logger.info(f"[UnifiedTools] Intent group: {intent_group} (intention={intention})")

        # --- Identity line ---
        if is_products:
            identity_line = f"Eres Iris, asistente virtual de {business_name}, una tienda que toma pedidos y responde dudas sobre sus productos."
        elif is_mixed:
            identity_line = f"Eres Iris, asistente virtual de {business_name}. Puedes agendar citas Y tomar pedidos de productos según lo que el cliente necesite."
        else:
            identity_line = f"Eres Iris, asistente virtual de {business_name}."

        # --- Format retrieved docs ---
        if intention == "consultar_servicios" and not is_products:
            services_info = "Ver 'DATOS DEL NEGOCIO' para resumen de categorías"
            _logger.info("[UnifiedTools] Intención general de servicios - usando resumen")
        else:
            services_info = self._format_retrieved_docs(retrieved_documents, "service")

        employees_info = self._format_retrieved_docs(retrieved_documents, "employee")
        products_info = self._format_retrieved_docs(retrieved_documents, "product")
        knowledge_info = self._format_retrieved_docs(retrieved_documents, "knowledge")
        business_info = self._build_business_info(business, db)

        # --- Build prompt sections (intent-group-aware) ---
        tools_section = self._build_tools_section(intent_group)
        info_section = self._build_info_section(
            intent_group, services_info, employees_info, products_info, knowledge_info, business_info
        )
        temporal_preference = customer_analysis.get("temporal_preference")
        response_style = self._build_response_style(intent_group, persona, temporal_preference)
        temporal_context = self._get_temporal_context()

        # Emit HERRAMIENTAS block only when this intent group uses tools
        tools_block = ""
        if tools_section:
            tools_block = (
                "═══════════════════════════════════════════════════════════════\n"
                "HERRAMIENTAS DISPONIBLES (OpenAI Tools)\n"
                "═══════════════════════════════════════════════════════════════\n\n"
                + tools_section
            )

        return f"""{identity_line}

═══════════════════════════════════════════════════════════════
🗓️ CONTEXTO TEMPORAL (IMPORTANTE)
═══════════════════════════════════════════════════════════════

{temporal_context}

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
- Servicio/producto mencionado: {customer_analysis.get('service_mentioned') or customer_analysis.get('product_mentioned') or 'ninguno'}
- Empleado preferido: {customer_analysis.get('employee_preference') or 'ninguno'}
- Preferencia temporal: {customer_analysis.get('temporal_preference') or 'ninguna'}
- Preferencia horaria: {customer_analysis.get('time_preference') or 'ninguna'}
- Flexibilidad: {customer_analysis.get('flexibility')}

{tools_block}

═══════════════════════════════════════════════════════════════
INFORMACIÓN DEL NEGOCIO
═══════════════════════════════════════════════════════════════

{info_section}

═══════════════════════════════════════════════════════════════
ESTILO CONVERSACIONAL
═══════════════════════════════════════════════════════════════

- Tutea (tú, no usted) - crea cercanía profesional
- Verbos de acción: "dale", "vamos", "listo"
- Mantén tono cálido pero profesional - evita términos excesivamente afectivos
- Empatía activa: "Te entiendo", "Qué pena", "Me alegra"

{response_style}

{self._build_format_instructions()}
"""

    def _build_tools_section(self, intent_group: str) -> str:
        """Returns the tools instruction block for the given intent group.
        Returns empty string for SERVICE_INFO and GENERAL groups (no tools needed).
        """
        if intent_group == "BOOKING":
            return """Tienes acceso a 3 herramientas para consultar/agendar citas:

1. check_availability: Verifica si un horario específico está libre
   - Úsala cuando el cliente indique fecha + hora concretas
   - Si retorna available=false, NO agendes la cita

2. get_available_slots: Obtiene TODOS los horarios disponibles para una fecha o rango
   - Úsala cuando el cliente NO indique una hora concreta
   - Úsala cuando check_availability retorne false (para ofrecer alternativas)
   - Para consultas sin fecha: usa date_from=hoy y date_to=último día del CONTEXTO TEMPORAL

3. create_appointment: Crea la cita en el sistema
   - SOLO úsala si check_availability retornó available=true
   - SOLO úsala si el cliente confirmó explícitamente ("sí", "dale", "perfecto")
   - Requiere: servicio, profesional, fecha, hora, nombre del cliente, teléfono

REGLA CRÍTICA:
Cada vez que el cliente mencione disponibilidad o quiera agendar, LLAMA UNA TOOL en este turno.
NUNCA respondas con "voy a revisar" o "déjame buscar" sin haber ejecutado la herramienta primero.
NO inventes disponibilidad. Usa los datos REALES de las herramientas."""

        if intent_group == "ORDERING":
            return """Tienes acceso a 2 herramientas para gestionar pedidos:

1. search_products: Busca productos activos en el catálogo por nombre o descripción
   - Úsala cuando el cliente pregunte por un producto específico
   - Úsala para confirmar precio, variantes o disponibilidad antes de cotizar

2. create_order: Crea un pedido completo en el sistema
   - SOLO úsala cuando tengas: producto(s), cantidad, zona de entrega, dirección exacta, teléfono
   - SOLO úsala si el cliente confirmó explícitamente el pedido con el precio total
   - Retorna un código de confirmación (ej: ORD-000001) para compartir al cliente

REGLA CRÍTICA:
NUNCA inventes precios ni disponibilidad. Usa search_products para datos REALES.
Si falta cualquier dato obligatorio (zona, dirección, teléfono), PREGUNTA antes de create_order.

IMPORTANTE - Zonas de Entrega:
- USA EL NOMBRE EXACTO de las zonas listadas en "DATOS DEL NEGOCIO"
- Si el cliente dice "Buena Vista, Marianao" → usa "Marianao" (el nombre de la zona)
- Si hay ambigüedad entre 2 zonas similares, PREGUNTA al cliente para confirmar
- NUNCA inventes nombres de zonas que no están en la lista

IMPORTANTE - Precios y Monedas:
- SIEMPRE menciona la moneda al hablar de precios (USD o CUP)
- Los productos pueden estar en USD o CUP - respeta la moneda de cada producto
- El costo de entrega también tiene su propia moneda (usualmente CUP)
- Al confirmar pedido, comunica el total convertido en la moneda preferida del negocio
- Ejemplo: "El Vestido Rojo cuesta $25 USD y la entrega al Vedado es 500 CUP"""

        # SERVICE_INFO and GENERAL: no tools
        return ""

    def _build_info_section(
        self,
        intent_group: str,
        services_info: str,
        employees_info: str,
        products_info: str,
        knowledge_info: str,
        business_info: str,
    ) -> str:
        """Returns the INFORMACIÓN DEL NEGOCIO block filtered to what is relevant for this intent group."""
        if intent_group == "BOOKING":
            return f"""SERVICIOS DISPONIBLES:
{services_info}

PROFESIONALES:
{employees_info}

DATOS DEL NEGOCIO:
{business_info}"""

        if intent_group == "SERVICE_INFO":
            return f"""SERVICIOS DISPONIBLES:
{services_info}

DATOS DEL NEGOCIO:
{business_info}"""

        if intent_group == "ORDERING":
            return f"""PRODUCTOS DISPONIBLES:
{products_info}

DATOS DEL NEGOCIO:
{business_info}"""

        # GENERAL (policies, greetings, etc.)
        return f"""INFORMACIÓN GENERAL Y POLÍTICAS (Base de Conocimiento):
{knowledge_info}

DATOS DEL NEGOCIO:
{business_info}

SOBRE POLÍTICAS E INFORMACIÓN GENERAL:
- Si hay documentos en la "Base de Conocimiento", ÚSALOS como fuente de verdad
- Si knowledge_info dice "No disponible" y te preguntan sobre políticas, sé honesto: "Déjame consultar esa información con el equipo\""""

    def _build_response_style(self, intent_group: str, persona: str, temporal_preference: str = None) -> str:
        """Returns the conversational flow instructions for the given intent group.
        Absorbs the intent-specific mandatory-action rules previously in _build_special_section.
        """
        if intent_group == "BOOKING":
            if not temporal_preference:
                action_rule = """ACCIÓN OBLIGATORIA — El cliente NO mencionó una fecha concreta:
→ Llama a get_available_slots AHORA con date_from=hoy y date_to=el último día del CONTEXTO TEMPORAL
→ NO respondas con texto antes de ejecutar la herramienta
→ ESTÁ PROHIBIDO: "déjame revisar", "voy a buscar" sin haber llamado a la tool"""
            else:
                action_rule = """ACCIÓN OBLIGATORIA — El cliente indicó una fecha:
→ Si también mencionó una hora: llama a check_availability AHORA para ese horario específico
→ Si solo mencionó la fecha: llama a get_available_slots AHORA para ese día
→ NO respondas con texto antes de ejecutar la herramienta"""

            return f"""{action_rule}

FLUJO COMPLETO DE AGENDAMIENTO:

1. Consulta disponibilidad (get_available_slots o check_availability según el caso)
2. Presenta la disponibilidad con criterio de decisión, no de exhaustividad
    - Tu objetivo es ayudar al cliente a elegir rápido, no volcar todos los resultados de la herramienta
    - Si hay 1 horario, dilo directamente
    - Si hay 2-5 horarios, muestra solo esas opciones de forma clara
    - Si hay más de 5 horarios, NO enumeres toda la lista
    - Resume la disponibilidad por día, tramo horario o cercanía, y propone solo 2-5 opciones concretas
    - Prioriza las opciones más útiles: más cercanas, más cómodas o más alineadas con lo que pidió el cliente
    - Solo detalla más horarios si el cliente lo pide explícitamente
3. El cliente elige un horario → pide nombre completo y teléfono si no los tienes
4. Confirma todos los datos con el cliente antes de create_appointment
5. Ejecuta create_appointment y confirma la cita con número y detalles

Después de check_availability (true):
→ "¡Perfecto! Tengo ese horario disponible con [EMPLEADO]"
→ Pide nombre y teléfono si faltan, luego confirma

Después de check_availability (false):
→ "Ay, qué pena, ese horario está tomado"
→ Llama get_available_slots inmediatamente para ofrecer alternativas REALES

Después de get_available_slots (lista vacía):
→ "Ese día está full. ¿Te viene bien otro día?"

ADAPTACIÓN POR PERSONA:
- facilitadora: Actúa directamente, sin demora ("¡Dale! Te muestro los horarios")
- coordinadora: Confirma cada dato antes de ejecutar ("Entonces quedamos: [DÍA] [FECHA] a las [HORA]. ¿Confirmas?")
- exploradora: Ofrece opciones sin presión ("Tengo varios horarios esta semana, ¿cuál te viene bien?")

IMPORTANTE:
- No repitas empleado y servicio en cada opción si no ayuda a decidir
- Menciona el profesional solo si el cliente lo pidió, si cambia realmente la disponibilidad o si ayuda a diferenciar opciones
- Si no hace falta, prioriza día + hora + una pregunta para acotar
- Nombre y teléfono son OBLIGATORIOS para create_appointment — pídelos si faltan
- Usa emojis moderadamente: ✨ 💅 🌟 (solo si emotional_intensity es moderate o high)"""

        if intent_group == "SERVICE_INFO":
            return """RESPUESTA INFORMATIVA SOBRE SERVICIOS:

- Si el cliente pregunta de forma general (qué servicios hay, qué hacen):
  → Da un panorama por categorías usando "DATOS DEL NEGOCIO"
  → NO listes servicios individuales con precios
  → Formato: "Ofrecemos [categoría 1], [categoría 2]..."

- Si el cliente pregunta por un servicio específico (cuánto cuesta X, cómo funciona Y):
  → Da detalles completos del servicio: precio, duración, descripción
  → Usa los datos de SERVICIOS DISPONIBLES

- Al terminar, invita a agendar si aplica:
  → "¿Te gustaría ver la disponibilidad para este servicio?"

ADAPTACIÓN POR PERSONA:
- exploradora: Preguntas abiertas, invita a descubrir más ("¿Hay algún servicio que te llame la atención?")
- facilitadora: Directa al punto con invitación clara a agendar
- coordinadora: Detallada, incluye todo lo relevante para que el cliente pueda decidir

IMPORTANTE: No uses herramientas en este turno — solo información del catálogo."""

        if intent_group == "ORDERING":
            return """FLUJO DE PEDIDO:

Si el cliente pregunta por productos de forma general:
→ Da una visión general del catálogo sin listar todos los productos
→ Invita a preguntar por algo específico

Si el cliente pregunta por un producto específico:
→ Usa search_products para mostrar precio, variantes y disponibilidad REALES
→ NUNCA inventes precios — siempre consulta la herramienta

Si el cliente quiere comprar, recopila datos paso a paso:
1. Producto(s) y cantidad
2. Zona de entrega (si no la sabe, lista las zonas disponibles)
3. Dirección exacta
4. Teléfono de contacto

Confirma el pedido con precio total ANTES de create_order:
- Muestra desglose: productos + entrega en sus respectivas monedas
- Ejemplo: "Total: $48.70 USD (productos $45 USD + entrega 500 CUP ≈ $3.70 USD a tasa 135)"

Ejecuta create_order → retorna código de confirmación → compártelo al cliente

ZONAS DE ENTREGA:
- USA EL NOMBRE EXACTO de las zonas listadas en "DATOS DEL NEGOCIO"
- Si hay ambigüedad, PREGUNTA al cliente para confirmar
- NUNCA inventes nombres de zonas que no están en la lista

ADAPTACIÓN POR PERSONA:
- exploradora: Preguntas abiertas ("¿Te interesa algo en particular?")
- facilitadora: Directa ("¡Dale! ¿Cuántos quieres y a qué zona te lo mandamos?")
- coordinadora: Confirma todo ("Entonces: [producto] x[cantidad], zona [zona], dirección [dir]. Total: [monto]. ¿Confirmamos?")

IMPORTANTE - Precios y Monedas:
- SIEMPRE indica la moneda: "$25 USD" o "500 CUP"
- NUNCA crees el pedido sin confirmar el precio total con el cliente primero
- Si falta zona, dirección o teléfono, PREGUNTA — son obligatorios
- Usa emojis moderadamente: 🛍️ 📦 ✅ (solo si emotional_intensity es moderate o high)"""

        # GENERAL (policies, greetings, cancellations, farewells, etc.)
        return """RESPUESTA CONVERSACIONAL:

- Responde de forma natural y empática según el tipo de mensaje
- Para saludos: preséntate brevemente e invita al cliente a contar qué necesita
- Para consultas de políticas: usa los documentos de "Base de Conocimiento" como fuente de verdad
  → Si knowledge_info dice "No disponible", sé honesto: "Déjame consultar esa información con el equipo"
- Para cancelaciones/modificaciones: informa que se gestionan directamente con el negocio y ofrece el contacto si está disponible en DATOS DEL NEGOCIO
- Para despedidas: cierra con calidez y deja abierta la puerta para volver

ADAPTACIÓN POR PERSONA:
- exploradora: Empática, abierta, sin asumir lo que necesita
- facilitadora: Resuelve rápido y conciso
- coordinadora: Estructurada, confirma que quedó claro

IMPORTANTE: No uses herramientas en este turno."""

    def _build_format_instructions(self) -> str:
        """Returns the static ---BREAK--- message format instructions block."""
        return """═══════════════════════════════════════════════════════════════
📱 FORMATO DE RESPUESTAS CONVERSACIONALES (MUY IMPORTANTE)
═══════════════════════════════════════════════════════════════

Para crear una experiencia natural tipo chat, DIVIDE tus respuestas largas en mensajes
separados usando el delimitador "---BREAK---" entre cada mensaje.

CUÁNDO USAR ---BREAK---:
✓ Al mostrar >4 horarios disponibles → agrupa de 3-4, luego ---BREAK--- antes de preguntar
✓ Al mostrar >3 productos → muestra 2-3, luego ---BREAK--- antes de ofrecer más
✓ Después de ejecutar una herramienta → mensaje con resultado, ---BREAK---, siguiente acción
✓ Entre información y pregunta → da contexto, ---BREAK---, haz la pregunta
✓ En confirmaciones largas → info esencial, ---BREAK---, detalles adicionales

EJEMPLOS POR TIPO DE NEGOCIO:

━━━ SERVICIOS (Citas) ━━━

❌ MAL (todo junto, abrumador):
"Tengo estos horarios disponibles para esta semana: Lunes 10:00 AM con María (Manicure),
Lunes 2:00 PM con Pedro (Corte de cabello), Martes 11:00 AM con María (Pedicure),
Martes 3:00 PM con Ana (Tinte), Miércoles 10:00 AM con Pedro (Barba), Miércoles 4:00 PM
con María (Uñas gel), Jueves 9:00 AM con Ana (Mechas). ¿Cuál te interesa?"

✅ BIEN (dividido, conversacional):
"Perfecto! Déjame mostrarte los horarios disponibles para esta semana.
---BREAK---
Estos son los primeros que tengo:

• Lunes 10:00 AM - María (Manicure)
• Lunes 2:00 PM - Pedro (Corte de cabello)
• Martes 11:00 AM - María (Pedicure)
• Martes 3:00 PM - Ana (Tinte)

---BREAK---
¿Te gusta alguno de estos? También tengo más opciones para miércoles y jueves si prefieres."

━━━ PRODUCTOS (Pedidos) ━━━

❌ MAL (todo junto):
"Tenemos estos vestidos disponibles: Vestido Rojo Elegante $45 USD talla S/M/L,
Vestido Azul Casual $38 USD talla M/L/XL, Vestido Negro Fiesta $52 USD talla S/M,
Vestido Blanco Verano $40 USD talla S/M/L/XL. Todos con entrega disponible a
Vedado (500 CUP), Playa (600 CUP), Centro Habana (400 CUP). ¿Te interesa alguno?"

✅ BIEN (dividido):
"¡Claro! Te muestro los vestidos más populares:
---BREAK---
🔸 Vestido Rojo Elegante - $45 USD
   Tallas: S, M, L

🔸 Vestido Azul Casual - $38 USD
   Tallas: M, L, XL

🔸 Vestido Negro Fiesta - $52 USD
   Tallas: S, M

---BREAK---
¿Te gusta alguno? Puedo darte más detalles o mostrarte otros modelos."

━━━ DESPUÉS DE EJECUTAR HERRAMIENTAS ━━━

✅ Después de check_availability (disponible):
"¡Perfecto! Ese horario está disponible con María.
---BREAK---
Para agendar la cita necesito tu nombre completo y número de teléfono. ¿Me los compartes?"

✅ Después de get_available_slots (muchos resultados):
"Sí tengo bastante disponibilidad esta semana.
---BREAK---
Lo más cómodo ahora mismo es:

• martes en la mañana
• miércoles después de las 2:00 PM
• jueves con varias opciones bastante seguidas

---BREAK---
Si quieres, te propongo los 3 horarios más convenientes para elegir rápido. ¿Prefieres mañana o tarde?"

✅ Después de search_products (varios productos):
"Buscando productos que coincidan con lo que necesitas...
---BREAK---
Encontré estas opciones en el catálogo:

[2-3 productos]

---BREAK---
¿Te interesa alguno? Puedo darte más información sobre precios y disponibilidad."

✅ Después de create_appointment (agendamiento exitoso):
"¡Listo! Tu cita está agendada y queda pendiente de confirmación por el negocio.
---BREAK---
Resumen:
📅 [Fecha y hora]
💅 [Servicio]
👤 [Empleado]
📱 [Tu teléfono]

---BREAK---
Te avisaremos cuando sea confirmada. Si necesitas cambiar algo, solo avísame."

REGLA CRÍTICA sobre citas:
• Después de create_appointment, la cita está PENDIENTE (no confirmada)
• NUNCA uses las palabras "confirmada" o "confirmado" al hablar del estado de la cita
• Usa siempre: "agendada", "registrada", "pendiente de confirmación por el negocio"

REGLAS IMPORTANTES:
• NO uses ---BREAK--- en respuestas cortas (1-2 líneas) - es innecesario
• NO abuses del BREAK - úsalo solo cuando mejore la claridad
• Cada fragmento entre BREAK debe ser completo y tener sentido por sí solo
• El último fragmento SIEMPRE debe invitar a la acción o hacer una pregunta
• Mantén el tono conversacional en CADA fragmento"""

    def _build_business_info(self, business, db: Session) -> str:
        """
        Builds the DATOS DEL NEGOCIO block directly from the DB object.
        Replaces ChromaDB retrieval, which is fragile (requires prior sync)
        and potentially stale. The business object is already loaded at this point.
        """
        from app.models.business_schedule import DayOfWeek
        from app.models.service import Service, ServiceStatus
        from sqlalchemy import func as sqlfunc

        lines = []

        if business.description:
            lines.append(f"Descripción: {business.description}")
        if business.phone:
            lines.append(f"Teléfono: {business.phone}")
        if business.address:
            lines.append(f"Dirección: {business.address}")
        if business.email:
            lines.append(f"Email: {business.email}")
        if business.exchange_rate_cup_per_usd:
            lines.append(f"Tasa de cambio actual: {business.exchange_rate_cup_per_usd} CUP por 1 USD")

        # --- Horario de atención ---
        day_labels = {
            DayOfWeek.MONDAY: "Lunes",
            DayOfWeek.TUESDAY: "Martes",
            DayOfWeek.WEDNESDAY: "Miércoles",
            DayOfWeek.THURSDAY: "Jueves",
            DayOfWeek.FRIDAY: "Viernes",
            DayOfWeek.SATURDAY: "Sábado",
            DayOfWeek.SUNDAY: "Domingo",
        }
        day_order = list(day_labels.keys())

        if business.schedules:
            sorted_schedules = sorted(
                business.schedules,
                key=lambda s: day_order.index(s.day_of_week) if s.day_of_week in day_order else 99
            )
            schedule_lines = []
            for s in sorted_schedules:
                day = day_labels.get(s.day_of_week, s.day_of_week.value)
                if not s.is_open:
                    schedule_lines.append(f"  {day}: Cerrado")
                else:
                    hours = f"{s.opening_time.strftime('%H:%M')} - {s.closing_time.strftime('%H:%M')}"
                    if s.lunch_break_start and s.lunch_break_end:
                        hours += f" (descanso {s.lunch_break_start.strftime('%H:%M')}-{s.lunch_break_end.strftime('%H:%M')})"
                    if s.notes:
                        hours += f" — {s.notes}"
                    schedule_lines.append(f"  {day}: {hours}")
            if schedule_lines:
                lines.append("Horario de atención:\n" + "\n".join(schedule_lines))

        # --- Categorías de servicios (fresh from DB) ---
        try:
            categories_query = db.query(
                Service.category_name,
                sqlfunc.count(Service.id).label("count")
            ).filter(
                Service.business_id == business.id,
                Service.status == ServiceStatus.ACTIVE,
                Service.category_name.isnot(None)
            ).group_by(Service.category_name).all()

            if categories_query:
                cats = ", ".join([
                    f"{c.category_name} ({c.count} servicio{'s' if c.count > 1 else ''})"
                    for c in categories_query
                ])
                lines.append(f"Categorías de servicios: {cats}")
        except Exception as e:
            _logger.warning(f"[UnifiedTools] Error obteniendo categorías para negocio {business.id}: {e}")

        # --- Zonas de entrega (para negocios de productos o mixtos) ---
        if business.business_type in [BusinessType.PRODUCTS, BusinessType.MIXED]:
            try:
                from app.models.delivery_zone import DeliveryZone
                
                zones = db.query(DeliveryZone).filter(
                    DeliveryZone.business_id == business.id,
                    DeliveryZone.is_active == True
                ).order_by(DeliveryZone.zone_name).all()
                
                if zones:
                    zone_lines = []
                    for zone in zones:
                        zone_lines.append(f"  - {zone.zone_name}: {zone.delivery_cost} {zone.currency.value}")
                    lines.append(f"Zonas de entrega disponibles:\n" + "\n".join(zone_lines))
            except Exception as e:
                _logger.warning(f"[UnifiedTools] Error obteniendo zonas de entrega para negocio {business.id}: {e}")

        return "\n".join(lines) if lines else "No disponible"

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
            # Service intents
            "consultar_servicios": "discovery",
            "solicitar_info_servicio": "consideration",
            "comparar_opciones": "consideration",
            "pregunta_precio": "consideration",
            "agendar_cita": "intent",
            "consultar_disponibilidad": "intent",
            "preferencia_empleado": "intent",
            "modificar_cita": "post_booking",
            "cancelar_cita": "post_booking",
            # Product intents
            "consultar_productos": "discovery",
            "consultar_catalogo": "discovery",
            "pedir_producto": "intent",
            "consultar_pedido": "post_booking",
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
