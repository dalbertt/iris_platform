"""
Retrieval Strategy Configuration - Mapeo Intención → Configuración RAG
Responsabilidades:
- Definir qué tipos de documentos buscar según intención
- Configurar k (número de documentos) dinámicamente
- Especificar filtros de metadata relevantes
- Optimizar búsqueda con boost de keywords
"""

from typing import List, Dict, Optional, Any
from dataclasses import dataclass


@dataclass
class RetrievalConfig:
    """Configuración de recuperación para una intención específica"""
    
    # Tipos de documentos a buscar (orden = prioridad)
    doc_types: List[str]
    
    # Número total de documentos a recuperar
    k: int
    
    # Filtros de metadata adicionales (None = sin filtros extra)
    metadata_filters: Optional[Dict[str, Any]]
    
    # Palabras clave para boost semántico (opcional)
    boost_keywords: List[str]
    
    # Si True, saltar recuperación completamente
    skip_retrieval: bool = False
    
    # Distribución personalizada de k por tipo de documento
    # Si None, se distribuye equitativamente
    k_distribution: Optional[Dict[str, int]] = None


# ═══════════════════════════════════════════════════════════════
# CONFIGURACIONES POR INTENCIÓN
# ═══════════════════════════════════════════════════════════════

INTENT_RETRIEVAL_MAP: Dict[str, RetrievalConfig] = {
    
    # ─────────────────────────────────────────────────────────────
    # CONSULTAS DE INFORMACIÓN
    # ─────────────────────────────────────────────────────────────
    
    "consultar_servicios": RetrievalConfig(
        doc_types=["knowledge", "service"],
        k=6,
        metadata_filters=None,  # Sin filtros, mostrar todo disponible
        boost_keywords=["servicio", "tratamiento", "procedimiento", "ofrecer", "catálogo", "oferta", "especialidad"],
        k_distribution={"knowledge": 2, "service": 4}
    ),
    
    "solicitar_info_servicio": RetrievalConfig(
        doc_types=["service", "knowledge", "employee"],
        k=8,
        metadata_filters=None,
        boost_keywords=["descripción", "beneficios", "duración", "proceso"],
        k_distribution={"service": 4, "knowledge": 2, "employee": 2}
    ),
    
    "comparar_opciones": RetrievalConfig(
        doc_types=["service", "knowledge"],
        k=10,
        metadata_filters=None,
        boost_keywords=["diferencia", "comparar", "mejor", "versus", "vs"],
        k_distribution={"service": 7, "knowledge": 3}
    ),
    
    "pregunta_precio": RetrievalConfig(
        doc_types=["service"],
        k=5,
        metadata_filters=None,
        boost_keywords=["precio", "costo", "valor", "$", "cuánto"],
        k_distribution={"service": 5}
    ),
    
    # ─────────────────────────────────────────────────────────────
    # INTENCIONES DE AGENDAMIENTO
    # ─────────────────────────────────────────────────────────────
    
    "agendar_cita": RetrievalConfig(
        doc_types=["employee", "service", "knowledge"],
        k=7,
        metadata_filters={"requires_appointment": True},  # Solo servicios agendables
        boost_keywords=["disponible", "horario", "agendar", "reservar", "cita"],
        k_distribution={"employee": 3, "service": 3,"knowledge": 1}  # Incluir algo de conocimiento sobre el proceso de agendamiento
    ),
    
    "consultar_disponibilidad": RetrievalConfig(
        doc_types=["employee", "service"],
        k=5,
        metadata_filters=None,
        boost_keywords=["disponible", "horario", "cuándo", "fecha", "día"],
        k_distribution={"employee": 3, "service": 2}
    ),
    
    "modificar_cita": RetrievalConfig(
        doc_types=["employee", "knowledge"],  # Políticas de modificación
        k=4,
        metadata_filters=None,
        boost_keywords=["cambiar", "mover", "reprogramar", "modificar"],
        k_distribution={"employee": 3, "knowledge": 1}  # Incluir algo de conocimiento sobre políticas de modificación
    ),
    
    "cancelar_cita": RetrievalConfig(
        doc_types=["knowledge"],  # Políticas de cancelación
        k=4,
        metadata_filters=None,
        boost_keywords=["cancelar", "política", "condiciones", "reembolso", "penalización"],
        k_distribution={"knowledge": 4}
    ),
    
    # ─────────────────────────────────────────────────────────────
    # INTENCIONES DE PRODUCTOS
    # ─────────────────────────────────────────────────────────────
    
    "consultar_productos": RetrievalConfig(
        doc_types=["product", "knowledge"],
        k=8,
        metadata_filters=None,  # Sin filtros, mostrar todo disponible
        boost_keywords=["producto", "catálogo", "disponible", "venta", "oferta", "artículo"],
        k_distribution={"product": 6, "knowledge": 2}
    ),
    
    "pedir_producto": RetrievalConfig(
        doc_types=["product"],
        k=5,
        metadata_filters=None,
        boost_keywords=["producto", "precio", "disponible", "stock", "comprar"],
        k_distribution={"product": 5}
    ),
    
    "consultar_pedido": RetrievalConfig(
        doc_types=["knowledge"],  # Políticas de pedidos/entregas
        k=3,
        metadata_filters=None,
        boost_keywords=["pedido", "orden", "entrega", "seguimiento", "estado"],
        k_distribution={"knowledge": 3}
    ),
    
    "consultar_catalogo": RetrievalConfig(
        doc_types=["product", "service", "knowledge"],
        k=10,
        metadata_filters=None,
        boost_keywords=["catálogo", "oferta", "disponible", "productos", "servicios"],
        k_distribution={"product": 5, "service": 3, "knowledge": 2}
    ),
    
    # ─────────────────────────────────────────────────────────────
    # CONSULTAS DE POLÍTICAS E INFORMACIÓN GENERAL
    # ─────────────────────────────────────────────────────────────
    
    "consultar_politicas": RetrievalConfig(
        doc_types=["knowledge"],
        k=5,
        metadata_filters=None,
        boost_keywords=["política", "términos", "condiciones", "reglas", "normativa"],
        k_distribution={"knowledge": 5}
    ),
    
    "pregunta_general": RetrievalConfig(
        doc_types=["knowledge", "service", "product"],
        k=5,
        metadata_filters=None,
        boost_keywords=["información", "acerca", "sobre", "cómo funciona"],
        k_distribution={"knowledge": 3, "service": 1, "product": 1}
    ),
    
    # ─────────────────────────────────────────────────────────────
    # PREFERENCIAS DE PROFESIONALES
    # ─────────────────────────────────────────────────────────────
    
    "preferencia_empleado": RetrievalConfig(
        doc_types=["employee", "service"],
        k=6,
        metadata_filters=None,
        boost_keywords=["especialista", "profesional", "experiencia", "quién"],
        k_distribution={"employee": 4, "service": 2}
    ),
    
    # ─────────────────────────────────────────────────────────────
    # INTENCIONES QUE NO REQUIEREN RECUPERACIÓN
    # ─────────────────────────────────────────────────────────────
    
    "saludo_inicial": RetrievalConfig(
        doc_types=[],
        k=0,
        metadata_filters=None,
        boost_keywords=[],
        skip_retrieval=True
    ),
    
    "despedida": RetrievalConfig(
        doc_types=[],
        k=0,
        metadata_filters=None,
        boost_keywords=[],
        skip_retrieval=True
    ),
    
    # ─────────────────────────────────────────────────────────────
    # OBJECIONES Y CASOS ESPECIALES
    # ─────────────────────────────────────────────────────────────
    
    "objecion": RetrievalConfig(
        doc_types=["knowledge", "service", "product"],
        k=6,
        metadata_filters=None,
        boost_keywords=["garantía", "seguro", "experiencia", "reseñas"],
        k_distribution={"knowledge": 3, "service": 2, "product": 1  }
    ),
}


