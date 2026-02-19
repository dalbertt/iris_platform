"""
Intent Analyzer Service - Análisis Pre-Retrieval de Intención
Responsabilidades:
- Análisis ligero de intención del usuario ANTES de recuperar documentos
- Extracción de entidades clave (servicio, empleado, fecha, hora)
- Expansión de query con contexto conversacional
- Optimizado para velocidad (GPT-4o-mini, ~200-300ms)
"""

import logging
import json
from typing import List, Dict, Optional
from dataclasses import dataclass
from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage

from app.config import settings

_logger = logging.getLogger(__name__)


@dataclass
class IntentAnalysis:
    """Resultado del análisis de intención pre-retrieval"""
    
    # Intención detectada
    intention: str
    
    # Entidades extraídas del mensaje
    entities: Dict[str, Optional[str]]
    
    # Query expandida optimizada para búsqueda vectorial
    expanded_query: str
    
    # Confianza en el análisis (0.0 a 1.0)
    confidence: float
    
    # Información adicional para debugging
    reasoning: str


class IntentAnalyzer:
    """
    Servicio de análisis de intención PRE-retrieval
    
    Usa GPT-4o-mini para ser rápido (~200-300ms) sin sacrificar precisión
    El objetivo NO es generar respuesta, solo entender qué buscar
    """
    
    def __init__(self):
        if settings.OPENAI_API_KEY:
            self.llm = ChatOpenAI(
                model="gpt-4o-mini",
                temperature=0.0,  # Determinístico para análisis
                api_key=settings.OPENAI_API_KEY,
                response_format={"type": "json_object"},
                timeout=10.0,
                max_retries=2
            )
            _logger.info("IntentAnalyzer inicializado con GPT-4o-mini")
        else:
            self.llm = None
            _logger.warning("IntentAnalyzer: OPENAI_API_KEY no configurada")
    
    async def analyze_light(
        self,
        user_message: str,
        conversation_context: List[Dict] = None
    ) -> IntentAnalysis:
        """
        Análisis ligero de intención ANTES de recuperación de documentos
        
        Args:
            user_message: Mensaje actual del usuario
            conversation_context: Últimos 2-3 mensajes de la conversación
        
        Returns:
            IntentAnalysis con intención, entidades y query expandida
        """
        
        if not self.llm:
            return self._get_fallback_analysis(user_message)
        
        try:
            # Formatear contexto conversacional
            context_formatted = self._format_context(conversation_context)
            
            # Construir prompt de análisis
            prompt = self._build_analysis_prompt(user_message, context_formatted)
            
            _logger.info(f"[IntentAnalyzer] Analizando mensaje: '{user_message[:50]}...'")
            
            # Llamada al LLM
            response = await self.llm.ainvoke([HumanMessage(content=prompt)])
            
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
            
            # Parsear a IntentAnalysis
            intent_analysis = IntentAnalysis(
                intention=data.get("intention", "consultar_servicios"),
                entities=data.get("entities", {}),
                expanded_query=data.get("expanded_query", user_message),
                confidence=data.get("confidence", 0.7),
                reasoning=data.get("reasoning", "")
            )
            
            _logger.info(
                f"[IntentAnalyzer] Intención: {intent_analysis.intention}, "
                f"Confianza: {intent_analysis.confidence:.2f}, "
                f"Entidades: {intent_analysis.entities}"
            )
            
            return intent_analysis
            
        except json.JSONDecodeError as e:
            _logger.error(f"Error parseando JSON del IntentAnalyzer: {e}")
            _logger.error(f"Respuesta recibida: {response_text[:500]}")
            return self._get_fallback_analysis(user_message)
            
        except Exception as e:
            _logger.error(f"Error en IntentAnalyzer: {e}", exc_info=True)
            return self._get_fallback_analysis(user_message)
    
    def _build_analysis_prompt(self, user_message: str, context_formatted: str) -> str:
        """Construye el prompt de análisis de intención"""
        
        return f"""Eres un analizador de intenciones para un sistema de agendamiento de servicios de belleza y bienestar.

Tu trabajo es SOLO analizar la intención del usuario y extraer entidades clave. NO generes respuestas conversacionales.

═══════════════════════════════════════════════════════════════
CONTEXTO CONVERSACIONAL PREVIO:
═══════════════════════════════════════════════════════════════

{context_formatted if context_formatted else "Nueva conversación - primer mensaje del cliente"}

═══════════════════════════════════════════════════════════════
MENSAJE ACTUAL DEL USUARIO:
═══════════════════════════════════════════════════════════════

"{user_message}"

═══════════════════════════════════════════════════════════════
TAREA: ANÁLISIS DE INTENCIÓN + EXTRACCIÓN DE ENTIDADES
═══════════════════════════════════════════════════════════════

Analiza el mensaje considerando el contexto y determina:

1. **INTENCIÓN PRINCIPAL** (selecciona UNA):

   **INTENCIONES DE SERVICIOS:**
   - consultar_servicios: Pregunta qué servicios existen, catálogo general de servicios
   - comparar_opciones: Compara servicios, "¿cuál es mejor?", diferencias
   - solicitar_info_servicio: Detalles específicos de un servicio
   - agendar_cita: Quiere agendar, reservar, hacer cita
   - consultar_disponibilidad: Pregunta cuándo, horarios, días disponibles para agendar
   - preferencia_empleado: Pregunta por profesional específico o "¿quién?"
   - modificar_cita: Cambiar, mover, reprogramar cita existente
   - cancelar_cita: EJECUTAR cancelación de cita existente ("quiero cancelar MI cita")
   
   **INTENCIONES DE PRODUCTOS:**
   - consultar_productos: Pregunta sobre productos disponibles, catálogo de productos
   - pedir_producto: Quiere hacer un pedido, comprar productos
   - consultar_pedido: Pregunta sobre el estado de un pedido existente
   - consultar_catalogo: Quiere ver el catálogo completo (productos o servicios según contexto)
   
   **INTENCIONES GENERALES:**
   - consultar_politicas: Pregunta sobre políticas, términos, condiciones, reglas del negocio
   - pregunta_general: Información general del negocio, FAQs, cómo funciona algo
   - pregunta_precio: Pregunta específica sobre costos
   - objecion: Duda, preocupación, resistencia
   - saludo_inicial: Primer contacto, presentación, hola
   - despedida: Cierre, adiós, gracias final

2. **ENTIDADES CLAVE** (extraer si están presentes):

   **ENTIDADES DE SERVICIOS:**
   - service: Nombre del servicio mencionado (ej: "extensiones de pestañas", "limpieza facial")
   - employee: Nombre del profesional mencionado (ej: "Wendy", "Gretel")
   - date: Fecha mencionada (ej: "martes", "mañana", "próxima semana", "15 de noviembre")
   - time: Hora mencionada (ej: "9am", "por la mañana", "a las 3pm")
   
   **ENTIDADES DE PRODUCTOS:**
   - product: Nombre del producto mencionado (ej: "zapatillas", "crema hidratante")
   - quantity: Cantidad mencionada (ej: "2", "una docena")
   - delivery_zone: Zona de entrega mencionada (ej: "Vedado", "Centro Habana")
   
   **ENTIDADES GENERALES:**
   - price_range: Rango de precio si menciona (ej: "económico", "$10", "barato")

3. **QUERY EXPANDIDA** para búsqueda vectorial:

   - Combina el mensaje actual + entidades del contexto previo
   - Usa palabras clave relevantes para la búsqueda semántica
   - Evita pronombres ambiguos ("eso", "él", "ella")
   
   Ejemplos:
   - Mensaje: "¿y con quién?" + Contexto: "extensiones pestañas"
     → Query: "profesionales empleados extensiones pestañas disponibilidad"
   
   - Mensaje: "cuándo atiende Wendy" + Contexto: "extensiones"
     → Query: "disponibilidad horarios Wendy extensiones pestañas"
   
   - Mensaje: "cuánto cuesta" + Contexto: "limpieza facial"
     → Query: "precio costo limpieza facial"

4. **CONFIANZA** (0.0 a 1.0):

   - 0.9-1.0: Intención clara, entidades explícitas
   - 0.7-0.8: Intención probable, contexto ayuda
   - 0.5-0.6: Ambiguo, requiere más contexto
   - 0.0-0.4: Muy incierto

═══════════════════════════════════════════════════════════════
EJEMPLOS DE DIFERENCIACIÓN CRÍTICA
═══════════════════════════════════════════════════════════════

**Servicios vs Productos:**
- "¿Qué servicios ofrecen?" → consultar_servicios
- "¿Qué productos tienen?" → consultar_productos
- "Quiero agendar una cita" → agendar_cita
- "Quiero comprar" → pedir_producto
- "¿Hacen extensiones de pestañas?" → solicitar_info_servicio
- "¿Tienen cremas hidratantes?" → consultar_productos

**Políticas vs Cancelación:**
- "¿Cuáles son sus políticas de cancelación?" → consultar_politicas
- "¿Puedo cancelar mi cita?" → cancelar_cita
- "¿Qué pasa si cancelo?" → consultar_politicas
- "Quiero cancelar" → cancelar_cita

**Disponibilidad vs Políticas:**
- "¿Cuándo puedo agendar?" → consultar_disponibilidad
- "¿Cuál es su horario de atención?" → pregunta_general
- "¿Tienen política de llegadas tarde?" → consultar_politicas

**Info Servicio vs Políticas:**
- "¿Cómo funciona el servicio de extensiones?" → solicitar_info_servicio 
- "¿Cuáles son los requisitos para el servicio?" → consultar_politicas 
- "¿Qué incluye el tratamiento?" → solicitar_info_servicio

**Pedidos vs Consultas:**
- "¿Cuánto cuesta este producto?" → consultar_productos
- "Quiero comprar 2 de estos" → pedir_producto
- "¿Dónde está mi pedido?" → consultar_pedido
- "¿Qué tienen disponible?" → consultar_catalogo 

═══════════════════════════════════════════════════════════════
FORMATO DE RESPUESTA (JSON ESTRICTO)
═══════════════════════════════════════════════════════════════

Responde SOLO con este JSON (sin texto adicional):

{{
  "intention": "una_de_las_intenciones_listadas",
  "entities": {{
    "service": "nombre_servicio o null",
    "employee": "nombre_empleado o null",
    "date": "fecha_mencionada o null",
    "time": "hora_mencionada o null",
    "product": "nombre_producto o null",
    "quantity": "cantidad_mencionada o null",
    "delivery_zone": "zona_entrega o null",
    "price_range": "rango_precio o null"
  }},
  "expanded_query": "query optimizada con contexto completo",
  "confidence": 0.85,
  "reasoning": "breve explicación de por qué elegiste esta intención"
}}

REGLAS CRÍTICAS:
- SIEMPRE usa las claves exactas del JSON
- Si una entidad no está presente, usa null (no omitas la clave)
- expanded_query DEBE incluir contexto previo si es relevante
- reasoning debe ser conciso (máximo 20 palabras)
- NO inventes entidades que no están en el mensaje o contexto
"""
    
    def _format_context(self, conversation_context: List[Dict]) -> str:
        """Formatea el contexto conversacional para el prompt"""
        
        if not conversation_context:
            return ""
        
        formatted_lines = []
        for msg in conversation_context[-3:]:  # Solo últimos 3 mensajes
            role = "Cliente" if msg.get("role") == "user" else "Asistente"
            content = msg.get("content", "")
            formatted_lines.append(f"{role}: {content}")
        
        return "\n".join(formatted_lines)
    
    def _get_fallback_analysis(self, user_message: str) -> IntentAnalysis:
        """Análisis por defecto cuando falla el LLM o no está configurado"""
        
        # Detección simple basada en palabras clave
        message_lower = user_message.lower()
        
        # Detectar intención básica
        if any(word in message_lower for word in ["hola", "buenos", "buenas", "saludos"]):
            intention = "saludo_inicial"
        elif any(word in message_lower for word in ["adiós", "chao", "bye", "gracias"]):
            intention = "despedida"
        elif any(word in message_lower for word in ["política", "políticas", "términos", "condiciones", "reglas", "normativa"]):
            intention = "consultar_politicas"
        elif "cancelar" in message_lower and any(word in message_lower for word in ["política", "políticas", "si cancelo", "puedo cancelar"]):
            intention = "consultar_politicas"
        elif "cancelar" in message_lower:
            intention = "cancelar_cita"
        # Intenciones de productos
        elif any(word in message_lower for word in ["comprar", "pedir", "ordenar", "pedido"]):
            if any(word in message_lower for word in ["dónde está", "estado", "seguimiento", "rastrear"]):
                intention = "consultar_pedido"
            else:
                intention = "pedir_producto"
        elif any(word in message_lower for word in ["producto", "productos", "venden", "tienen disponible"]):
            intention = "consultar_productos"
        elif any(word in message_lower for word in ["catálogo", "catalogo", "qué tienen", "qué ofrecen"]):
            intention = "consultar_catalogo"
        # Intenciones de servicios
        elif any(word in message_lower for word in ["agendar", "reservar", "cita", "turno"]):
            intention = "agendar_cita"
        elif any(word in message_lower for word in ["cuándo", "horario", "disponibilidad"]):
            intention = "consultar_disponibilidad"
        elif any(word in message_lower for word in ["quién", "profesional", "empleado"]):
            intention = "preferencia_empleado"
        elif any(word in message_lower for word in ["cuánto", "precio", "costo"]):
            intention = "pregunta_precio"
        elif any(word in message_lower for word in ["cómo funciona", "información", "acerca", "sobre"]):
            intention = "pregunta_general"
        else:
            intention = "consultar_servicios"
        
        _logger.warning(f"[IntentAnalyzer] Usando análisis fallback: {intention}")
        
        return IntentAnalysis(
            intention=intention,
            entities={},
            expanded_query=user_message,
            confidence=0.5,
            reasoning="Análisis fallback por reglas simples"
        )


# Instancia global
intent_analyzer = IntentAnalyzer()
