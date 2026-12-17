"""
IntentAnalyzer without calling OpenAI.

The LLM is replaced by a stub, so these tests cover what the code does with
the model's answer: parse it, and fall back to keyword rules when the model
is missing, fails or returns something that is not JSON.
"""
import json
from types import SimpleNamespace

import pytest

from app.services.intent_analyzer import IntentAnalyzer


class StubLLM:
    def __init__(self, content=None, error=None):
        self.content, self.error = content, error

    async def ainvoke(self, messages):
        if self.error:
            raise self.error
        return SimpleNamespace(content=self.content)


def analyzer_with(llm) -> IntentAnalyzer:
    analyzer = IntentAnalyzer.__new__(IntentAnalyzer)
    analyzer.llm = llm
    return analyzer


@pytest.mark.parametrize("message,expected", [
    ("Hola!", "saludo_inicial"),
    ("Muchas gracias, chao", "despedida"),
    ("¿Puedo cancelar sin costo? ¿Cuál es la política?", "consultar_politicas"),
    ("Necesito cancelar mi turno del jueves", "cancelar_cita"),
    ("¿Dónde está mi pedido?", "consultar_pedido"),
    ("Quiero comprar un sérum", "pedir_producto"),
    ("Quiero reservar un turno", "agendar_cita"),
    ("¿Qué disponibilidad tienen el lunes?", "consultar_disponibilidad"),
    ("¿Cuánto cuesta el facial?", "pregunta_precio"),
    ("Me interesan las uñas", "consultar_servicios"),
])
def test_keyword_fallback_classifies_common_messages(message, expected):
    assert analyzer_with(None)._get_fallback_analysis(message).intention == expected


async def test_without_an_llm_the_keyword_fallback_is_used():
    result = await analyzer_with(None).analyze_light("Quiero reservar un turno")

    assert result.intention == "agendar_cita"
    assert result.confidence == 0.5


async def test_llm_json_wrapped_in_a_markdown_fence_is_parsed():
    payload = {
        "intention": "consultar_disponibilidad",
        "entities": {"service": "pestañas", "date": "martes"},
        "expanded_query": "disponibilidad extensiones de pestañas martes",
        "confidence": 0.92,
        "reasoning": "asks for free times",
    }
    llm = StubLLM(content="```json\n" + json.dumps(payload) + "\n```")

    result = await analyzer_with(llm).analyze_light("¿tenés lugar el martes para pestañas?")

    assert result.intention == "consultar_disponibilidad"
    assert result.entities == {"service": "pestañas", "date": "martes"}
    assert result.confidence == pytest.approx(0.92)


async def test_malformed_llm_output_falls_back_to_keyword_rules():
    result = await analyzer_with(StubLLM(content="not json")).analyze_light("Quiero reservar un turno")

    assert result.intention == "agendar_cita"
    assert "fallback" in result.reasoning.lower()


async def test_llm_errors_fall_back_to_keyword_rules():
    llm = StubLLM(error=TimeoutError("OpenAI timeout"))

    result = await analyzer_with(llm).analyze_light("¿Cuánto cuesta el facial?")

    assert result.intention == "pregunta_precio"