# ═══════════════════════════════════════════════════════════════
# FUNCIONES HELPER
# ═══════════════════════════════════════════════════════════════

def get_retrieval_config(intention: str) -> RetrievalConfig:
    """
    Obtiene configuración de recuperación para una intención
    
    Args:
        intention: Intención detectada por IntentAnalyzer
    
    Returns:
        RetrievalConfig correspondiente o configuración por defecto
    """
    
    # Si la intención existe en el mapeo, usarla
    if intention in INTENT_RETRIEVAL_MAP:
        return INTENT_RETRIEVAL_MAP[intention]
    
    # Configuración por defecto (búsqueda amplia)
    return RetrievalConfig(
        doc_types=["service", "product", "knowledge", "employee"],
        k=8,
        metadata_filters=None,
        boost_keywords=[],
        k_distribution={
            "service": 3,
            "knowledge": 1,
            "employee": 2,
            "product": 2,
        }
    )


def enrich_config_with_entities(
    config: RetrievalConfig, 
    entities: Dict[str, Optional[str]]
) -> RetrievalConfig:
    """
    Enriquece configuración de recuperación con filtros basados en entidades
    
    Args:
        config: Configuración base
        entities: Entidades extraídas por IntentAnalyzer
    
    Returns:
        RetrievalConfig enriquecida con filtros de entidades
    """
    
    # Clonar config original
    enriched_filters = config.metadata_filters.copy() if config.metadata_filters else {}
    
    # Agregar filtros basados en entidades detectadas
    if entities.get("service"):
        # Si hay servicio específico, puede usarse para filtrar empleados
        # Nota: Esto requiere que los documentos tengan metadata "service_name"
        pass  # Por ahora, no filtramos por servicio en metadata
    
    if entities.get("employee"):
        # CORREGIDO: Filtrar usando 'full_name' que es como se almacena en los metadatos
        # Los documentos de empleados tienen: first_name, last_name, full_name
        # Para buscar "Wendy" necesitamos hacer una búsqueda parcial, pero ChromaDB
        # solo soporta igualdad exacta en filtros, así que no aplicamos filtro aquí
        # La búsqueda semántica ya priorizará documentos de ese empleado
        # 
        # Alternativa: Podríamos normalizar el nombre completo si lo conocemos
        # enriched_filters["full_name"] = entities["employee"]
        pass  # Dejamos que la búsqueda semántica maneje esto
    
    if entities.get("price_range"):
        # Convertir rangos de precio a filtros numéricos
        # "económico" → price <= 15, "premium" → price >= 30, etc.
        price_range = entities["price_range"].lower()
        if "económico" in price_range or "barato" in price_range:
            enriched_filters["price_max"] = 15
        elif "premium" in price_range or "caro" in price_range:
            enriched_filters["price_min"] = 30
    
    # Crear nueva configuración con filtros enriquecidos
    return RetrievalConfig(
        doc_types=config.doc_types,
        k=config.k,
        metadata_filters=enriched_filters if enriched_filters else config.metadata_filters,
        boost_keywords=config.boost_keywords,
        skip_retrieval=config.skip_retrieval,
        k_distribution=config.k_distribution
    )


def get_k_for_doc_type(config: RetrievalConfig, doc_type: str) -> int:
    """
    Obtiene k específico para un tipo de documento
    
    Args:
        config: Configuración de recuperación
        doc_type: Tipo de documento ("service", "employee", etc.)
    
    Returns:
        Número de documentos a recuperar para ese tipo
    """
    
    # Si hay distribución personalizada, usarla
    if config.k_distribution and doc_type in config.k_distribution:
        return config.k_distribution[doc_type]
    
    # Si no, distribuir equitativamente entre todos los tipos
    if config.doc_types:
        return max(1, config.k // len(config.doc_types))
    
    return 0
