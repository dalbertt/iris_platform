"""
Prompt and tool routing by intent (spec 0014).

The intent group decides which tools the LLM receives: BOOKING gets the
appointment tools, ORDERING the product tools, the rest none. A wrong mapping
would let the model book from a product shop, or never book at all.
"""
import pytest

from app.models.business import BusinessType
from app.services.unified_conversation_with_tools import UnifiedConversationWithTools

route = UnifiedConversationWithTools._get_intent_group


@pytest.mark.parametrize("intention,business_type,group", [
    # Service businesses: booking and service questions, never ordering
    ("agendar_cita", BusinessType.SERVICE, "BOOKING"),
    ("consultar_disponibilidad", BusinessType.SERVICE, "BOOKING"),
    ("preferencia_empleado", BusinessType.SERVICE, "BOOKING"),
    ("pregunta_precio", BusinessType.SERVICE, "SERVICE_INFO"),
    ("pedir_producto", BusinessType.SERVICE, "GENERAL"),
    # Product businesses: ordering only, never booking
    ("pedir_producto", BusinessType.PRODUCTS, "ORDERING"),
    ("consultar_catalogo", BusinessType.PRODUCTS, "ORDERING"),
    ("agendar_cita", BusinessType.PRODUCTS, "GENERAL"),
    # Mixed businesses: the intent decides
    ("agendar_cita", BusinessType.MIXED, "BOOKING"),
    ("pedir_producto", BusinessType.MIXED, "ORDERING"),
    ("comparar_opciones", BusinessType.MIXED, "SERVICE_INFO"),
    # Anything else gets a conversational answer without tools
    ("saludo_inicial", BusinessType.SERVICE, "GENERAL"),
    ("consultar_politicas", BusinessType.MIXED, "GENERAL"),
])
def test_intent_group_by_business_type(intention, business_type, group):
    assert route(None, intention, business_type) == group
