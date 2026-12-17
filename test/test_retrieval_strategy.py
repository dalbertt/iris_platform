"""
RetrievalStrategy: which documents the assistant retrieves for each intent.

The map is plain configuration, so these tests guard its invariants: a typo or
an unbalanced k_distribution would silently degrade answers instead of failing.
"""
from app.services.intent_analyzer import IntentAnalyzer
from app.services.retrieval_strategy import (
    INTENT_RETRIEVAL_MAP,
    RetrievalConfig,
    get_k_for_doc_type,
    get_retrieval_config,
)

KNOWN_DOC_TYPES = {"service", "employee", "knowledge", "product"}


def test_every_intent_uses_known_doc_types_and_a_consistent_k():
    for intent, config in INTENT_RETRIEVAL_MAP.items():
        assert set(config.doc_types) <= KNOWN_DOC_TYPES, intent
        if config.k_distribution:
            assert set(config.k_distribution) == set(config.doc_types), intent
            assert sum(config.k_distribution.values()) == config.k, intent


def test_greetings_and_farewells_skip_retrieval():
    for intent in ("saludo_inicial", "despedida"):
        config = get_retrieval_config(intent)
        assert config.skip_retrieval is True
        assert config.k == 0


def test_booking_intents_retrieve_employees_first():
    for intent in ("agendar_cita", "consultar_disponibilidad", "preferencia_empleado"):
        assert get_retrieval_config(intent).doc_types[0] == "employee", intent


def test_product_intents_retrieve_products():
    for intent in ("consultar_productos", "pedir_producto", "consultar_catalogo"):
        assert "product" in get_retrieval_config(intent).doc_types, intent


def test_unknown_intent_falls_back_to_a_broad_search():
    config = get_retrieval_config("not_a_real_intent")

    assert set(config.doc_types) == KNOWN_DOC_TYPES
    assert config.skip_retrieval is False
    assert config.k > 0


def test_every_intent_the_rule_based_fallback_can_return_has_a_config():
    analyzer = IntentAnalyzer.__new__(IntentAnalyzer)  # no LLM client needed for the fallback
    messages = [
        "hola", "gracias", "cuáles son sus políticas", "quiero cancelar", "quiero comprar",
        "estado de mi pedido", "tienen productos", "ver el catálogo", "quiero un turno",
        "qué horario tienen", "quién me atiende", "cuánto sale", "información sobre ustedes", "uñas",
    ]
    for message in messages:
        intent = analyzer._get_fallback_analysis(message).intention
        assert intent in INTENT_RETRIEVAL_MAP, (message, intent)


def test_k_per_doc_type_follows_the_explicit_distribution():
    config = get_retrieval_config("agendar_cita")

    for doc_type, k in config.k_distribution.items():
        assert get_k_for_doc_type(config, doc_type) == k


def test_k_per_doc_type_is_split_evenly_without_a_distribution():
    config = RetrievalConfig(doc_types=["service", "knowledge"], k=6, metadata_filters=None, boost_keywords=[])

    assert get_k_for_doc_type(config, "service") == 3
    assert get_k_for_doc_type(config, "knowledge") == 3
