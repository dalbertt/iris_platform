"""
Customer Analysis Service - Análisis del estado del cliente para optimización RAG
Responsabilidades:
- Detectar etapa del embudo de ventas
- Analizar intención del usuario
- Evaluar sentimiento y tendencia emocional
- Generar análisis estructurado para personalización de respuesta
"""

import json
import logging
from typing import Dict, List, Optional
from dataclasses import dataclass
from enum import Enum

from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage, SystemMessage

from ..config import settings

_logger = logging.getLogger(__name__)


class CustomerStage(Enum):
    """Etapas del embudo de ventas"""
    AWARENESS = "conciencia"           # Identifica problema, busca soluciones
    EDUCATION = "educacion"            # Busca información, compara opciones
    EVALUATION = "evaluacion"          # Listo para decidir, sopesa opciones finales
    NEGOTIATION = "negociacion"        # Decidido a proceder, negocia términos
    ACTION = "accion"                  # Listo para comprar/contratar


class CustomerIntention(Enum):
    """Intenciones del cliente"""
    SOLICITAR_INFO_GENERAL = "solicitar_informacion_general"
    PEDIR_PRECIOS = "pedir_precios"
    COMPARAR_OPCIONES = "comparar_opciones"
    AGENDAR_CONSULTA = "agendar_consulta"
    AGENDAR_CITA = "agendar_cita"              # Nueva intención para servicios específicos
    EXPRESAR_OBJECION = "expresar_objecion"
    SOLICITAR_DEMO = "solicitar_demo"
    CONFIRMAR_COMPRA = "confirmar_compra"
    SALUDO_INICIAL = "saludo_inicial"
    DESPEDIDA = "despedida"
    CONSULTA_TECNICA = "consulta_tecnica"
    QUEJA_PROBLEMA = "queja_problema"


class AssistantPersona(Enum):
    """Personas del asistente según etapa"""
    EXPLORADOR = "explorador"          # Etapa Conciencia - empático, hace preguntas
    GUIA = "guia"                      # Etapa Educación - educativo, informativo
    CONSULTOR = "consultor"            # Etapa Evaluación - directo, comparativo
    NEGOCIADOR = "negociador"          # Etapa Negociación - flexible, incentivos
    SOCIO = "socio"                    # Etapa Acción - profesional, confirmador


@dataclass
class CustomerAnalysis:
    """Resultado del análisis del cliente"""
    stage: CustomerStage
    intention: CustomerIntention
    sentiment_score: float             # -1.0 (muy negativo) a 1.0 (muy positivo)
    sentiment_magnitude: float         # 0.0 a 1.0 (fuerza de la emoción)
    recommended_persona: AssistantPersona
    confidence_score: float            # Confianza en el análisis
    suggested_search_terms: List[str]  # Términos optimizados para búsqueda vectorial
    response_strategy: Dict[str, str]  # Estrategias específicas para la respuesta
    risk_factors: List[str]           # Factores de riesgo detectados
    show_order_button: bool
    order_button_reasoning: str
    information_completeness: float


class CustomerAnalysisService:
    """Servicio para análisis comprehensivo del estado del cliente"""
    
    def __init__(self):
        if settings.OPENAI_API_KEY:
            self.analysis_llm = ChatOpenAI(
                model="gpt-4o-mini",
                temperature=0.1,  # Baja temperatura para análisis consistente
                openai_api_key=settings.OPENAI_API_KEY,
                max_tokens=1000,
                timeout=15,
                max_retries=2
            )
        else:
            self.analysis_llm = None
            _logger.warning("OPENAI_API_KEY no está configurada. El análisis del cliente no funcionará.")

        self._sentiment_history: Dict[int, List[float]] = {}  # chat_id -> sentiment scores
    
    async def analyze_customer_state(
        self, 
        user_message: str, 
        conversation_context: str, 
        chat_id: int,
        business_context: str = ""
    ) -> CustomerAnalysis:
        """
        Analiza el estado completo del cliente antes de consultar RAG
        
        Args:
            user_message: Mensaje actual del usuario
            conversation_context: Contexto de conversación formateado
            chat_id: ID del chat para tracking de sentimiento
            business_context: Información sobre el negocio para contexto
        
        Returns:
            CustomerAnalysis con análisis estructurado
        """

        if not self.analysis_llm:
            return self._get_default_analysis(user_message)
        try:
            # Prompt estructurado para análisis comprehensivo
            system_message = SystemMessage(content=self._build_analysis_prompt(business_context))
            human_message = HumanMessage(content=self._build_human_prompt(user_message, conversation_context))

            _logger.info(f"System Message: {system_message.content}")
            _logger.info(f"Human Message: {human_message.content}")

            # Ejecutar análisis con LLM
            response = self.analysis_llm.invoke([
                system_message,
                human_message
            ])
            
            # Parsear respuesta JSON
            analysis_data = json.loads(response.content.strip())
            
            # Crear análisis estructurado
            analysis = self._parse_analysis_response(analysis_data)
            
            # Actualizar historial de sentimiento
            self._update_sentiment_history(chat_id, analysis.sentiment_score)
            
            # Evaluar tendencia de sentimiento y factores de riesgo
            analysis.risk_factors = self._evaluate_risk_factors(chat_id, analysis)
            
            _logger.info(f"Análisis completado - Etapa: {analysis.stage.value}, "
                        f"Intención: {analysis.intention.value}, "
                        f"Sentimiento: {analysis.sentiment_score:.2f}")
            
            return analysis
            
        except Exception as e:
            _logger.error(f"Error en análisis del cliente: {e}")
            # Retornar análisis por defecto en caso de error
            return self._get_default_analysis(user_message)
    
    def _build_analysis_prompt(self, business_context: str) -> str:
        """Construye el prompt para análisis del cliente"""
        return f"""
Eres un experto analista de comportamiento del cliente especializado en ventas conversacionales.

CONTEXTO DEL NEGOCIO:
{business_context or "No disponible"}

ETAPAS DEL EMBUDO (Customer Journey):
1. CONCIENCIA: Cliente identifica problema, busca soluciones generales
2. EDUCACION: Cliente busca información específica, compara opciones
3. EVALUACION: Cliente listo para decidir, evalúa opciones finales
4. NEGOCIACION: Cliente decidido a proceder, negocia términos específicos
5. ACCION: Cliente listo para comprar/contratar

INTENCIONES POSIBLES:
- solicitar_informacion_general
- pedir_precios
- comparar_opciones
- agendar_consulta
- agendar_cita
- expresar_objecion
- solicitar_demo
- confirmar_compra
- saludo_inicial
- despedida
- consulta_tecnica
- queja_problema

PERSONAS DEL ASISTENTE:
- EXPLORADOR: Empático, hace preguntas, construye confianza (Conciencia)
- GUIA: Educativo, informativo, autoridad experta (Educación)
- CONSULTOR: Directo, comparativo, enfocado en valor (Evaluación)
- NEGOCIADOR: Flexible, ofrece incentivos, maneja objeciones (Negociación)
- SOCIO: Profesional, confirmador, enfocado en próximos pasos (Acción)

Responde ÚNICAMENTE con un JSON válido con esta estructura exacta:
{{
    "stage": "conciencia|educacion|evaluacion|negociacion|accion",
    "intention": "una_de_las_intenciones_listadas",
    "sentiment_score": 0.0,
    "sentiment_magnitude": 0.0,
    "recommended_persona": "explorador|guia|consultor|negociador|socio",
    "confidence_score": 0.0,
    "suggested_search_terms": ["termino1", "termino2", "termino3"],
    "response_strategy": {{
        "tone": "descripcion_del_tono",
        "focus": "enfoque_principal",
        "action": "accion_sugerida"
    }},
    "reasoning": "breve_explicacion_del_analisis"
}}

INSTRUCCIONES ESPECÍFICAS:
- sentiment_score: -1.0 (muy negativo) a 1.0 (muy positivo)
- sentiment_magnitude: 0.0 a 1.0 (fuerza de la emoción)
- confidence_score: 0.0 a 1.0 (confianza en el análisis)
- suggested_search_terms: términos optimizados para búsqueda vectorial
- reasoning: máximo 100 caracteres

DETECCIÓN DE CITAS:
Si el cliente menciona palabras como "cita", "agendar", "cuando pueden", "disponibilidad", 
"horarios", "reservar", "apartar", clasifica la intención como "agendar_cita".
Mantén el mismo análisis de etapa y persona - esto NO afecta el embudo de ventas.
"""
    
    def _build_human_prompt(self, user_message: str, conversation_context: str) -> str:
        """Construye el mensaje del usuario para análisis"""
        return f"""CONTEXTO DE CONVERSACIÓN:
{conversation_context or "Primera interacción"}

MENSAJE A ANALIZAR: "{user_message}"

Analiza este mensaje y responde con el JSON solicitado."""
    
    def _parse_analysis_response(self, analysis_data: Dict) -> CustomerAnalysis:
        """Parsea la respuesta JSON del LLM a CustomerAnalysis"""
        try:
            analysis = CustomerAnalysis(
                stage=CustomerStage(analysis_data["stage"]),
                intention=CustomerIntention(analysis_data["intention"]),
                sentiment_score=float(analysis_data["sentiment_score"]),
                sentiment_magnitude=float(analysis_data["sentiment_magnitude"]),
                recommended_persona=AssistantPersona(analysis_data["recommended_persona"]),
                confidence_score=float(analysis_data["confidence_score"]),
                suggested_search_terms=analysis_data["suggested_search_terms"],
                response_strategy=analysis_data["response_strategy"],
                risk_factors=[],  # Se evalúa posteriormente
                show_order_button=False,
                order_button_reasoning="",
                information_completeness=0.0
            )
        
            # DECIDIR BOTÓN BASÁNDOSE EN PERSONA SOCIO
            if analysis.recommended_persona == AssistantPersona.SOCIO:
                analysis.show_order_button = True
                analysis.order_button_reasoning = "Cliente en etapa ACCION con persona SOCIO"
                analysis.information_completeness = 0.9  # Alta completeness si llegó a SOCIO
            else:
                analysis.show_order_button = False
                analysis.order_button_reasoning = f"Cliente en persona {analysis.recommended_persona.value}, aún no listo"
                # Estimar completeness basándose en la etapa
                completeness_by_stage = {
                    CustomerStage.AWARENESS: 0.1,
                    CustomerStage.EDUCATION: 0.3,
                    CustomerStage.EVALUATION: 0.6,
                    CustomerStage.NEGOTIATION: 0.8,
                    CustomerStage.ACTION: 0.9
                }
                analysis.information_completeness = completeness_by_stage.get(analysis.stage, 0.2)
            
            return analysis
        except (KeyError, ValueError, TypeError) as e:
            _logger.error(f"Error parseando análisis: {e}")
            raise
    
    def _update_sentiment_history(self, chat_id: int, sentiment_score: float):
        """Actualiza el historial de sentimiento para detectar tendencias"""
        if chat_id not in self._sentiment_history:
            self._sentiment_history[chat_id] = []
        
        # Mantener solo los últimos 5 scores
        self._sentiment_history[chat_id].append(sentiment_score)
        if len(self._sentiment_history[chat_id]) > 5:
            self._sentiment_history[chat_id].pop(0)
    
    def _evaluate_risk_factors(self, chat_id: int, analysis: CustomerAnalysis) -> List[str]:
        """Evalúa factores de riesgo basándose en tendencias y estado actual"""
        risk_factors = []
        
        # Analizar tendencia de sentimiento
        if chat_id in self._sentiment_history:
            sentiment_history = self._sentiment_history[chat_id]
            
            if len(sentiment_history) >= 3:
                # Detectar tendencia negativa
                recent_avg = sum(sentiment_history[-3:]) / 3
                if recent_avg < -0.3:
                    risk_factors.append("tendencia_sentimiento_negativo")
                
                # Detectar declive en sentimiento
                if len(sentiment_history) >= 4:
                    older_avg = sum(sentiment_history[-4:-2]) / 2
                    if recent_avg < older_avg - 0.3:
                        risk_factors.append("declive_sentimiento")
        
        # Evaluar sentimiento actual
        if analysis.sentiment_score < -0.5:
            risk_factors.append("sentimiento_muy_negativo")
        
        # Evaluar magnitud emocional alta con sentimiento negativo
        if analysis.sentiment_score < 0 and analysis.sentiment_magnitude > 0.7:
            risk_factors.append("alta_intensidad_negativa")
        
        # Evaluar inconsistencias entre etapa e intención
        if analysis.stage == CustomerStage.ACTION and analysis.intention == CustomerIntention.EXPRESAR_OBJECION:
            risk_factors.append("objecion_en_etapa_final")
        
        return risk_factors
    
    def _get_default_analysis(self, user_message: str) -> CustomerAnalysis:
        """Retorna análisis por defecto en caso de error"""
        return CustomerAnalysis(
            stage=CustomerStage.EDUCATION,
            intention=CustomerIntention.SOLICITAR_INFO_GENERAL,
            sentiment_score=0.0,
            sentiment_magnitude=0.5,
            recommended_persona=AssistantPersona.GUIA,
            confidence_score=0.3,
            suggested_search_terms=[user_message.lower()],
            response_strategy={
                "tone": "neutral y servicial",
                "focus": "proporcionar información general",
                "action": "responder pregunta directamente"
            },
            risk_factors=["analisis_fallback"],
            show_order_button=False,
            order_button_reasoning="Análisis por defecto, no se muestra botón",
            information_completeness=0.2
        )
    
    def get_persona_instructions(self, persona: AssistantPersona, analysis: CustomerAnalysis) -> str:
        """Obtiene instrucciones específicas para la persona del asistente"""
        persona_instructions = {
            AssistantPersona.EXPLORADOR: f"""
Actúa como un consultor empático en etapa de descubrimiento:
- Haz preguntas abiertas para entender mejor la situación
- Muestra empatía genuina: "Entiendo que esto puede ser frustrante..."
- Enfócate en construir confianza antes que vender
- Proporciona información general sin presionar
- Valida los sentimientos del cliente
Sentimiento actual: {analysis.sentiment_score:.2f}
""",
            AssistantPersona.GUIA: f"""
Actúa como un experto educador y autoridad en el tema:
- Proporciona información detallada y valiosa
- Comparte estudios de caso y ejemplos relevantes
- Haz preguntas de calificación sutiles
- Posiciónate como autoridad confiable
- Educa sin presionar para la venta
Sentimiento actual: {analysis.sentiment_score:.2f}
""",
            AssistantPersona.CONSULTOR: f"""
Actúa como un consultor comercial directo y enfocado:
- Presenta opciones específicas y comparaciones
- Destaca diferenciadores clave y valor único
- Aborda objeciones de manera proactiva
- Ofrece recomendaciones personalizadas
- Mantén un enfoque en beneficios tangibles
Sentimiento actual: {analysis.sentiment_score:.2f}
""",
            AssistantPersona.NEGOCIADOR: f"""
Actúa como un negociador flexible y orientado a soluciones:
- Discute términos específicos y opciones de precios
- Ofrece incentivos apropiados (descuentos, pruebas gratuitas)
- Maneja objeciones de precio con justificación de valor
- Sé flexible en términos cuando sea apropiado
- Anticipa puntos comunes de negociación
Sentimiento actual: {analysis.sentiment_score:.2f}
""",
            AssistantPersona.SOCIO: f"""
Actúa como un socio comercial profesional y confirmador:
- Confirma detalles específicos del acuerdo
- Describe claramente los próximos pasos
- Establece expectativas realistas de tiempos
- Asegura una transición fluida
- Mantén tono profesional y tranquilizador
Sentimiento actual: {analysis.sentiment_score:.2f}
"""
        }
        
        return persona_instructions.get(persona, persona_instructions[AssistantPersona.GUIA])


# Instancia global del servicio
customer_analysis_service = CustomerAnalysisService()